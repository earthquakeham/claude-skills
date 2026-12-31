#!/usr/bin/env python3
"""스킬별 안내 PDF · 표지(README.md) · 플러그인 목록(.claude-plugin/marketplace.json)을 만든다.

사용
  python3 tools/build.py              # 전부 만들기 (종료 0 · 1 안내 글(guide.json) 빠짐·형식 오류 · 3 크롬 없음)
  python3 tools/build.py --selftest
입력
  catalog.json                                   스킬 이름·묶음·상태
  plugins/<이름>/skills/<이름>/guide.json         안내 글(목적·용도·사용법·특징·한계·질문)
출력
  plugins/<이름>/docs/<YYMMDD>-<이름>-안내_Kor.pdf   (YYMMDD = guide.json 의 updated)
  README.md · .claude-plugin/marketplace.json
PDF 는 HTML 을 맥의 Chrome 으로 인쇄해 만든다(추가 설치 없음).
"""
from __future__ import annotations

import html
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "earthquakeham/claude-skills"
MARKET = "earthquakeham-skills"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
KEYS = ["name", "title", "one_liner", "why", "when", "say", "steps", "features", "needs", "limits", "question", "files"]
CATEGORY = {"business": "업무", "content": "콘텐츠", "design": "웹·앱 화면", "meta": "스킬 관리", "ops": "기기·컴퓨터",
            "project": "프로젝트", "release": "출시·배포", "session": "작업 기록"}
RISKY = {  # 지우거나 밖으로 내보내거나 돈이 드는 스킬 — 모두 실행 전에 사용자 승인을 받도록 적혀 있다(2026-12-05 본문 확인)
    "지우기": ["optimize-mac", "optimize-space", "session-summary", "simulation"],
    "밖으로 보내기": ["app-release", "git-push", "make-threads", "optimize-sns"],
    "돈이 드는 AI 호출": ["make-video-2d", "make-video-avatar"],
}
STATUS_NOTE = {"설치해 씀": "설치하면 바로 쓸 수 있습니다.",
               "참고용": "제 작업 환경(노트 앱·개인 폴더)에 기대는 부분이 있어, 구조를 참고해 고쳐 쓰는 용도입니다."}

CSS = """
@page { size: A4; margin: 16mm 16mm 18mm; }
* { box-sizing: border-box; }
body { font-family: 'Apple SD Gothic Neo', 'Pretendard', sans-serif; color: #111; font-size: 10.5pt; line-height: 1.6; margin: 0; }
header { border-bottom: 3px solid #111; padding-bottom: 10px; margin-bottom: 14px; }
.cmd { font-family: Menlo, monospace; color: #2E7D32; font-size: 11pt; }
h1 { font-size: 24pt; margin: 2px 0 4px; letter-spacing: -0.5px; }
.lead { font-size: 12.5pt; margin: 0; }
.tags span { display: inline-block; border: 1px solid #111; border-radius: 999px; padding: 0 9px; font-size: 9pt; margin: 8px 6px 0 0; }
.tags .st { background: #2E7D32; color: #fff; border-color: #2E7D32; }
h2 { font-size: 12.5pt; margin: 16px 0 6px; padding-left: 8px; border-left: 4px solid #2E7D32; }
p { margin: 0 0 6px; }
ul { margin: 0; padding-left: 18px; }
li { margin: 2px 0; }
.say li { list-style: none; margin-left: -18px; }
.say li::before { content: '“'; color: #2E7D32; font-weight: 700; margin-right: 2px; }
.say li::after { content: '”'; color: #2E7D32; font-weight: 700; }
ol.steps { counter-reset: s; list-style: none; padding: 0; display: grid; gap: 6px; }
ol.steps li { counter-increment: s; display: grid; grid-template-columns: 26px 1fr; align-items: start; }
ol.steps li::before { content: counter(s); background: #111; color: #fff; border-radius: 50%; width: 20px; height: 20px; font-size: 9pt; text-align: center; line-height: 20px; margin-top: 2px; }
.feat { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.feat div { border: 1px solid #ddd; border-radius: 8px; padding: 8px 10px; break-inside: avoid; }
.feat b { display: block; margin-bottom: 2px; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.ask { margin-top: 16px; border: 2px solid #2E7D32; border-radius: 10px; padding: 10px 14px; break-inside: avoid; }
.ask b { color: #2E7D32; }
pre { background: #f4f4f4; border-radius: 6px; padding: 8px 10px; font-size: 9.5pt; margin: 4px 0 6px; white-space: pre-wrap; }
code { font-family: Menlo, monospace; font-size: 9.5pt; }
footer { margin-top: 18px; border-top: 1px solid #ccc; padding-top: 6px; font-size: 8.5pt; color: #555; }
section { break-inside: avoid; }
section.flow { break-inside: auto; }
h2 { break-after: avoid; }
"""


