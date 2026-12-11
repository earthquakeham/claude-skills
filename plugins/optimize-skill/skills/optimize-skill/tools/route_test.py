#!/usr/bin/env python3
"""(portable: guarded — Claude Code 전용 시험이다. claude 명령이 없으면 «모름»으로 알리고 멈춘다) 자동 호출 시험 — 이름을 말하지 않은 문장에 맞는 스킬이 불리는가.

사용
  python3 route_test.py <시험.json>     # [{"say": "문장", "want": "스킬" 또는 ["둘 중 하나", …] 또는 null(아무것도 안 불려야 함)}]
  python3 route_test.py --selftest
문장마다 빈 폴더에서 새 대화를 열어 첫 응답만 본다. 스킬 고르기 말고는 아무 도구도 주지 않고(파일·명령·외부 연결 없음) 대화 기록도 남기지 않는다.
종료코드: 0 모두 맞음 · 1 다른 스킬이 불림 · 3 모름(실행하지 못한 문장이 있음)
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor


def called(stream: str) -> list[str] | None:
    """첫 응답이 부른 스킬 이름. 응답을 못 읽었으면 None."""
    names, answered = [], False
    for line in stream.splitlines():
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if j.get("type") == "assistant" and not j.get("error"):
            for c in j["message"]["content"]:
                answered = True
                if c.get("type") == "tool_use" and c.get("name") == "Skill":
                    names.append(c["input"].get("skill", ""))
    return names if answered else None


def verdict(want, got: list[str] | None) -> str:
    if got is None:
        return "모름"
    ok = not got if want is None else bool(set([want] if isinstance(want, str) else want) & set(got))
    return "맞음" if ok else "다름"


def sweep(d: str) -> None:
    """Claude Code 가 시험 폴더 몫으로 만든 빈 기록 폴더를 치운다. 빈 폴더만 지워진다(rmdir)."""
    tail = re.sub(r"[^A-Za-z0-9]", "-", os.path.basename(d))
    for p in glob.glob(os.path.expanduser(f"~/.claude/projects/*{tail}")):
        for q in (os.path.join(p, "memory"), p):
            try:
                os.rmdir(q)
            except OSError:
                pass


def ask(say: str) -> list[str] | None:
    with tempfile.TemporaryDirectory(prefix="route-test-") as d:
        try:
            p = subprocess.run([shutil.which("claude"), "-p", say, "--tools", "Skill", "--strict-mcp-config", "--max-turns", "1",
                                "--no-session-persistence", "--output-format", "stream-json", "--verbose"],
                               cwd=d, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf8", timeout=180)
        except subprocess.TimeoutExpired:
            return None
        finally:
            sweep(d)
    return called(p.stdout)


def selftest() -> int:
    say = lambda *c, **k: json.dumps({"type": "assistant", "message": {"content": list(c)}, **k})
    use = {"type": "tool_use", "name": "Skill", "input": {"skill": "a"}}
    assert called(say({"type": "text", "text": "."}) + "\n" + say(use)) == ["a"]
    assert called(say({"type": "text", "text": "."})) == []
    assert called("깨진 줄") is None and called(say({"type": "text", "text": "로그인 필요"}, error="auth")) is None
    assert [verdict("a", ["a"]), verdict(["b", "a"], ["a"]), verdict(None, []), verdict("a", []), verdict(None, ["a"]), verdict("a", None)] \
        == ["맞음", "맞음", "맞음", "다름", "다름", "모름"]
    print("selftest 통과")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    if len(sys.argv) != 2:
        print(__doc__)
        return 3
    if not shutil.which("claude"):
        print("모름 — claude 명령이 없다(Claude Code 에서만 잴 수 있다)")
        return 3
    cases = json.load(open(sys.argv[1], encoding="utf8"))
    with ThreadPoolExecutor(4) as ex:
        gots = list(ex.map(lambda c: ask(c["say"]), cases))
    vs = [verdict(c["want"], g) for c, g in zip(cases, gots)]
    for c, g, v in zip(cases, gots, vs):
        print(f"[{v}] {c['say']} · 기대 {c['want'] or '없음'} · 불림 {', '.join(g or []) or '없음'}")
    print(f"맞음 {vs.count('맞음')} · 다름 {vs.count('다름')} · 모름 {vs.count('모름')}")
    return 1 if "다름" in vs else 3 if "모름" in vs or not vs else 0


if __name__ == "__main__":
    sys.exit(main())
