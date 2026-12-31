#!/usr/bin/env python3
"""아바타 생성 관문(PreToolUse · make-video-avatar 스킬 머리말 훅) — 금액 승인 없이 ElevenLabs 영상 생성이 나가지 않게 한다.

make-video-2d 엔진 `ai.mjs run <승인 코드>` 가 승인된 작업을 지시서(~/.cache/make-video-2d/mcp-pending.json)에 적는다.
영상 생성·흐름 실행은 24시간 안의 아바타 지시서가 있어야 통과한다. 지시서를 못 읽으면 모름 → 막는다(과금이라 통과 쪽에 두지 않는다).
견적만 받는 호출(estimate_only)은 0원이라 통과한다.
종료코드: 0 통과 · 2 막음
"""
import json, os, sys
from datetime import datetime, timedelta, timezone

PEND = os.environ.get("MV_MCP_PENDING") or os.path.expanduser("~/.cache/make-video-2d/mcp-pending.json")
PAID = ("creative_generate_video", "creative_run_flow_nodes", "creative_generate_in_flow")


def judge(tool, ti, pend):
    """(막음?, 이유)"""
    if tool.rsplit("__", 1)[-1] not in PAID or ti.get("estimate_only") is True: return False, ""
    if pend is None: return True, "승인 지시서를 읽지 못함 — ai.mjs plan → 금액 확인 → ai.mjs run 으로 지시서를 만든 뒤에만 생성한다"
    # 아바타 지시서이고 24시간 안의 것만 승인으로 친다 — 다른 작업의 남은 지시서가 통과시켜 주던 구멍(2026-12-31 실측: 12-15 의 영상 지시서)
    if not any(fresh(j) for j in pend if isinstance(j, dict) and j.get("kind") == "avatar"):
        return True, "승인된 아바타 지시서(24시간 이내)가 없다 — ai.mjs plan 으로 금액을 보이고 사용자 승인을 받은 뒤 ai.mjs run <승인 코드> 를 먼저 돌린다"
    return False, ""


def fresh(j, now=None):
    try: at = datetime.fromisoformat(j["at"].replace("Z", "+00:00"))
    except Exception: return False
    return timedelta(0) <= (now or datetime.now(timezone.utc)) - at < timedelta(hours=24)


def main():
    try: ev = json.load(sys.stdin)
    except Exception: return 0
    try: pend = json.load(open(PEND, encoding="utf-8")) if os.path.exists(PEND) else []
    except Exception: pend = None
    block, why = judge(ev.get("tool_name", ""), ev.get("tool_input") or {}, pend)
    if block: print("[아바타 생성 관문] " + why, file=sys.stderr)
    return 2 if block else 0


def selftest():
    T = "mcp__claude_ai_ElevenLabs__"
    assert judge(T + "creative_generate_video", {}, [])[0]                          # 지시서 없음 → 막음
    assert judge(T + "creative_run_flow_nodes", {}, None)[0]                        # 못 읽음 → 막음
    assert not judge(T + "creative_generate_video", {"estimate_only": True}, [])[0]  # 견적만 → 통과
    now = datetime.now(timezone.utc).isoformat()
    assert not judge(T + "creative_run_flow_nodes", {}, [{"kind": "avatar", "at": now}])[0]  # 승인됨 → 통과
    assert judge(T + "creative_run_flow_nodes", {}, [{"kind": "video", "at": now}])[0]       # 다른 작업의 지시서 → 막음
    assert judge(T + "creative_run_flow_nodes", {}, [{"kind": "avatar", "at": "2026-12-15T05:50:00.000Z"}])[0]  # 묵은 지시서 → 막음
    assert judge(T + "creative_run_flow_nodes", {}, [{"kind": "avatar"}])[0]                 # 시각 없음 → 막음
    assert not judge(T + "creative_generate_speech", {}, [])[0]                      # 목소리는 대상 아님
    assert not judge("Bash", {}, [])[0]
    print("gate 자체 시험 통과(9)")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit(0)
    sys.exit(main())