ALL = False  # --all: 안내서를 전부 다시 굽는다


def esc(s: str) -> str:
    return html.escape(str(s))


def ul(items, cls="") -> str:
    return f"<ul class='{cls}'>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def page(g: dict, c: dict) -> str:
    n = g["name"]
    feats = "".join(f"<div><b>{esc(f['title'])}</b>{esc(f['detail'])}</div>" for f in g["features"])
    files = "".join(f"<li><code>{esc(f.split(':', 1)[0])}</code>{esc(':' + f.split(':', 1)[1]) if ':' in f else ''}</li>" for f in g["files"])
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>{esc(g['title'])}</title><style>{CSS}</style></head><body>
<header><div class="cmd">/{esc(n)}</div><h1>{esc(g['title'])}</h1><p class="lead">{esc(g['one_liner'])}</p>
<div class="tags"><span class="st">{esc(c['status'])}</span><span>{esc(CATEGORY.get(c['category'], c['category']))}</span><span>Agent Skills 표준</span></div></header>
<section><h2>왜 만들었나</h2><p>{esc(g['why'])}</p></section>
<div class="two"><section><h2>이럴 때 씁니다</h2>{ul(g['when'])}</section>
<section><h2>이렇게 말하면 불립니다</h2>{ul(g['say'], 'say')}</section></div>
<section><h2>작동 순서</h2><ol class="steps">{''.join(f'<li>{esc(s)}</li>' for s in g['steps'])}</ol></section>
<section class="flow"><h2>특징</h2><div class="feat">{feats}</div></section>
<div class="two"><section><h2>필요한 것</h2>{ul(g['needs'])}</section>
<section><h2>아직 약한 곳</h2>{ul(g['limits'])}</section></div>
<section><h2>설치</h2><p>어느 AI 에이전트든(Claude Code·Codex·Gemini CLI·Cursor·Copilot 등) 터미널에서:</p>
<pre>npx skills add {REPO} --skill {esc(n)}</pre><p>Claude Code 는 입력창에서도 됩니다.</p>
<pre>/plugin marketplace add {REPO}
/plugin install {esc(n)}@{MARKET}</pre><p>부를 때는 <code>/{esc(n)}</code> 입니다. 같은 이름의 스킬이 이미 있으면 <code>/{esc(n)}:{esc(n)}</code> 로 부릅니다. {esc(STATUS_NOTE[c['status']])}</p></section>
<section><h2>주요 파일</h2><ul>{files}</ul></section>
<div class="ask"><b>써 보신 분께 묻고 싶은 것</b><p>{esc(g['question'])}</p>
<p>제가 필요해서 만든 스킬입니다. 다른 분께도 쓸모가 있는지, 어디가 불편한지 알려 주시면 고쳐서 다시 올리겠습니다. 의견은 쓰레드 댓글이나 GitHub 이슈로 받습니다.</p></div>
<footer>github.com/{REPO} · MIT 라이선스 · 안내서 {esc('20' + g['updated'][:2] + '-' + g['updated'][2:4] + '-' + g['updated'][4:])} · @earthquakeham</footer></body></html>"""


def valid(g: dict) -> list[str]:
    bad = [k for k in KEYS if not g.get(k)]
    if not isinstance(g.get("features"), list) or not all(isinstance(f, dict) and f.get("title") and f.get("detail") for f in g.get("features") or []):
        bad.append("features 형식")
    return bad


def pdf(html_text: str, out: str) -> None:
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf8") as f:
        f.write(html_text)
    try:
        for attempt in range(3):  # 크롬이 가끔 프로필 잠금으로 실패한다 — 새 프로필로 다시
            with tempfile.TemporaryDirectory() as prof:
                r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}",
                                    f"--print-to-pdf={out}", f"file://{f.name}"], capture_output=True, timeout=120)
            if r.returncode == 0 and os.path.exists(out):
                return
        raise RuntimeError(f"PDF 실패: {out}")
    finally:
        os.unlink(f.name)


def readme(rows: list[tuple[dict, dict, str]]) -> str:
    url = f"https://github.com/{REPO}"
    names = " ".join(g["name"] for g, c, _ in rows if c["status"] == "설치해 씀")
    lines = ["# claude-skills", "",
             "제가 일하면서 필요해서 만든 AI 에이전트 스킬 모음입니다.",
             "공용 스킬 표준([Agent Skills](https://agentskills.io) — 폴더마다 `SKILL.md`)을 따라, Claude Code 뿐 아니라 Codex·Gemini CLI·Cursor·GitHub Copilot 등 이 표준을 읽는 AI 에서 씁니다.",
             "앱·웹을 혼자 만들고 SNS 를 운영하면서 «매번 손으로 하던 일»을 스킬로 옮겼습니다.",
             "", "**써 보시고 쓸모 있는지, 어디가 불편한지 알려 주세요.** 그게 이 저장소를 연 이유입니다.",
             f"의견은 [이슈]({url}/issues/new/choose)나 쓰레드 [@earthquakeham](https://www.threads.com/@earthquakeham) 댓글로 받습니다. 받은 의견으로 고친 것은 [변경 기록](CHANGELOG.md)에 남깁니다.",
             "", "## 필요한 환경", "",
             "- 공용 스킬 표준(SKILL.md)을 읽는 AI 에이전트 — Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot 등",
             "- macOS·Linux·Windows. 스크립트는 Python 3·Node.js 로 써서 운영체제를 가리지 않습니다. 한 운영체제에서만 되는 스킬(맥 정리 등)은 안내서 «필요한 것»에 적었습니다. 지금까지 실제로 써 온 곳은 macOS 입니다.",
             "- Claude 전용 말(`${CLAUDE_SKILL_DIR}`, 객관식 질문 도구)이 나오는 스킬은 맨 위에 «다른 AI 에서 쓸 때» 읽는 법을 적었습니다.",
             "- 스킬 본문과 안내서는 한국어입니다.",
             "- 스킬마다 더 필요한 프로그램(Python 3, Node.js, adb 등)은 안내서 PDF 의 «필요한 것»에 적었습니다.",
             "", "## 설치", "", "### 어느 AI 에서나 — `npx skills`", "",
             "터미널에서 고르거나 하나만 넣습니다(Node.js 필요). 지금 쓰는 AI 를 알아서 찾아 그 AI 의 스킬 폴더에 넣습니다.", "", "```bash",
             f"npx skills add {REPO}            # 목록에서 고르기",
             f"npx skills add {REPO} --skill <스킬 이름>",
             f"npx skills add {REPO} -a codex   # 넣을 AI 를 정할 때(claude-code·codex·gemini-cli·cursor 등)", "```", "",
             "### 손으로", "", "`plugins/<스킬 이름>/skills/<스킬 이름>/` 폴더를 통째로 그 AI 의 스킬 폴더에 복사합니다(예: Claude Code `~/.claude/skills/`, Codex `~/.codex/skills/`, 여러 AI 공용 `~/.agents/skills/`). 폴더 안의 `shared/` 까지 함께 옮겨야 스크립트가 돕니다.", "",
             "### Claude Code 플러그인", "", "Claude Code 입력창에 한 줄씩 붙여 넣습니다.", "", "```",
             f"/plugin marketplace add {REPO}", f"/plugin install <스킬 이름>@{MARKET}", "```", "",
             "부를 때는 `/<스킬 이름>` 입니다. 같은 이름의 스킬이 이미 있으면 `/<스킬 이름>:<스킬 이름>` 으로 부릅니다.",
             "«이렇게 말하면 불립니다»에 적은 말로 요청해도 AI 가 알아서 부릅니다.", "",
             "Claude Code 에 «설치해 씀» 스킬을 한꺼번에 넣으려면 터미널에서:", "", "```bash",
             f"claude plugin marketplace add {REPO}",
             f"for s in {names}; do claude plugin install \"$s@{MARKET}\"; done", "```", "",
             "지우기: `/plugin uninstall <스킬 이름>@" + MARKET + "` · 목록 빼기: `/plugin marketplace remove " + MARKET + "`", "",
             "- **설치해 씀**: 설치하면 바로 쓸 수 있습니다.",
             "- **참고용**: 제 작업 환경(노트 앱·개인 폴더)에 기대는 부분이 있어, 구조를 참고해 고쳐 쓰는 용도입니다.",
             "- 스킬마다 안내서 PDF(목적·사용법·특징·한계)가 `plugins/<이름>/docs/` 에 있습니다.", ""]
    for cat in CATEGORY:
        group = [r for r in rows if r[1]["category"] == cat]
        if not group:
            continue
        lines += [f"## {CATEGORY[cat]}", "", "| 스킬 | 하는 일 | 상태 | 안내서 |", "|---|---|---|---|"]
        for g, c, rel in group:
            lines.append(f"| `/{g['name']}` {g['title']} | {g['one_liner']} | {c['status']} | [PDF]({rel}) |")
        lines.append("")
    lines += ["## 보안", "",
              "스킬에는 글뿐 아니라 스크립트(`tools/`, `shared/`)가 들어 있습니다. 설치 전에 열어 보시길 권합니다.",
              "스크립트가 스스로 무언가를 내려받아 설치하지는 않습니다. 필요한 프로그램이 없으면 설치 방법을 알려 주고 멈춥니다. 비밀 키는 들어 있지 않고, 필요한 키는 각자 `.env` 파일에 둡니다.", "",
              "아래 스킬은 파일을 지우거나, 밖으로 보내거나, 돈이 드는 일을 합니다. 모두 실행 전에 무엇을 할지 보여 주고 승인을 받도록 적혀 있습니다.", ""]
    for k, v in RISKY.items():
        lines.append(f"- {k}: " + " · ".join(f"`{x}`" for x in v))
    lines += ["", "스킬 안 `shared/hooks/` 의 훅은 설치만으로는 켜지지 않습니다. 쓰려면 직접 settings.json 에 등록해야 합니다.", "",
              "## 라이선스", "", "MIT", ""]
    return "\n".join(lines)


def build() -> int:
    catalog = json.load(open(os.path.join(ROOT, "catalog.json"), encoding="utf8"))
    rows, plugins, bad, made = [], [], 0, []
    if not os.path.exists(CHROME):
        print("모름: Chrome 이 없어 PDF 를 만들 수 없다")
        return 3
    for c in catalog:
        n = c["name"]
        gp = os.path.join(ROOT, "plugins", n, "skills", n, "guide.json")
        if not os.path.exists(gp):
            print(f"✗ {n}: guide.json 없음")
            bad += 1
            continue
        g = json.load(open(gp, encoding="utf8"))
        if miss := valid(g):
            print(f"✗ {n}: 빠진 칸 {miss}")
            bad += 1
            continue
        rel = f"plugins/{n}/docs/{g['updated']}-{n}-안내_Kor.pdf"
        doc = page(g, c)
        sig = os.path.join(ROOT, "plugins", n, "docs", ".page.sha256")
        h = hashlib.sha256(doc.encode()).hexdigest()
        # 안내서 내용(글·상태)이 지난번과 같고 PDF 가 있으면 다시 굽지 않는다 — --all 이면 전부
        if ALL or not os.path.exists(os.path.join(ROOT, rel)) or not os.path.exists(sig) or open(sig).read() != h:
            pdf(doc, os.path.join(ROOT, rel))
            open(sig, "w").write(h)
            made.append(n)
        rows.append((g, c, rel))
        plugins.append({"name": n, "source": f"./plugins/{n}", "description": g["one_liner"], "category": c["category"]})
    os.makedirs(os.path.join(ROOT, ".claude-plugin"), exist_ok=True)
    json.dump({"name": MARKET, "owner": {"name": "earthquakeham"},
               "description": "필요해서 만든 AI 에이전트 스킬 모음(Agent Skills 표준) — 써 보고 의견을 주세요", "plugins": plugins},
              open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), "w", encoding="utf8"), ensure_ascii=False, indent=2)
    open(os.path.join(ROOT, "README.md"), "w", encoding="utf8").write(readme(rows))
    print(f"PDF 새로 {len(made)}개({', '.join(made) or '없음'}) · 그대로 {len(rows) - len(made)}개 · README · marketplace.json" + (f" · 빠짐 {bad}" if bad else ""))
    return 1 if bad else 0


def selftest() -> int:
    g = {k: "x" for k in KEYS} | {"when": ["a"], "say": ["b"], "steps": ["c"], "needs": ["d"], "limits": ["e"],
                                   "files": ["tools/a.py: 검사"], "features": [{"title": "t", "detail": "<d>"}], "updated": "261205"}
    h = page(g, {"status": "설치해 씀", "category": "ops"})
    assert "&lt;d&gt;" in h and "기기·컴퓨터" in h and "/plugin install x@" in h and "npx skills add" in h
    assert valid(g) == [] and "features 형식" in valid(g | {"features": ["문자"]})
    assert "/x:x" in h
    assert "| `/x` x | x | 설치해 씀 | [PDF](p) |" in readme([(g | {"name": "x"}, {"category": "ops", "status": "설치해 씀"}, "p")])
    print("selftest 통과")
    return 0


if __name__ == "__main__":
    ALL = "--all" in sys.argv
    sys.exit(selftest() if sys.argv[1:] == ["--selftest"] else build())
