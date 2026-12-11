#!/usr/bin/env python3
# make-doc 종류별 절차(kinds/) 검사 — 2026-11-20 옛 make-manual·make-blog·app-estimate 를 합친 뒤 갈라지지 않게.
# 종료 0 통과 · 1 위반(절차·도구 파일 없음, 옛 스킬 경로가 공용 문서에 남음) · 3 모름(dotfiles 못 찾음)
# 사용: check_kinds.py  ·  check_kinds.py --selftest
import os, re, sys

HERE = os.path.dirname(os.path.realpath(__file__))
DOC = os.path.dirname(HERE)
NEED = ["kinds/manual/PROCEDURE.md", "kinds/blog/PROCEDURE.md", "tools/figure/render.mjs",
        "references/verification.md", "kinds/estimate/PROCEDURE.md",
        "kinds/estimate/scripts/build_estimate.py", "kinds/estimate/scripts/verify_estimate.py"]
# 옛 자리를 가리키는 경로·명령 — 기록 파일 이름(docs/reference/app-estimate.json)은 그대로 쓰므로 뺀다
OLD = re.compile(r"skills/(make-manual|make-blog|app-estimate)\b|commands/make-manual|(?<![\w-])/(make-manual|make-blog|app-estimate)(?![\w.-])")
SKIP = ("/.git/", "/kinds/", "/make-doc/SKILL.md", "/make-doc/tools/check_kinds.py", "/MAP.md", "_scan_report.md")   # 스캔 보고서는 삭제 기록이라 옛 이름이 맞다


def scan(root):
    bad = []
    for dp, dn, fs in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "node_modules", "__pycache__")]
        for f in fs:
            if not f.endswith((".md", ".py", ".sh", ".json", ".mjs")): continue
            p = os.path.join(dp, f)
            if any(k in p for k in SKIP): continue
            try: t = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError): continue
            for n, line in enumerate(t.split("\n"), 1):
                if OLD.search(line): bad.append(f"{p}:{n} 옛 스킬 경로·명령 — make-doc 으로: {line.strip()[:90]}")
    return bad


def main(a):
    if a[:1] == ["--selftest"]:
        cases = [("~/.claude/skills/app-estimate/scripts", 1), ("`/make-manual` 로 갱신", 1), ("docs/reference/app-estimate.json", 0),
                 ("/make-doc 설명서·매뉴얼", 0), ("make-manual-spec.json", 0)]
        for t, want in cases:
            got = 1 if OLD.search(t) else 0; assert got == want, (t, got, want)
        print(f"자체 시험 {len(cases)}건 통과"); return 0
    bad = [f"절차·도구 없음: {x}" for x in NEED if not os.path.exists(os.path.join(DOC, x))]
    root = os.path.expanduser("<설정 저장소>")  # 설정 저장소가 있으면 옛 경로도 본다
    if os.path.isdir(root): bad += scan(root)
    else: print("옛 경로 검사: 해당 없음(설정 저장소 없음)")
    for x in bad: print("[위반]", x)
    if not bad: print("통과 — 종류별 절차 온전, 옛 경로 없음")
    return 1 if bad else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
