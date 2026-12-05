#!/usr/bin/env python3
"""직접 만든 스킬의 이름을 바꾸고, 그 스킬을 부르는 자리를 함께 고친다 (naming.md «이름을 바꿀 때»).

사용
  python3 rename_skill.py <옛이름> <새이름>            # 미리 보기: 바꿀 자리만 보여 준다(파일 안 바꿈)
  python3 rename_skill.py <옛이름> <새이름> --apply    # 적용
  python3 rename_skill.py --selftest

적용하면
  1. ~/dotfiles/skills/<분류>/<옛> → <새> (git mv), SKILL.md 의 name:·README 첫 줄
  2. 부르는 자리를 바꾼다 — 찾는 곳: ~/dotfiles(훅·도구·규칙·스킬·설명서·기억) · 각 프로젝트의 CLAUDE.md·AGENTS.md·docs/**/*.md
     낱말 경계로만 바꾼다: 앞뒤가 영문·숫자·'-'·'.' 이면 건드리지 않는다(.gitignore 같은 파일 이름 보호)
  3. settings.json skillOverrides 키
  4. 옛 이름 안내 명령(30일): skills/<분류>/<옛>/command.md — 사용자가 /<옛> 을 치면 새 이름을 알리고 그것을 실행
  5. decisions.md 에 '안내 지움: <30일 뒤>' 한 줄
  6. Antigravity 배포본(~/.gemini/antigravity-ide/global_workflows): 새 이름 복사·옛 이름 제거
  7. dot.py link → map → check
지난 기록(optimize-skill/decisions.md 의 기존 줄, .git, 세션 노트)은 바꾸지 않는다.

종료코드: 0 성공 · 1 실패(찾지 못함·이미 있음·check 실패)
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HOME = os.path.expanduser("~")
DOT = f"{HOME}/dotfiles"
SKIP_DIRS = {".git", "__pycache__", "node_modules", "state", "specs", "reports", "build", "dist", ".next", "Pods",
             ".gradle", "temporary", "DerivedData"}  # specs·reports 는 지난 기록이라 바꾸지 않는다
TEXT = (".md", ".py", ".sh", ".json", ".yaml", ".yml", ".txt", ".mjs", ".js", ".html", ".plist")


def pattern(old: str) -> re.Pattern:
    return re.compile(rf"(?<![A-Za-z0-9_.\-]){re.escape(old)}(?![A-Za-z0-9_\-])")


def path_pattern(old: str) -> re.Pattern:
    """실행 경로 자리만: skills/<옛>/ · commands/<옛>.md — 프로젝트의 지난 기록 속 낱말은 두고 경로만 고친다."""
    return re.compile(rf"(?:(?<=skills/)|(?<=commands/)){re.escape(old)}(?=/|\.md)")


def walk(root: str) -> list[str]:
    out = []
    for r, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        out += [os.path.join(r, n) for n in names if n.endswith(TEXT)]
    return out


def targets(old: str) -> list[tuple[str, re.Pattern]]:
    """(파일, 바꿀 무늬) — dotfiles 와 프로젝트 CLAUDE.md·AGENTS.md 는 낱말 전부, 프로젝트의 나머지는 경로만."""
    word, path = pattern(old), path_pattern(old)
    out = [(f, word) for f in walk(DOT) if not f.endswith(("optimize-skill/decisions.md", "optimize-skill/naming.md"))]  # 장부·규칙의 예시는 지난 이름 그대로
    for proj in glob.glob(f"{HOME}/coding/projects/*/"):
        heads = {proj + "CLAUDE.md", proj + "AGENTS.md"}
        out += [(f, word) for f in heads if os.path.isfile(f)]
        out += [(f, path) for f in walk(proj) if f not in heads]
    return out


def hits(files: list[tuple[str, re.Pattern]]) -> list[tuple[str, int, str]]:
    out = []
    for f, pat in files:
        try:
            for i, line in enumerate(open(f, encoding="utf8"), 1):
                if pat.search(line):
                    out.append((f, i, line.rstrip()[:160]))
        except (OSError, UnicodeDecodeError):
            pass
    return out


def find_dir(name: str) -> str | None:
    found = glob.glob(f"{DOT}/skills/*/{name}")
    return found[0] if found else None


def redirect_stub(old: str, new: str, until: str) -> str:
    return (f"---\ndescription: 옛 이름 안내 — /{old} 는 /{new} 로 바뀌었다({until} 까지 안내)\n"
            f"disable-model-invocation: true\n---\n\n"
            f"이 명령은 이름이 `/{new}` 로 바뀌었다(이름 규칙: ${CLAUDE_SKILL_DIR}/naming.md).\n"
            f"사용자에게 «/{old} 는 /{new} 로 바뀌었다»고 한 줄 알린 뒤, 받은 인자 그대로 `/{new}` 를 실행하라.\n")


def apply(old: str, new: str) -> int:
    src = find_dir(old)
    if not src:
        print(f"✗ ~/dotfiles/skills/*/{old} 없음"); return 1
    if find_dir(new):
        print(f"✗ {new} 가 이미 있다"); return 1
    files = targets(old)
    dst = os.path.join(os.path.dirname(src), new)
    subprocess.run(["git", "-C", DOT, "mv", src, dst], check=True)
    files = [(f.replace(src + "/", dst + "/"), pat) for f, pat in files]
    changed, repos = 0, set()
    for f, pat in files:
        if not os.path.isfile(f):
            continue
        try:
            t = open(f, encoding="utf8").read()
        except UnicodeDecodeError:
            continue
        n = pat.sub(new, t)
        if n != t:
            open(f, "w", encoding="utf8").write(n); changed += 1
            if not f.startswith(DOT):
                repos.add(f)
    st = f"{DOT}/settings/settings.json"
    d = json.load(open(st, encoding="utf8"))
    ov = d.get("skillOverrides", {})
    if old in ov:
        d["skillOverrides"] = {(new if k == old else k): v for k, v in ov.items()}
        open(st, "w", encoding="utf8").write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    until = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    os.makedirs(src)
    open(f"{src}/command.md", "w", encoding="utf8").write(redirect_stub(old, new, until))
    ledger = f"{DOT}/skills/meta/optimize-skill/decisions.md"
    with open(ledger, "a", encoding="utf8") as fh:
        fh.write(f"| {datetime.date.today()} | {old} → {new} | 이름 변경 · 안내 지움: {until} | naming.md 규칙 · 부르는 자리 {changed}개 파일 갱신 |\n")
    gw = f"{HOME}/.gemini/antigravity-ide/global_workflows"
    if os.path.isfile(f"{dst}/workflow.md") and os.path.isdir(gw):
        shutil.copy(f"{dst}/workflow.md", f"{gw}/{new}.md")
        if os.path.exists(f"{gw}/{old}.md"):
            os.remove(f"{gw}/{old}.md")
    for link in (f"{HOME}/.claude/skills/{old}", f"{HOME}/.claude/commands/{old}.md", f"{HOME}/.agents/workflows/{old}.md"):
        if os.path.islink(link):
            os.remove(link)  # 옛 링크 — dot.py link 가 새 이름과 안내 명령을 다시 잇는다
    for cmd in ("link", "map", "check"):
        r = subprocess.run([sys.executable, f"{DOT}/dot.py", cmd], capture_output=True, text=True)
        if cmd == "check" and r.returncode != 0:
            print(r.stdout, r.stderr); return 1
    print(f"✓ {old} → {new} · 파일 {changed}개 갱신 · 안내 {until} 까지")
    for f in sorted(repos):
        print(f"  프로젝트 파일(그 저장소에서 커밋): {f.replace(HOME, '~')}")
    return 0


def selftest() -> int:
    p = pattern("optimize-mac")
    assert p.search("/optimize-mac 실행") and p.search("`optimize-mac`") and p.search("skills/ops/optimize-mac/")
    assert not p.search("mac-care-old") and not p.search("my-mac-care")
    g = pattern("gitignore")
    assert not g.search(".gitignore 에 추가") and g.search("/gitignore 명령")
    assert "disable-model-invocation: true" in redirect_stub("a", "b", "2027-01-01")
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "x.md"); open(f, "w").write("/legal-kit 을 쓴다\nrule-kits 는 아님\n")
        assert [h[1] for h in hits([(f, pattern("legal-kit"))])] == [1]
    pp = path_pattern("legal-kit")
    assert pp.sub("legal-kit", "~/.claude/skills/legal-kit/scripts/x.py (legal-kit)") == "~/.claude/skills/legal-kit/scripts/x.py (legal-kit)"
    assert pp.sub("n", "commands/legal-kit.md") == "commands/n.md" and not pp.search("skills/rule-kits/")
    print("selftest 통과")
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    if len(a) < 2:
        print(__doc__); return 1
    old, new = a[0], a[1]
    if "--apply" in a:
        return apply(old, new)
    hs = hits(targets(old))
    for f, i, line in hs:
        print(f"{f.replace(HOME, '~')}:{i}: {line}")
    print(f"— 미리 보기: {len(hs)}줄 · {len({h[0] for h in hs})}개 파일 (적용은 --apply)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
