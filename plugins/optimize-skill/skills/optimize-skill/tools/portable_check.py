#!/usr/bin/env python3
"""공유용 범용 검사(portable: guarded — 이 파일은 개인 경로 무늬를 찾는 도구라 자신을 검사하지 않는다) — 스킬이 남의 컴퓨터(다른 사용자·다른 운영체제·다른 폴더 구조)에서도 도는가.

사용
  python3 portable_check.py <스킬 폴더…>           # 정적 검사
  python3 portable_check.py --run <스킬 폴더…>     # + 빈 집(HOME=임시 폴더)에서 --selftest 를 가진 스크립트를 돌려 본다
  python3 portable_check.py --json <스킬 폴더…>
  python3 portable_check.py --selftest
판정(종료코드): 0 통과 · 1 걸림 · 3 모름(폴더를 못 읽음)
규칙(portable.md 와 같은 번호)
  U1 개인 경로 — /Users/<이름>, /home/<이름>, ~/dotfiles·~/coding·~/.agents, 개인 드라이브
  U2 한 운영체제 전용 명령·경로를 갈래 없이 씀 — pbcopy·osascript·open -a·say·launchctl·~/Library …
     파일 안에 운영체제 갈래(platform.system·sys.platform·uname·process.platform·«맥이 아니면»)가 있거나
     SKILL.md 에 `portable: macos-only` 선언이 있으면 통과(전용 스킬은 선언하고 다른 OS 에선 알리고 멈춘다)
  U3 개인 앱·자료(옵시디언·내 노트 볼트)를 설정 없이 씀 — SKILL.md 가 ~/.config/claude-skills 설정을 말하면 통과
  U4 내 전용 도구(dot.py 등)를 조건 없이 부름 — 같은 줄에 «있으면»·exists 가 있으면 통과(코드는 위아래 세 줄)
  예외: 코드에서 환경 변수로 바꿀 수 있는 기본값(environ·process.env) · 파일에 `portable: guarded` 표시
       (개인 자리를 쓰지만 없으면 «모름»으로 알리고 멈추는 것을 사람이 확인한 파일 — 검사 도구·내보내기 도구 자신 등)
  U5 (--run) 빈 집에서 --selftest 가 실패
  U8 공용 스킬 표준(Agent Skills — Claude·Codex·Gemini CLI·Cursor·Copilot 등이 같이 읽는 꼴)을 어김 —
     SKILL.md 머리말 name 이 폴더 이름과 같고 소문자·숫자·하이픈 64자 안 · description 이 있고 1024자 안
  U9 한 AI 에만 있는 값에 코드가 기댐 — 스크립트가 CLAUDE_SKILL_DIR·CLAUDE_PLUGIN_ROOT·CLAUDE_PROJECT_DIR 를
     대신할 길(자기 파일 위치 __file__·$0·import.meta, 기본값 :-·||·??·.get) 없이 쓰거나, ~/.claude 자리를
     «없으면» 처리 없이 읽음(위아래 세 줄 안) · `portable: guarded` 파일은 통과
     (SKILL.md 글의 Claude 전용 말 — 객관식 질문 도구·${CLAUDE_SKILL_DIR} — 은 내보내기가 «다른 AI 에서 쓸 때» 절을 붙여 푼다)
보지 않는 곳: guide.json · shared/hooks(설치만으로 켜지지 않음) · 스크립트 주석 줄
  shared/governance(함께 넣은 규칙 문서)는 U1(개인 경로)만 본다
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile

TEXT = {".md", ".py", ".sh", ".mjs", ".js", ".ts", ".json", ".yml", ".yaml", ".toml"}
CODE = {".py", ".sh", ".mjs", ".js", ".ts"}
SKIP = ("guide.json", "shared/hooks", "node_modules", "__pycache__")
DOCS_ONLY_U1 = "shared/governance"  # 함께 넣은 규칙 문서 — 개인 경로만 본다
U1 = re.compile(r"/Users/(?!<)[A-Za-z0-9._-]+|/home/(?!<)[A-Za-z0-9._-]+|~/(dotfiles|coding|\.agents)\b|<내 드라이브>|/CloudStorage/"
                r"|(\$\{?HOME\}?/|\bHOME,\s*[\"']|homedir\(\),\s*[\"'])(dotfiles|coding|\.agents)\b")  # 코드 안의 홈 아래 개인 폴더
U2 = re.compile(r"\b(pbcopy|pbpaste|osascript|afplay|sips|launchctl|mdfind|diskutil|tmutil|pmset|scutil)\b|\bopen -[aRg]\b|\bsay\s+[\"'-]|\bdefaults (read|write)\b|~/Library/")
BRANCH = re.compile(r"platform\.system|sys\.platform|\buname\b|process\.platform|os\.name|\$OSTYPE|맥이 아니면|macOS 가 아니면|운영체제(별|마다)")
U3 = re.compile(r"iCloud~md~obsidian|[Oo]bsidian/|obsidian://|[Oo]bsidian (vault|볼트)|옵시디언 ?(볼트|폴더|히스토리|에 (기록|저장))")  # 경로·저장 자리로 쓰는 것만(근거로 말하는 것은 아님)
U4 = re.compile(r"\bdot\.py\b")
COND = re.compile(r"있으면|없으면|있을 때|exists|isfile|isdir|\[ -[efd] ")
COMMENT = re.compile(r"^\s*(#|//|\*|/\*)")
OVERRIDE = re.compile(r"environ|getenv|process\.env")  # 환경 변수로 바꿀 수 있는 기본값
AGENT_ENV = re.compile(r"CLAUDE_(SKILL_DIR|PLUGIN_ROOT|PROJECT_DIR)")
AGENT_HOME = re.compile(r"~/\.claude/|[\"']\.claude/|\$HOME/\.claude/")
SELF_LOC = re.compile(r"__file__|\$0\b|BASH_SOURCE|import\.meta|:-|\|\||\?\?|\.get\(|getenv")
USAGE = re.compile(r"^\s*(쓰임\s*)?(python3?|node|bash|sh)\s|echo |print\(|고치기:|사용[:：]|assert |<code>|<!--|`")  # 쓰는 법 안내 글
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def frontmatter(skill: str) -> list[dict]:
    """U8 — Agent Skills 표준 머리말(name·description)."""
    md = os.path.join(skill, "SKILL.md")
    if not os.path.exists(md):
        return []  # command.md 원본은 내보내기가 SKILL.md 로 바꾸며 name 을 넣는다
    t = open(md, encoding="utf8", errors="ignore").read()
    head = t.split("---", 2)[1] if t.startswith("---") and t.count("---") >= 2 else ""
    name = re.search(r"(?m)^name:\s*[\"']?([^\"'\n]*)", head)
    desc = re.search(r"(?m)^description:\s*(.*)$", head)
    folder = os.path.basename(os.path.normpath(skill))
    bad = []
    if not name or name.group(1).strip() != folder or not NAME_RE.match(folder) or len(folder) > 64:
        bad.append(f"name 이 폴더 이름({folder})과 다르거나 소문자·숫자·하이픈 64자 밖")
    d = desc.group(1).strip().strip('"\'') if desc else ""
    if not d or len(d) > 1024:
        bad.append(f"description 없음 또는 1024자 넘음({len(d)}자)")
    return [{"rule": "U8", "file": "SKILL.md", "line": 1, "text": b} for b in bad]


def files(skill: str):
    for root, dirs, fs in os.walk(skill):
        dirs[:] = [d for d in dirs if d not in ("node_modules", "__pycache__", ".git")]
        for f in fs:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, skill)
            if os.path.splitext(f)[1].lower() in TEXT and not rel.startswith(SKIP) and f not in SKIP:
                yield p, rel


def check(skill: str) -> list[dict]:
    md = os.path.join(skill, "SKILL.md")
    head = open(md, encoding="utf8", errors="ignore").read() if os.path.exists(md) else ""
    mac_only = "portable: macos-only" in head
    has_cfg = "~/.config/claude-skills" in head
    out = []
    for p, rel in files(skill):
        text = open(p, encoding="utf8", errors="ignore").read()
        code = os.path.splitext(p)[1] in CODE
        branched = mac_only or bool(BRANCH.search(text))
        guarded = "portable: guarded" in text
        file_cfg = has_cfg or "~/.config/claude-skills" in text  # 그 파일이 설정 자리를 읽으면 통과  # 개인 자리를 쓰되 없으면 알리고 멈추는 것을 확인한 파일
        lines = text.splitlines()
        docs_only = rel.startswith(DOCS_ONLY_U1)
        for n, line in enumerate(lines, 1):
            if code and COMMENT.match(line):
                continue
            near = "\n".join(lines[max(0, n - 4):n + 3]) if code else line  # 코드는 위아래 세 줄 안의 조건을 본다
            for rule, ok in (("U1", not guarded and U1.search(line) and not (code and OVERRIDE.search(line))),
                             ("U2", not docs_only and not branched and U2.search(line)),
                             ("U3", not docs_only and not file_cfg and not guarded and U3.search(line)),
                             ("U4", not docs_only and not guarded and U4.search(line) and not COND.search(near)),
                             ("U9", code and not guarded and not USAGE.search(line) and (
                                 (AGENT_ENV.search(line) and not SELF_LOC.search(near))
                                 or (AGENT_HOME.search(line) and not COND.search(near) and not OVERRIDE.search(line))))):
                if ok:
                    out.append({"rule": rule, "file": rel, "line": n, "text": line.strip()[:120]})
    return frontmatter(skill) + out


def run(skill: str) -> list[dict]:
    out = []
    for p, rel in files(skill):
        if not p.endswith(".py") or not re.search(r"--selftest(?![\w-])", open(p, encoding="utf8", errors="ignore").read()):
            continue
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home)
            r = subprocess.run([sys.executable, "-I", os.path.abspath(p), "--selftest"], capture_output=True, text=True, env=env, cwd=home, timeout=120)
        if r.returncode != 0:
            out.append({"rule": "U5", "file": rel, "line": 0, "text": (r.stderr or r.stdout).strip().splitlines()[-1:][0][:120] if (r.stderr or r.stdout).strip() else f"종료 {r.returncode}"})
    return out


def selftest() -> int:
    with tempfile.TemporaryDirectory() as d:
        s = os.path.join(d, "a")
        os.makedirs(os.path.join(s, "tools"))
        open(os.path.join(s, "SKILL.md"), "w").write("---\nname: a\ndescription: x\n---\n노트는 ~/dotfiles/x 에 · 옵시디언 볼트에 쓴다\n`python3 ~/dotfiles/dot.py check`\n옵시디언 노트 84회가 근거다\n")
        open(os.path.join(s, "tools", "x.py"), "w").write("# pbcopy 주석은 안 셈\nimport subprocess, os\nsubprocess.run(['pbcopy'])\nD = os.path.join(HOME, 'dotfiles')\nschemas = ('auth', 'vault')\n")
        got = sorted((f["rule"], f["line"]) for f in check(s))
        assert got == [("U1", 4), ("U1", 5), ("U1", 6), ("U2", 3), ("U3", 5), ("U4", 6)], got
        open(os.path.join(s, "SKILL.md"), "w").write("---\nname: a\ndescription: x\n---\n<!-- portable: macos-only -->\n설정은 ~/.config/claude-skills/a.json\nObsidian 볼트가 있으면 쓴다 · dot.py 가 있으면 돌린다\n")
        open(os.path.join(s, "tools", "x.py"), "w").write("import sys, os\nif sys.platform == 'darwin': pass  # pbcopy\np = 'dot.py'\nif os.path.exists(p): pass\n")
        assert check(s) == [], check(s)
        open(os.path.join(s, "tools", "y.py"), "w").write("import os,sys\nif '--selftest' in sys.argv: sys.exit(0 if os.path.exists(os.path.expanduser('~/x')) else 1)\n")
        assert [f["rule"] for f in run(s)] == ["U5"]
        here = os.getcwd(); os.chdir(d)
        try:  # 상대 경로로 받아도 빈 집에서 파일을 찾는다
            assert [f["file"] for f in run("a")] == [os.path.join("tools", "y.py")]
        finally:
            os.chdir(here)
        open(os.path.join(s, "tools", "z.py"), "w").write("import os\nR = os.environ.get('R') or os.path.join(HOME, 'dotfiles')\n")
        open(os.path.join(s, "tools", "g.py"), "w").write("# portable: guarded\nD = '~/dotfiles'\n")
        assert [f for f in check(s) if f["file"].endswith(("z.py", "g.py"))] == []
        # U8 표준 머리말 · U9 한 AI 전용 값
        b = os.path.join(d, "b")
        os.makedirs(os.path.join(b, "tools"))
        open(os.path.join(b, "SKILL.md"), "w").write("---\nname: B_x\n---\n본문\n")
        open(os.path.join(b, "tools", "k.py"), "w").write("import os\nP = os.environ['CLAUDE_PROJECT_DIR']\n\n\n\nS = open(os.path.expanduser('~/.claude/state.json'))\n")
        got = sorted(f["rule"] for f in check(b))
        assert got == ["U8", "U8", "U9", "U9"], got
        open(os.path.join(b, "SKILL.md"), "w").write("---\nname: b\ndescription: 쓸 때\n---\n본문\n")
        open(os.path.join(b, "tools", "k.py"), "w").write("import os\nP = os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd()\n\n\n\nq = os.path.expanduser('~/.claude/x')\nS = open(q) if os.path.exists(q) else None\n# python3 ${CLAUDE_SKILL_DIR}/tools/k.py\n")
        assert check(b) == [], check(b)
        g = os.path.join(s, "shared", "governance")
        os.makedirs(g)
        open(os.path.join(g, "r.md"), "w").write("[규칙](file://~/coding/x.md) · pbcopy 예시\n")
        assert sorted(f["rule"] for f in check(s) if f["file"].startswith("shared")) == ["U1"], check(s)
    print("selftest 통과")
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    do_run, as_json = "--run" in a, "--json" in a
    dirs = [x for x in a if not x.startswith("--")]
    if not dirs:
        print(__doc__)
        return 3
    report, bad = {}, 0
    for d in dirs:
        d = os.path.expanduser(d)
        if not os.path.isdir(d):
            print("모름:", d)
            return 3
        hits = check(d) + (run(d) if do_run else [])
        report[os.path.basename(os.path.normpath(d))] = hits
        bad += bool(hits)
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        for name, hits in report.items():
            print(f"{'✓' if not hits else '✗'} {name}" + (f" — {len(hits)}건 ({', '.join(sorted({h['rule'] for h in hits}))})" if hits else ""))
            for h in hits[:5]:
                print(f"    {h['rule']} {h['file']}:{h['line']} {h['text']}")
        print(f"통과 {len(report) - bad} · 걸림 {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
