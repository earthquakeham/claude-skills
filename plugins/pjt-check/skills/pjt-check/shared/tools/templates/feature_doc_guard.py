#!/usr/bin/env python3
"""feature_doc_guard — **새 마이그레이션은 기획 문서(MANUAL.xlsx)와 함께 간다** (2026-10-12 /pjt-check 개선).

★★ 왜 필요한가 — 2026-10-10~11 이틀 동안 만든 기능 4개(세팅 단계 130 · 고객 단계 134 · 세팅 완료 확인 요청 135 ·
  촬영 전 동의 136)가 **S5 구현대상에 한 줄도 안 옮겨졌다.** 여정·완성기준 가드는 MANUAL.xlsx 가 스테이징될 때만 돌아,
  기능을 만드는 커밋이 MANUAL 을 안 건드리면 **검사 밖으로 빠졌다.** 도구 여섯이 전부 초록인 채 사람이 대조해서야 드러났다
  (목록에 없는 것은 셀 수 없다).

★★ **2026-11-05 — 신호를 하나 더했다.** 표를 안 만드는 기능은 위 신호에 안 걸린다. D-684 는 마이그레이션이 없어 기능 8개가
  S5 밖으로 나갔고(같은 구멍의 세 번째 · 09-01 · 09-12 · 11-05), 스캐너는 전부 초록이었다. `trace_id_guard` 는 새 파일만 보고
  `components/` 를 빼며 알리기만 하므로 그 자리를 못 막는다.

판정 — 커밋에 아래 신호가 있으면 둘 중 하나가 있어야 한다:
  신호 ㈎ **새로 추가된** `backend/migrations/*.sql`(또는 `supabase/migrations/*.sql`)
  신호 ㈏ `feat` 커밋이면서 `DECISIONS.yaml` 에 **새 결정 번호**를 더한다
  ⑴ `docs/pjt-start/MANUAL.xlsx` 가 같은 커밋에 스테이징 — 기능 행을 지금 적는다
  ⑵ 커밋 메시지에 `문서 무관:` + 이유 — 기능이 아닌 변경(보수·정리·데이터 손질)
  ★ 고친 마이그레이션은 보지 않는다 — 새 파일만 «새 기능»의 신호다.

종료코드 — 0 통과 · 1 막음 · 3 모름(git·메시지를 못 읽음 — 훅은 이것도 막는다)
사용 — .husky/commit-msg 에서 `python3 scripts/feature_doc_guard.py "$1"`
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANUAL = "docs/pjt-start/MANUAL.xlsx"
EXEMPT = "문서 무관:"
DECISIONS = "docs/pjt-start/DECISIONS.yaml"
MIGRATION_DIRS = ("backend/migrations/", "supabase/migrations/")


def new_decisions(diff: str) -> list[str]:
    """스테이징된 DECISIONS.yaml 차이에서 새로 더해진 결정 번호만 뽑는다."""
    return re.findall(r"(?m)^\+\s*-\s*id:\s*(D-\d+)\s*$", diff)


def is_feature(msg: str) -> bool:
    """제목 줄이 feat 인가 — 주석 줄(#)은 git 이 버리므로 뺀다."""
    first = next((l for l in msg.splitlines() if l.strip() and not l.startswith("#")), "")
    # `feat(x):` · `[feat]:` · `2026-07-22: [feat]:` 를 다 받는다 — /git-commit 이 뒤의 둘을 쓴다(2026-11-30 Web_Example 실측).
    return re.match(r"^(\d{4}-\d{2}-\d{2}:\s*)?\[?feat(\]|\(|!|:)", first) is not None


def signals(msg: str, added: list[str], diff: str) -> list[str]:
    out = [f for f in added if f.startswith(MIGRATION_DIRS) and f.endswith(".sql")]
    if is_feature(msg):
        out += new_decisions(diff)
    return out


def self_test() -> int:
    d = "+  - id: D-900\n+    date: 2026-11-05\n"
    cases = [
        ("feat(ui): 화면 (D-900)", [], d, ["D-900"]),
        ("fix(ui): 화면 (D-900)", [], d, []),
        ("feat(ui): 화면 (D-100)", [], "", []),
        ("docs: 기록", ["backend/migrations/200_a.sql"], "", ["backend/migrations/200_a.sql"]),
        ("# 주석\nfeat: 새 기능", [], d, ["D-900"]),
        ("[feat]: 화면 (D-900)", [], d, ["D-900"]),
        ("2026-07-22: [feat]: 화면 (D-900)", [], d, ["D-900"]),
    ]
    bad = [c for c in cases if signals(c[0], c[1], c[2]) != c[3]]
    print(f"feature_doc_guard --self-test: {len(cases) - len(bad)}/{len(cases)}")
    return 1 if bad else 0


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    if len(sys.argv) < 2:
        print("feature_doc_guard: 커밋 메시지 파일을 못 받았다 — 검사하지 못함")
        return 3
    try:
        msg = Path(sys.argv[1]).read_text(encoding="utf-8")
        added = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=A"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.split()
        staged = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.split()
        diff = subprocess.run(
            ["git", "diff", "--cached", "-U0", "--", DECISIONS],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"feature_doc_guard: 읽지 못했다({e}) — 검사하지 못함")
        return 3
    found = signals(msg, added, diff)
    if not found:
        return 0
    if MANUAL in staged:
        print(f"feature_doc_guard: 통과 — 신호 {len(found)}개 · 기획 문서 함께 스테이징")
        return 0
    if EXEMPT in msg:
        print(f"feature_doc_guard: 통과 — 「{EXEMPT}」 사유 기재")
        return 0
    print("✗ 새 기능이 기획 문서 없이 들어간다:")
    for f in found:
        print(f"   · {f}")
    print(f"   → {MANUAL} 의 S5 에 기능 행(관련 시나리오 · 완성기준)을 적어 함께 스테이징하거나,")
    print(f"     기능이 아닌 변경이면 커밋 메시지에 「{EXEMPT} 이유」를 적는다.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
