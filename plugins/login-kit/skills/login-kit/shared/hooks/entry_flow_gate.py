#!/usr/bin/env python3
"""입구(랜딩·로그인 전 소개·로그인)·온보딩 변경 → login-kit 스킬과 대조 (PostToolUse 적기 + Stop 1회 차단).

2026-11-15 확장(App_Example 사용자 승인): 온보딩 파일(가입 마무리·시작 로고·권한 설명·약관 동의·이 폰 준비)도
적고, 그 묶음은 login-kit reference/onboarding.md 의 하한선 16줄과 대조하게 한다.

왜 만들었나 (2026-11-14 · App_Example 사용자 지시)
  랜딩·소개·로그인 카드를 한 프로젝트에서 다듬어 얻은 교훈이 그 프로젝트에만 남고, 다른 프로젝트는
  같은 데서 다시 막혔다. 반대로 스킬에 적힌 기본(가입이 기본 칸 · 로그인은 계정을 안 만듦 …)을
  모르고 고치기도 했다. 그래서 «고쳤으면 스킬과 한 번 대조한다»를 기계가 요구한다.

무엇을 하나
  · `record` (PostToolUse · Edit|Write|MultiEdit): 고친 파일 경로가 입구 쪽이면 세션별 대기 목록에 적는다.
  · `gate` (Stop): 대기 목록이 있으면 **한 번** 되돌려 대조를 요구하고, 목록을 «소비됨»으로 옮긴다.
    그 뒤 또 고치면 새 묶음으로 다시 한 번 — 묶음마다 한 번이다.

무엇을 하지 않나
  · `stop_hook_active` 면 통과 — 두 번째 정지는 반드시 통과한다.
  · 스킬·훅 자신(`~/.claude/`), 시험 파일, 빌드 산출물은 적지 않는다(대조가 대조를 부르지 않게).
  · 판단은 하지 않는다 — 적용할지·스킬을 고칠지는 모델이 가르고 사용자가 정한다.
  · 예외는 조용히 통과(fail-open). 단 입력을 못 읽은 것은 `state/entry_flow_unknown.log` 에 남긴다(「모름」 자리).

stdin: 훅 JSON. argv[1]: record | gate. 항상 exit 0.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(HOOK_DIR, "state")
SKILL = "~/.claude/skills/login-kit"

UI_EXT = (".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte", ".astro", ".html", ".css", ".scss")
SKIP_PARTS = ("node_modules", ".next", "dist", "build", "Pods", ".expo", "__tests__", "tests", "e2e")
# 낱말 경계로만 잡는다 — 「designing」 속 sign-in, 「oauth」 속 auth 를 잡지 않게.
TOKEN = re.compile(
    r"(^|[-_.()])(landing|intro|login|log-in|signin|sign-in|sign_in|signup|sign-up|sign_up|auth|social-button)($|[-_.()])"
)


# 온보딩 쪽 — 입구 낱말이 없을 때만 본다(AuthScreen 은 입구로 남는다).
ONBOARD_TOKEN = re.compile(
    r"(^|[-_.()])(onboarding|splash|boot-splash|permission|permission-primer|primer|consent|device-prep)($|[-_.()])"
)


def _sid(data) -> str:
    safe = "".join(c for c in str((data or {}).get("session_id") or "") if c.isalnum() or c in "-_")
    return safe or "global"


def _unknown(note: str) -> None:
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(os.path.join(STATE_DIR, "entry_flow_unknown.log"), "a", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), note))
    except Exception:
        pass


def is_entry_file(fp: str) -> bool:
    return kind_of(fp) == "entry"


def is_onboarding_file(fp: str) -> bool:
    return kind_of(fp) == "onboarding"


def kind_of(fp: str):
    """'entry' | 'onboarding' | None"""
    if not fp or not fp.endswith(UI_EXT):
        return None
    home_claude = os.path.join(os.path.expanduser("~"), ".claude") + os.sep
    if os.path.abspath(fp).startswith(home_claude):
        return None
    base = os.path.basename(fp)
    if ".test." in base or ".spec." in base:
        return None
    parts = fp.split(os.sep)
    if any(p in SKIP_PARTS for p in parts):
        return None
    segs = []
    for seg in parts[-4:]:  # 프로젝트 이름 같은 먼 조상은 보지 않는다
        seg = re.sub(r"\.[a-z]+$", "", seg)
        segs.append(re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", seg).lower())  # AuthScreen → auth-screen
    # 파일 이름 자체가 먼저다 — auth/ 폴더 안의 onboarding-wizard 는 온보딩이다(T 2026-11-15 실측).
    if ONBOARD_TOKEN.search(segs[-1]) and not TOKEN.search(segs[-1]):
        return "onboarding"
    if any(TOKEN.search(x) for x in segs):
        return "entry"
    if any(ONBOARD_TOKEN.search(x) for x in segs):
        return "onboarding"
    return None


def record(data) -> None:
    fp = ((data or {}).get("tool_input") or {}).get("file_path") or ""
    kind = kind_of(fp)
    if not kind:
        return
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, "entry_flow_%s.jsonl" % _sid(data)), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"file": fp, "kind": kind, "cwd": data.get("cwd", "")}, ensure_ascii=False) + "\n")


def gate(data) -> None:
    if data.get("stop_hook_active"):
        return
    path = os.path.join(STATE_DIR, "entry_flow_%s.jsonl" % _sid(data))
    if not os.path.exists(path):
        return
    files: list[str] = []
    kinds: set[str] = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except Exception:
                continue
            f = row.get("file", "")
            kinds.add(row.get("kind") or "entry")  # 옛 줄(kind 없음)은 입구
            if f and f not in files:
                files.append(f)
    # 소비 — 같은 묶음으로 두 번 막지 않는다(지우지 않고 옮겨 흔적을 남긴다).
    os.replace(path, path.replace(".jsonl", ".done-%d.jsonl" % int(time.time())))
    if not files:
        return
    shown = ", ".join(os.path.basename(f) for f in files[:6]) + (" 외 %d" % (len(files) - 6) if len(files) > 6 else "")
    parts = []
    if "entry" in kinds:
        parts.append("입구는 %s/reference/entry-flow.md 끝 절 「스킬과 대조할 때」대로(entry-flow·features·methods) · 로그인 카드를 고쳤으면 login.md §4 하한선도" % SKILL)
    if "onboarding" in kinds:
        parts.append(
            "온보딩은 %s/reference/onboarding.md §4 하한선 16줄(통과/실패/모름 · 웹·앱 칸)과 §6 함정에 대어" % SKILL
        )
    reason = (
        "[입구·온보딩 대조] 이번에 고친 파일(%s). 끝내기 전에 %s 고친 내용을 스킬과 나란히 놓고, 다른 점마다 "
        "ⓐ 프로젝트에 적용 ⓑ 스킬 보완(~/.claude 수정 — 승인) ⓒ 그 제품만의 사정 으로 갈라 짧게 보고하라. "
        "정할 것이 있으면 AskUserQuestion 한 번으로 묻는다. 차이가 없으면 「대조함 · 차이 없음」 한 줄이면 된다."
        % (shown, " · ".join(parts))
    )
    json.dump({"decision": "block", "reason": reason}, sys.stdout, ensure_ascii=False)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        data = json.load(sys.stdin)
    except Exception:
        _unknown("%s: stdin 을 읽지 못함" % mode)
        return
    try:
        if mode == "record":
            record(data)
        elif mode == "gate":
            gate(data)
        else:
            _unknown("알 수 없는 모드: %r" % mode)
    except Exception as e:  # fail-open
        _unknown("%s: %r" % (mode, e))


if __name__ == "__main__":
    main()
