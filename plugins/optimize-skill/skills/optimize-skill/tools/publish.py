#!/usr/bin/env python3
"""(portable: guarded — 개인 경로를 바꾸는 도구라 그 무늬를 담는다) 직접 만든 스킬을 공개 저장소(플러그인 마켓 형식)로 내보낸다 — 개인 정보를 바꾸고, 남으면 멈춘다.

사용
  python3 publish.py <공개 저장소 폴더>      # 내보내기 + 검사 (종료 0 통과 · 1 개인 정보 남음 · 3 모름)
  python3 publish.py --check <폴더>          # 검사만
  python3 publish.py --selftest
설정 ~/.config/claude-skills/publish.json (비공개 — 저장소에 넣지 않는다)
  src       원본 스킬 폴더(<분류>/<이름>/ 두 단 또는 <이름>/ 한 단). 없으면 ~/.claude/skills
  author    plugin.json 의 만든 사람
  exclude_skills · replace[[무늬, 바꿀 말]] · deny[무늬]   개인 정보 처리
  shared    [[본문에 적힌 자리, 실제 파일 자리, 스킬 안 자리]]   스킬이 부르는 공용 파일을 함께 넣는다
흐름
  원본 → 바꿀 말 → plugins/<이름>/skills/<이름>/
  - 명령형(command.md)은 SKILL.md 로 바꾼다(name 칸 추가).
  - 스킬이 부르는 공용 파일(~/.agents/tools·governance, ~/.claude/scripts·hooks)은 스킬 안 shared/ 에 함께 넣고
    본문 경로를 ${CLAUDE_SKILL_DIR}/shared/… 로 바꾼다. 자기 폴더 경로도 ${CLAUDE_SKILL_DIR} 로.
  - 글 파일만(확장자 목록 · 1MB 이하). 그림·글꼴·소리·node_modules·state·화면 캡처 폴더는 뺀다.
  - 상태: portable_check.py(공유용 범용 검사 U1~U4)를 통과하면 «설치해 씀», 걸리면 «참고용».
  - 결과 목록은 <폴더>/catalog.json (스킬 이름·묶음·상태·설명·남은 의존).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys

HOME = os.path.expanduser("~")
PRIVATE = os.path.join(HOME, ".config/claude-skills/publish.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portable_check  # noqa: E402
TEXT = {".ts", ".tsx", ".jsx", ".kt", ".swift", ".xml", ".gradle", ".md", ".py", ".sh", ".mjs", ".js", ".json", ".html", ".txt", ".yml", ".yaml", ".css", ".csv", ".toml", ".svg"}
SKIP_DIRS = {"node_modules", "__pycache__", "state", ".git", "samples", "out"}  # out 은 빌드가 다시 만드는 결과물
SKIP_FILES = {"governance_scan_ack.json"}  # 내 판단 기록 — 남에게는 쓸모없다(없으면 빈 것으로 읽는다)
SKIP_DIR_RE = re.compile(r"shots", re.I)
MAX = 1_000_000
SHARED: list = []  # 설정의 shared 로 채운다(load_private)

def load_private() -> dict:
    cfg = json.load(open(PRIVATE, encoding="utf8"))
    SHARED[:] = [(o, os.path.expanduser(r), d) for o, r, d in cfg.get("shared", [])]
    return cfg


def sources(src: str):
    """(분류, 이름, 폴더) — 두 단(<분류>/<이름>/)과 한 단(<이름>/ 에 스킬 파일) 둘 다 받는다."""
    for a in sorted(os.listdir(src)):
        d = os.path.join(src, a)
        if not os.path.isdir(d):
            continue
        if any(os.path.exists(os.path.join(d, f)) for f in ("SKILL.md", "command.md")):
            yield "etc", a, d
        else:
            for b in sorted(os.listdir(d)):
                if os.path.isdir(os.path.join(d, b)):
                    yield a, b, os.path.join(d, b)


def scrub(text: str, cfg: dict) -> str:
    for pat, rep in cfg["replace"]:
        text = re.sub(pat, rep, text)
    return text


def deny_hits(text: str, cfg: dict) -> list[str]:
    return [m.group(0) for p in cfg["deny"] for m in re.finditer(p, text)]


def bundle_shared(text: str, dst_skill: str, name: str) -> str:
    """본문이 부르는 공용 파일을 shared/ 에 복사하고 경로를 ${CLAUDE_SKILL_DIR} 로 바꾼다."""
    text = text.replace(HOME + "/", "~/")  # 절대 경로로 적힌 것도 같은 파일이다
    text = re.sub(r"file://~/coding/\.agents/", "~/.agents/", text)  # Antigravity 식 링크도 같은 파일이다
    text = text.replace(f"~/.agents/workflows/{name}.md", "${CLAUDE_SKILL_DIR}/workflow.md")
    text = re.sub(r"~/dotfiles/skills/[a-z]+/" + re.escape(name) + r"/", "${CLAUDE_SKILL_DIR}/", text)  # 원본 자리 = 자기 폴더  # 공용 절차서는 이 스킬의 workflow.md 사본이다
    for prefix, real, inside in SHARED:
        for m in set(re.findall(re.escape(prefix) + r"[A-Za-z0-9_.\-/]+", text)):
            rel = m[len(prefix):].rstrip("/.")
            src = os.path.join(real, rel)
            if not rel or not os.path.exists(src) or os.path.basename(rel) in SKIP_FILES:
                continue
            to = os.path.join(dst_skill, inside, rel)
            if os.path.isdir(src):
                if sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(src) for f in fs) > 2 * MAX:
                    continue  # 큰 폴더는 넣지 않는다 — 참고용으로 남는다
                shutil.copytree(src, to, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS, *SKIP_FILES))
            else:
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copy2(src, to)
            text = text.replace(m, "${CLAUDE_SKILL_DIR}/" + inside + m[len(prefix):])
    text = re.sub(r"~/\.claude/(skills|commands)/" + re.escape(name) + r"\.md\b", "${CLAUDE_SKILL_DIR}/SKILL.md", text)
    return re.sub(r"~/\.claude/(skills|commands)/" + re.escape(name) + r"(/|\b)", "${CLAUDE_SKILL_DIR}/", text)


def relink_shared_scripts(skill: str) -> None:
    """shared/ 안 셸 스크립트가 서로 부르는 경로를 «스크립트 자리 기준»으로 바꾼다 — 함께 들어 있는 파일만."""
    for root, _, files in os.walk(os.path.join(skill, "shared")):
        for f in files:
            if not f.endswith(".sh"):
                continue
            p = os.path.join(root, f)
            t = open(p, encoding="utf8").read()
            for prefix, _, inside in SHARED:
                env = prefix.replace("~/", "$HOME/")
                for m in set(re.findall(re.escape(env) + r"[A-Za-z0-9_.\-]+", t)):
                    if os.path.exists(os.path.join(skill, inside, m[len(env):])):
                        t = t.replace(m, '$(dirname "$0")/../' + inside[len("shared/"):] + m[len(env):])
            open(p, "w", encoding="utf8").write(t)


PLACE = [(r"(~|\$HOME)/coding\b", "<작업 폴더>"), (r"(~|\$HOME)/dotfiles\b", "<설정 저장소>"),
         (r"~/\.agents/workflows\b", "<Antigravity 절차 폴더>"), (r"~/\.agents/(?!tools|governance)", "<공용 폴더>/")]
DOC = {".md", ".json", ".yml", ".yaml", ".txt", ".html", ".csv", ".toml"}
PLACE_NOTE = ("> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). "
              "`<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 "
              "규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).\n\n")


LINK = re.compile(r"\[([^\]]*)\]\(file://[^)\s]*?([^/)\s]+\.md)(#[^)\s]*)?\)")


def relink_docs(skill: str) -> None:
    """내 컴퓨터 절대 링크(file://~/…/X.md)를 함께 든 사본 X.md 로의 상대 링크로 바꾸고, 사본이 없으면 링크를 빼고 글만 남긴다."""
    have = {f: os.path.join(r, f) for r, _, fs in os.walk(skill) for f in fs if f.endswith(".md")}
    for root, _, files in os.walk(skill):
        for f in files:
            if not f.endswith(".md"):
                continue
            pth = os.path.join(root, f)
            t = open(pth, encoding="utf8", errors="ignore").read()
            n = LINK.sub(lambda m: f"[{m.group(1)}]({os.path.relpath(have[m.group(2)], root)}{m.group(3) or ''})"
                         if m.group(2) in have else m.group(1), t)
            if n != t:
                open(pth, "w", encoding="utf8").write(n)


CODE_VAR = re.compile(r"os\.path\.expanduser\((['\"])\$\{CLAUDE_SKILL_DIR\}")


def fix_code_vars(skill: str) -> None:
    """파이썬 expanduser 는 ${…} 를 풀지 않는다 — 내보낸 코드 안 폴더 변수는 expandvars 로(변수가 없으면 그 후보만 건너뜀)."""
    for root, _, files in os.walk(skill):
        for f in files:
            if f.endswith(".py"):
                pth = os.path.join(root, f); t = open(pth, encoding="utf8", errors="ignore").read()
                n = CODE_VAR.sub(lambda m: "os.path.expandvars(" + m.group(1) + "${CLAUDE_SKILL_DIR}", t)
                if n != t:
                    open(pth, "w", encoding="utf8").write(n)


def placeholders(skill: str) -> None:
    """글 문서에 적힌 내 작업 폴더·설정 저장소 경로를 누구에게나 맞는 이름으로 바꾼다(코드는 원본에서 고친다)."""
    used = False
    for root, _, files in os.walk(skill):
        for f in files:
            pth = os.path.join(root, f)
            if os.path.splitext(f)[1].lower() not in TEXT or f == "guide.json":
                continue
            t = open(pth, encoding="utf8", errors="ignore").read()
            if "portable: guarded" in t:
                continue
            n = t
            for sub, label in (("tools", "<공용 도구 폴더>"), ("governance", "<공용 규칙 폴더>")):  # 함께 넣은 사본이 있으면 그것으로
                to = "${CLAUDE_SKILL_DIR}/shared/" + sub if os.path.isdir(os.path.join(skill, "shared", sub)) else label
                n = re.sub(r"(~|\$HOME)/\.agents/" + sub + r"\b", to, n)
            for pat, rep in PLACE:
                n = re.sub(pat, rep, n)
            if n != t:
                used = True
                open(pth, "w", encoding="utf8").write(n)
    md = os.path.join(skill, "SKILL.md")
    if used and os.path.exists(md):
        t = open(md, encoding="utf8").read()
        if PLACE_NOTE not in t and t.startswith("---"):
            head, body = t[3:].split("\n---\n", 1)
            open(md, "w", encoding="utf8").write("---" + head + "\n---\n\n" + PLACE_NOTE + body.lstrip("\n"))


def bundle_nested(skill: str, name: str) -> None:
    """함께 넣은 공용 파일이 다시 부르는 공용 파일도 넣는다 — 새로 들어오는 것이 없을 때까지."""
    seen = set()
    while True:
        new = False
        for root, _, files in os.walk(os.path.join(skill, "shared")):
            for f in files:
                pth = os.path.join(root, f)
                if pth in seen or os.path.splitext(f)[1].lower() not in TEXT:
                    continue
                seen.add(pth)
                t = open(pth, encoding="utf8", errors="ignore").read()
                env = t
                for prefix, _, _ in SHARED:  # 셸의 $HOME/… 도 같은 파일이다
                    env = env.replace(prefix.replace("~/", "$HOME/"), prefix)
                before = len(seen)
                bundle_shared(env, skill, name)
                new = new or any(os.path.join(r, x) not in seen for r, _, xs in os.walk(os.path.join(skill, "shared")) for x in xs)
        if not new:
            return


DIR_NOTE = ("> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 "
            "이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).\n\n")


def add_dir_note(skill: str) -> None:
    """${CLAUDE_SKILL_DIR} 는 SKILL.md 본문에서만 실제 경로로 바뀐다 — 다른 파일이 쓰면 SKILL.md 에 경로를 알려 둔다."""
    md = os.path.join(skill, "SKILL.md")
    if not os.path.exists(md):
        return
    others = any("${CLAUDE_SKILL_DIR}" in open(os.path.join(r, f), encoding="utf8", errors="ignore").read()
                 for r, _, fs in os.walk(skill) for f in fs if os.path.join(r, f) != md)
    t = open(md, encoding="utf8").read()
    if others and DIR_NOTE not in t and t.startswith("---"):
        head, body = t[3:].split("\n---\n", 1)
        open(md, "w", encoding="utf8").write("---" + head + "\n---\n\n" + DIR_NOTE + body.lstrip("\n"))


AGENT_NOTE = ("> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. "
              "`${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 "
              "번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 "
              "macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).\n\n")
CLAUDE_ONLY = re.compile(r"\$\{CLAUDE_SKILL_DIR\}|AskUserQuestion|CLAUDE_PROJECT_DIR|~/\.claude/|Claude Code|^/[a-z]", re.M)


def add_agent_note(skill: str) -> None:
    """U9 — Claude 전용 말(폴더 변수·객관식 도구·/명령)을 쓰는 SKILL.md 에 다른 AI 에서 읽는 법을 붙인다."""
    md = os.path.join(skill, "SKILL.md")
    if not os.path.exists(md):
        return
    t = open(md, encoding="utf8").read()
    if AGENT_NOTE in t or not t.startswith("---") or not CLAUDE_ONLY.search(t.split("\n---\n", 1)[-1]):
        return
    head, body = t[3:].split("\n---\n", 1)
    open(md, "w", encoding="utf8").write("---" + head + "\n---\n\n" + AGENT_NOTE + body.lstrip("\n"))


def to_skill_md(text: str, name: str) -> str:
    """command.md → SKILL.md: 머리말에 name 이 없으면 넣는다."""
    if text.startswith("---") and not re.search(r"(?m)^name:", text.split("---", 2)[1]):
        return f"---\nname: {name}\n" + text[3:].lstrip("\n")
    return text


def ledger_template(text: str) -> str:
    """판단 장부는 내 결정이라 표 머리까지만 남긴다."""
    out = []
    for line in text.splitlines():
        out.append(line)
        if re.match(r"^\|\s*-", line):
            break
    return "\n".join(out) + "\n"


def is_redirect(sdir: str) -> bool:
    """옛 이름 안내(이름 바꾼 뒤 남긴 껍데기)는 내보내지 않는다."""
    for f in ("SKILL.md", "command.md"):
        p = os.path.join(sdir, f)
        if os.path.exists(p) and re.search(r"(?m)^description:\s*옛 이름 안내", open(p, encoding="utf8").read()):
            return True
    return False


def export(dst: str) -> int:
    cfg = load_private()
    plugins = os.path.join(dst, "plugins")
    # 스킬 사본만 새로 만든다 — 안내서(docs/)는 남겨 바뀐 것만 다시 굽게 한다. 빠진 스킬은 통째로 지운다
    keep = {n for _, n, d in sources(os.path.expanduser(cfg.get("src", "~/.claude/skills")))
            if n not in cfg.get("exclude_skills", []) and not is_redirect(d)}
    for n in os.listdir(plugins) if os.path.isdir(plugins) else []:
        pd = os.path.join(plugins, n)
        if n not in keep:
            shutil.rmtree(pd, ignore_errors=True)
        else:
            for sub in ("skills", ".claude-plugin"):
                shutil.rmtree(os.path.join(pd, sub), ignore_errors=True)
    catalog = []
    for cat, name, sdir in sources(os.path.expanduser(cfg.get("src", "~/.claude/skills"))):
            if name in cfg.get("exclude_skills", []) or is_redirect(sdir):
                continue
            skill = os.path.join(plugins, name, "skills", name)
            os.makedirs(skill, exist_ok=True)
            for root, dirs, files in os.walk(sdir):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not SKIP_DIR_RE.search(d)]
                for f in files:
                    p = os.path.join(root, f)
                    rel = os.path.relpath(p, sdir)
                    if os.path.splitext(f)[1].lower() not in TEXT or os.path.getsize(p) > MAX or f == "README.md":
                        continue
                    text = open(p, encoding="utf8", errors="ignore").read()
                    if f == "command.md":
                        rel, text = "SKILL.md", to_skill_md(text, name)
                    if f == "decisions.md":
                        text = ledger_template(text)
                    text = bundle_shared(text, skill, name)
                    out = os.path.join(skill, scrub(rel, cfg))
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    open(out, "w", encoding="utf8").write(text)
            bundle_nested(skill, name)
            relink_shared_scripts(skill)
            relink_docs(skill)
            fix_code_vars(skill)
            placeholders(skill)
            add_dir_note(skill)
            add_agent_note(skill)
            # 함께 넣은 공용 파일과 모든 글을 한 번 더 바꾼다(공용 파일에도 개인 정보가 있다)
            for root, _, files in os.walk(skill):
                for f in files:
                    p = os.path.join(root, f)
                    if os.path.splitext(f)[1].lower() not in TEXT or os.path.getsize(p) > MAX:
                        os.remove(p)
                        continue
                    t = scrub(open(p, encoding="utf8", errors="ignore").read(), cfg)
                    open(p, "w", encoding="utf8").write(t)
            local = sorted({f"{h['rule']} {h['file']}" for h in portable_check.check(skill)})
            md = open(os.path.join(skill, "SKILL.md"), encoding="utf8").read() if os.path.exists(os.path.join(skill, "SKILL.md")) else ""
            desc = re.search(r"(?m)^description:\s*(.+)$", md)
            catalog.append({"name": name, "category": cat, "status": "참고용" if local else "설치해 씀",
                            "description": (desc.group(1).strip().strip('"') if desc else ""),
                            "local_deps": local})
            os.makedirs(os.path.join(plugins, name, ".claude-plugin"), exist_ok=True)
            gp = os.path.join(skill, "guide.json")
            short = json.load(open(gp, encoding="utf8"))["one_liner"] if os.path.exists(gp) else catalog[-1]["description"][:300]
            json.dump({"name": name, "description": short, "author": {"name": cfg.get("author", "")}, "license": "MIT"},
                      open(os.path.join(plugins, name, ".claude-plugin", "plugin.json"), "w", encoding="utf8"),
                      ensure_ascii=False, indent=2)
    json.dump(catalog, open(os.path.join(dst, "catalog.json"), "w", encoding="utf8"), ensure_ascii=False, indent=2)
    print(f"내보냄 {len(catalog)}개 · 설치해 씀 {sum(c['status'] == '설치해 씀' for c in catalog)} · 참고용 {sum(c['status'] == '참고용' for c in catalog)}")
    ch = changed(dst)
    if ch is None:
        print("바뀐 스킬: 모름(git 저장소가 아님) — 전부 본다")
    else:
        print(f"바뀐 스킬 {len(ch)}개: {', '.join(ch) or '없음'}")
        for c in catalog:  # 바뀐 스킬만 범용 검사 결과를 보인다(전체는 catalog.json)
            if c["name"] in ch and c["local_deps"]:
                print(f"  참고용 {c['name']}: {', '.join(c['local_deps'][:4])}")
    return check(dst)


