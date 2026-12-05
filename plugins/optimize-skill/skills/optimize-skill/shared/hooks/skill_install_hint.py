#!/usr/bin/env python3
"""새 스킬·플러그인 설치 뒤 /optimize-skill 점검을 알린다 (PostToolUse·Bash·비차단).

왜: 스킬은 설치하는 순간부터 설명이 매 세션 실리고, 같은 이름·같은 일을 하는 스킬과 부딪힐 수 있다.
     «설치»는 사용자의 말이 아니라 사건이라 스킬 설명만으로는 자동 실행이 안 된다 — 그래서 훅이다.
무엇: Bash 명령이 `skills add` · `claude plugin install|enable` · `/plugin install` 이고 성공했으면
     Claude 에게 «/optimize-skill 로 inventory 를 돌려 P 항목·등록(external-skills.json)을 확인하라»를 붙인다.
stdin: PostToolUse JSON. stdout: 해당하면 additionalContext JSON, 아니면 없음. 항상 exit 0.
자체 시험: python3 skill_install_hint.py --selftest
"""
import json
import re
import sys

# 명령의 맨 앞(또는 ; && | 뒤)에서만 — 글·heredoc 속 낱말에 걸리지 않게(2026-12-05 실측: 설명서 고치는 명령에 걸림)
INSTALL = re.compile(r"(?:^|[;&|]\s*)(?:npx\s+(?:-y\s+)?)?(?:skills(?:@\S+)?\s+add|claude\s+plugin\s+(?:install|enable))\b", re.M)
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?.*?^\s*\1\s*$", re.S | re.M)
HINT = ("새 스킬·플러그인을 설치했다. /optimize-skill 모드 1로 점검하라 — "
        "`python3 ~/.claude/skills/optimize-skill/tools/inventory.py` 로 같은 이름 이중 켜짐(P2)·등록 어긋남(P5)을 보고, "
        "외부 스킬이면 ~/dotfiles/settings/external-skills.json 등록과 decisions.md 한 줄을 남긴다.")


def hint_for(data: dict) -> str | None:
    if data.get("tool_name") != "Bash":
        return None
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    cmd = HEREDOC.sub("", cmd)  # heredoc 본문은 실행되는 명령이 아니라 글이다
    if not INSTALL.search(cmd):
        return None
    resp = data.get("tool_response") or {}
    if isinstance(resp, dict) and (resp.get("interrupted") or resp.get("exit_code") not in (None, 0)):
        return None  # 실패한 설치는 알릴 것이 없다
    return HINT


def selftest() -> int:
    ok = lambda c: {"tool_name": "Bash", "tool_input": {"command": c}, "tool_response": {"exit_code": 0}}
    assert hint_for(ok("npx -y skills@latest add coreyhaines31/marketingskills --skill aso --global"))
    assert hint_for(ok("claude plugin install foo@bar"))
    assert hint_for(ok("claude plugin enable document-skills@anthropic-agent-skills"))
    assert not hint_for(ok("claude plugin disable foo@bar"))
    assert not hint_for(ok("git add skills/meta"))
    assert not hint_for(ok("python3 - <<'X'\nL.insert(1, '`claude plugin install|enable` 이 성공하면')\nX"))
    assert not hint_for(ok("grep -n 'skills add' README.md"))
    assert hint_for(ok("cd ~/x && npx skills add a/b --yes"))
    assert not hint_for(ok("python3 - <<'EOF'\nx('cd a && npx skills add b')\nEOF\necho ok"))
    assert hint_for(ok("cat <<EOF > f\nhi\nEOF\nclaude plugin install z@y"))
    assert not hint_for({"tool_name": "Bash", "tool_input": {"command": "claude plugin install x"}, "tool_response": {"exit_code": 1}})
    assert not hint_for({"tool_name": "Edit", "tool_input": {"command": "skills add x"}})
    print("selftest 통과")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    h = hint_for(data)
    if h:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": h}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
