#!/usr/bin/env python3
"""SessionStart 배너 — docs/pjt-start/STATE.yaml 의 재개 포인터를 1줄로 복원한다.

/pjt-start 공통 규율 「재개 포인터(STATE.yaml) [필수]」의 집행 장치.
세션 중단·컨텍스트 압축·사용자 부재 뒤에도 "지금 어디인지"가 이 한 줄로 돌아온다.

의존성 없음(표준 라이브러리만) — PyYAML 은 이 환경에 없다(2026-08-19 실측).

실물 STATE.yaml 은 프로젝트마다 모양이 다르다(2026-08-19 4개 프로젝트 실측):
평면 키 · 중첩(`current: {stage, gate}`) · 블록 스칼라(`sub_state: |`) · 리스트
(`pending_decisions: [D-001, ...]`) · 날짜 뒤 꼬리말(`updated: 2026-07-03 (V1 착수)`).
그래서 파서는 관대하게, 키는 별칭으로 받는다 — 형식을 강요하면 기존 파일이 전부 "미기재"가 된다.

동작:
  · STATE.yaml 있음            → 배너 1줄 (14일 이상 미갱신이면 경고 덧붙임)
  · pjt-start 프로젝트인데 없음 → 경고 1줄 (필수 산출물 결손)
  · pjt-start 프로젝트가 아님   → 아무것도 출력하지 않는다 (조용히 종료)
"""
import os
import re
import sys
from datetime import date

STALE_DAYS = 14
# 배너는 **한 줄**이다 — 항목별 상한을 둬 터미널에서 접히지 않게 한다(합계 ≤ 약 190자).
# 실측 2026-08-19: 상한 없이 붙였더니 App_Example 배너가 300자를 넘어 배너 구실을 못 했다.
CAP = {"stage": 60, "next": 70, "waiting": 28, "lock": 22}

# 화면에 쓸 값 ← 실물에서 관측된 키 이름들 (앞의 것이 우선)
ALIASES = {
    "stage": ("current.stage", "stage", "current_stage", "current", "phase", "step"),
    "next": ("next_action", "next", "current.next_action", "next_step"),
    "waiting": ("awaiting_decision", "pending_decisions", "pending_decision", "waiting"),
    "lock": ("phase_lock", "current.phase_lock"),
    "updated": ("updated", "updated_at", "last_updated"),
}


def parse_yaml_lite(text):
    """평면 + 1단계 중첩 + 블록 스칼라만 읽는다. 키는 'a' 또는 'a.b' 로 담긴다."""
    out = {}
    lines = text.splitlines()
    i = 0
    parent = None
    while i < len(lines):
        raw = lines[i]
        i += 1
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$", raw)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        full = key if indent == 0 else (f"{parent}.{key}" if parent else key)
        if indent == 0:
            parent = key

        if val in ("|", ">", "|-", ">-"):
            # 블록 스칼라 — 첫 비어있지 않은 줄만 쓴다(배너는 한 줄이다)
            block = ""
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= indent:
                    break
                if nxt.strip() and not block:
                    block = nxt.strip()
                i += 1
            out[full] = block
            continue

        val = re.sub(r"\s+#.*$", "", val).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if val:
            out[full] = val
    return out


def pick(data, kind):
    for key in ALIASES[kind]:
        val = data.get(key)
        if val and not val.startswith("#") and val not in ("-", "none", "없음", "[]", "null"):
            return val
    return None


def days_since(value):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", value or "")
    if not m:
        return None
    try:
        then = date(*(int(g) for g in m.groups()))
    except ValueError:
        return None
    return (date.today() - then).days


def clip(text, kind):
    text = " ".join(str(text).split())
    cap = CAP.get(kind, 60)
    return text if len(text) <= cap else text[: cap - 1] + "…"


def main():
    root = os.environ.get("CLAUDE_PROJECT_DIR") or (sys.argv[1] if len(sys.argv) > 1 else ".")
    state_path = os.path.join(root, "docs", "pjt-start", "STATE.yaml")

    if not os.path.isfile(state_path):
        # pjt-start 프로젝트일 때만 결손을 알린다 — 아닌 곳에서 매 세션 잡음을 내지 않는다.
        if os.path.isdir(os.path.join(root, "docs", "pjt-start")):
            print("[STATE] ⚠ docs/pjt-start/STATE.yaml 없음 — 재개 포인터가 비어 있다(필수 산출물).")
        return 0

    try:
        with open(state_path, encoding="utf-8") as fh:
            data = parse_yaml_lite(fh.read())
    except OSError as exc:
        print(f"[STATE] ⚠ STATE.yaml 을 읽지 못했다: {exc}")
        return 0

    stage, nxt = pick(data, "stage"), pick(data, "next")
    waiting, lock, updated = pick(data, "waiting"), pick(data, "lock"), pick(data, "updated")

    if not any((stage, nxt, waiting, lock)):
        print("[STATE] ⚠ STATE.yaml 에서 단계·다음 행동을 찾지 못했다 — 키 이름을 확인할 것"
              " (stage / next_action / phase_lock).")
        return 0

    parts = [clip(stage, "stage") if stage else "단계 미기재"]
    if nxt:
        parts.append("다음: " + clip(nxt, "next"))
    if waiting:
        parts.append("⏳대기: " + clip(waiting, "waiting"))
    if lock:
        parts.append("Phase잠금: " + clip(lock, "lock"))
    if updated:
        age = days_since(updated)
        if age is not None and age >= STALE_DAYS:
            parts.append(f"갱신 {updated} (⚠ {age}일째 그대로 — 실제와 어긋났을 수 있다)")
        else:
            parts.append(f"갱신 {updated}")

    print("[STATE] " + " · ".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