def changed(dst: str):
    """지난 커밋 뒤 바뀐 스킬 이름 — git 저장소가 아니면 None."""
    import subprocess
    r = subprocess.run(["git", "-C", dst, "status", "--porcelain", "--", "plugins", "catalog.json"], capture_output=True, text=True)
    if r.returncode:
        return None
    names = {m.group(1) for m in re.finditer(r"plugins/([^/\s]+)/", r.stdout)}
    if "catalog.json" in r.stdout:
        try:
            old = {c["name"]: c for c in json.loads(subprocess.run(["git", "-C", dst, "show", "HEAD:catalog.json"], capture_output=True, text=True).stdout)}
            new = {c["name"]: c for c in json.load(open(os.path.join(dst, "catalog.json"), encoding="utf8"))}
            names |= {n for n in new if old.get(n) != new[n]}
        except (ValueError, OSError):
            pass
    return sorted(names)


def check(dst: str) -> int:
    try:
        cfg = load_private()
    except OSError as e:
        print("모름:", e)
        return 3
    bad = 0
    for root, dirs, files in os.walk(dst):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for f in files:
            p = os.path.join(root, f)
            hits = deny_hits(os.path.relpath(p, dst), cfg)
            try:
                hits += deny_hits(open(p, encoding="utf8", errors="ignore").read(), cfg)
            except OSError:
                print("모름:", p)
                return 3
            if hits:
                bad += 1
                print(f"✗ {os.path.relpath(p, dst)}: {sorted(set(hits))[:5]}")
    print("개인 정보 검사 통과" if not bad else f"개인 정보 남음: 파일 {bad}개")
    return 1 if bad else 0


