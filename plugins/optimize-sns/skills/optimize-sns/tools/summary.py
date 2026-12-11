#!/usr/bin/env python3
"""optimize-sns 현황 요약 — 프로젝트 도구(sns_report.py) 없이도 SNS × 계정 판정을 한 표로 본다.

  python3 ${CLAUDE_SKILL_DIR}/tools/summary.py

진행표가 있는 모든 SNS(instagram·tiktok·threads·youtube)의 계정마다 done 을 돌려 브랜드·판정·마지막 줄을 찍는다.
종료코드: 0 모두 완료 · 1 위반 있음 · 3 남은 일·못 읽음·브랜드 모름 있음
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CMD = {"instagram": [os.path.join(ROOT, "instagram", "tools", "check_insta.py")]}
for _s in ("tiktok", "threads", "youtube"):
    CMD[_s] = [os.path.join(ROOT, "tools", "check_sns.py"), _s]
LABEL = {0: "완료", 1: "위반", 3: "남은 일"}


def rows():
    for sns, cmd in CMD.items():
        sd = os.path.join(ROOT, sns, "state")
        if not os.path.isdir(sd):
            continue
        for fn in sorted(os.listdir(sd)):
            if not fn.endswith(".json"):
                continue
            acct = fn[:-5]
            try:
                with open(os.path.join(sd, fn), encoding="utf-8") as f:
                    brand = str(json.load(f).get("brand") or "")
            except (OSError, ValueError):
                brand = ""
            r = subprocess.run([sys.executable, *cmd, "done", acct], capture_output=True, text=True)
            last = (r.stdout.strip().splitlines() or ["(출력 없음)"])[-1]
            yield sns, acct, brand or "(브랜드 모름)", LABEL.get(r.returncode, "못 읽음"), last


def main() -> int:
    out = list(rows())
    if not out:
        print("? 진행표가 하나도 없음")
        return 3
    print("| SNS | 계정 | 브랜드 | 판정 | done 마지막 줄 |\n|---|---|---|---|---|")
    for r in out:
        print("| " + " | ".join(r) + " |")
    marks = [r[3] for r in out]
    unknown_brand = sum(1 for r in out if r[2] == "(브랜드 모름)")
    print(f"계정 {len(out)} · 완료 {marks.count('완료')} · 남은 일 {marks.count('남은 일')} · 위반 {marks.count('위반')} · 못 읽음 {marks.count('못 읽음')} · 브랜드 모름 {unknown_brand}")
    if "위반" in marks:
        return 1
    return 3 if set(marks) - {"완료"} or unknown_brand else 0


if __name__ == "__main__":
    sys.exit(main())
