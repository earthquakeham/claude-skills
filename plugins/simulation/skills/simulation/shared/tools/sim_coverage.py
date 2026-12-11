#!/usr/bin/env python3
"""/simulation 전수 대조 — «전체 목록»의 모든 줄에 판정과 증거가 붙었는가.

쓰임   python3 ${CLAUDE_SKILL_DIR}/shared/tools/sim_coverage.py <coverage.json>      # 대조 + 항목별 요약
       python3 ${CLAUDE_SKILL_DIR}/shared/tools/sim_coverage.py --selftest

종료코드  0 통과 · 1 실패(빈 줄·증거 없음·등록 안 된 모름) · 3 모름(파일 없음·고른 항목의 목록이 비었음)

coverage.json
  { "selected": ["A","C"],                       # 시작 면담에서 고른 항목
    "allowed_unknown": ["실결제", "카메라"],       # 프로필 ⑦ «못 보는 것»에 등록된 사유
    "items": { "A": [ { "id": "consult/who#저장", "what": "…",
                        "verdict": "pass|defect|awkward|unknown",
                        "evidence": "shots/a-001.png 또는 DB 조회문", "reason": "모름일 때 사유" } ] } }
"""
import json
import sys
from pathlib import Path

VERDICTS = {"pass": "통과", "defect": "결함", "awkward": "어색함", "unknown": "모름"}
IMAGE = (".png", ".jpg", ".jpeg", ".webp")


def check(data: dict, base: Path) -> tuple[int, list[str], list[str]]:
    """(종료코드, 요약 줄, 문제 줄)"""
    selected = data.get("selected") or []
    items = data.get("items") or {}
    allowed = data.get("allowed_unknown") or []
    if not selected:
        return 3, [], ["고른 항목(selected)이 없다"]
    summary, problems, code = [], [], 0
    # 항목 U(안내·순서 대조)는 고르지 않아도 매번 돈다 — 목록이 비면 «안 돌림»이라 통과로 섞지 않는다(2026-12-03)
    if not items.get("U"):
        problems.append("[U] 안내·순서 대조 목록이 비었다 — sim_guidance.mjs 를 돌려 items.U 를 채운다")
        code = 3
    keys = list(selected) + (["U"] if "U" not in selected and items.get("U") else [])
    for key in keys:
        rows = items.get(key) or []
        if not rows:
            problems.append(f"[{key}] 전체 목록이 비었다 — 목록을 뽑지 않았다")
            code = max(code, 3)
            continue
        count = dict.fromkeys(VERDICTS, 0)
        for r in rows:
            rid, v = r.get("id", "?"), r.get("verdict")
            if v not in VERDICTS:
                problems.append(f"[{key}] {rid} — 판정이 없다")
                continue
            count[v] += 1
            ev = (r.get("evidence") or "").strip()
            if v == "unknown":
                reason = (r.get("reason") or "").strip()
                if not any(a in reason for a in allowed):
                    problems.append(f"[{key}] {rid} — 등록 안 된 모름(사유: {reason or '없음'})")
            elif not ev:
                problems.append(f"[{key}] {rid} — 증거가 없다")
            elif ev.lower().endswith(IMAGE) and not (base / ev).exists():
                problems.append(f"[{key}] {rid} — 증거 파일이 없다({ev})")
        done = sum(count.values())
        summary.append(f"{key}: 전체 {len(rows)} · 확인 {done} · " + " · ".join(f"{VERDICTS[k]} {n}" for k, n in count.items()))
    if code == 0 and problems:
        code = 1
    return code, summary, problems


def selftest() -> int:
    base = Path(".")
    U = [{"id": "/x#안내:위 버튼", "verdict": "pass", "evidence": "위 에 있음: 검색"}]
    ok = {"selected": ["A"], "allowed_unknown": ["실결제"], "items": {"U": U, "A": [
        {"id": "a1", "verdict": "pass", "evidence": "select count(*) …"},
        {"id": "a2", "verdict": "unknown", "reason": "실결제라 못 봄"}]}}
    cases = [
        (ok, 0, "전부 판정·증거 있음"),
        ({**ok, "items": {"U": U, "A": [{"id": "a1"}]}}, 1, "판정 빈 줄"),
        ({**ok, "items": {"U": U, "A": [{"id": "a1", "verdict": "pass"}]}}, 1, "증거 없음"),
        ({**ok, "items": {"U": U, "A": [{"id": "a1", "verdict": "unknown", "reason": "시간 부족"}]}}, 1, "등록 안 된 모름"),
        ({**ok, "items": {"U": U, "A": [{"id": "a1", "verdict": "pass", "evidence": "없는파일.png"}]}}, 1, "증거 파일 없음"),
        ({**ok, "items": {"U": U}}, 3, "목록을 안 뽑음"),
        ({**ok, "items": {"A": ok["items"]["A"]}}, 3, "안내·순서 대조(U)를 안 돌림"),
        ({**ok, "items": {"U": [{"id": "u1", "verdict": ""}], "A": ok["items"]["A"]}}, 1, "U 판정 빈 줄"),
        ({"selected": [], "items": {}}, 3, "고른 항목 없음"),
    ]
    bad = 0
    for data, want, name in cases:
        got = check(data, base)[0]
        print(("✓" if got == want else "✗"), name, f"(기대 {want} · 실제 {got})")
        bad += got != want
    return 1 if bad else 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 3
    if sys.argv[1] == "--selftest":
        return selftest()
    path = Path(sys.argv[1])
    if not path.exists():
        print(f"모름 — {path} 가 없다")
        return 3
    code, summary, problems = check(json.loads(path.read_text()), path.parent)
    print("\n".join(summary))
    for p in problems[:50]:
        print("✗", p)
    if len(problems) > 50:
        print(f"… 외 {len(problems) - 50}건")
    print({0: "통과 — 빠진 줄 없음", 1: f"실패 — {len(problems)}건", 3: "모름 — 검사하지 못했다"}[code])
    return code


if __name__ == "__main__":
    sys.exit(main())