def selftest() -> int:
    me, co = "/Us" + "ers/tester", "Ac" + "me"  # 시험 자료는 실행할 때 만든다(내보낼 때 바꿀 말에 걸리지 않게)
    cfg = {"replace": [[me, "~"], [co, "MyCompany"], ["\\b(App|Web)_(?!Example(?![A-Za-z0-9]))[A-Za-z0-9]+", "\\1_Example"]],
           "deny": ["[Aa]cme", "/Users/[a-z]", "\\b(App|Web)_(?!Example(?![A-Za-z0-9]))[A-Za-z0-9]+"]}
    assert scrub(me + "/x " + co + " App_Example", cfg) == "~/x MyCompany App_Example"
    assert deny_hits(scrub("Web_Example " + co.lower(), cfg), cfg) == [co.lower()]
    assert to_skill_md("---\ndescription: x\n---\nbody", "cap") == "---\nname: cap\ndescription: x\n---\nbody"
    assert to_skill_md("---\nname: a\n---\n", "b").startswith("---\nname: a")
    assert ledger_template("# 장부\n| a | b |\n|---|---|\n| 비밀 | 결정 |\n") == "# 장부\n| a | b |\n|---|---|\n"
    t = bundle_shared("run ~/.claude/skills/cap/tools/x.py and ~/.claude/commands/cap.md", "/nonexistent", "cap")
    assert t == "run ${CLAUDE_SKILL_DIR}/tools/x.py and ${CLAUDE_SKILL_DIR}/SKILL.md", t
    t2 = bundle_shared(HOME + "/.agents/workflows/cap.md", "/nonexistent", "cap")
    assert t2 == "${CLAUDE_SKILL_DIR}/workflow.md", t2
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for rel in (("one", "SKILL.md"), ("cat", "two", "SKILL.md"), ("cat", "three", "command.md")):
            os.makedirs(os.path.join(d, *rel[:-1]), exist_ok=True)
            open(os.path.join(d, *rel), "w").write("x")
        assert sorted(n for _, n, _ in sources(d)) == ["one", "three", "two"]
        # 개인 절대 링크 → 함께 든 사본 상대 링크 · 없으면 글만
        sk = os.path.join(d, "sk"); g = os.path.join(sk, "shared", "governance"); os.makedirs(g)
        open(os.path.join(g, "R_A.md"), "w").write("x")
        open(os.path.join(sk, "SKILL.md"), "w").write("---\nname: sk\ndescription: x\n---\n[A](file://~/" "coding/.agents/governance/R_A.md#s) [B](file://~/x/R_B.md) ${CLAUDE_SKILL_DIR}\n")
        relink_docs(sk); add_agent_note(sk); add_agent_note(sk)
        t = open(os.path.join(sk, "SKILL.md")).read()
        assert "[A](shared/governance/R_A.md#s) B " in t and "file://" not in t, t
        open(os.path.join(sk, "b.py"), "w").write('p = os.path.' 'expanduser("${CLAUDE_SKILL_DIR}/x.py")\n')
        fix_code_vars(sk)
        assert open(os.path.join(sk, "b.py")).read() == 'p = os.path.expandvars("${CLAUDE_SKILL_DIR}/x.py")\n'
        assert t.count("다른 AI(") == 1 and t.startswith("---\nname: sk"), t
    print("selftest 통과")
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    if len(a) == 2 and a[0] == "--check":
        return check(os.path.expanduser(a[1]))
    if len(a) == 1:
        return export(os.path.expanduser(a[0]))
    print(__doc__)
    return 3


if __name__ == "__main__":
    sys.exit(main())
