#!/usr/bin/env python3
"""세션이 끝날 때 프로젝트 `temporary/` 안의 오래된 파일을 지운다 (SessionEnd 훅 · 2026-11-02 사용자 지시).

★ 규칙 — 전역 CLAUDE.md 「작업 원칙」의 임시 파일 조항. 이 훅이 그 규칙의 감시자다.
★ 통째로 비우지 않고 **7일 넘은 것만** 지운다. 도구가 쓰는 파일(예: e2e 전수 도장)과
  다른 세션이 쓰는 중인 파일은 최근에 고쳐져 있으므로 남는다.
★★ 판정 단위는 **temporary/ 바로 아래 항목**이다 — 폴더면 그 안의 «가장 최근 파일»이 7일 넘었을 때만 폴더째 지운다.
  ⚠️ 파일 하나씩 보면 오늘 만든 빌드 폴더도 반쪽이 된다 — 복사된 파일은 원래 날짜를 지니기 때문이다
     (2026-11-02 첫 시험에서 오늘 굽은 iOS 아카이브의 프레임워크 파일이 지워졌다).
★ git 이 추적하는 파일은 건드리지 않는다 — temporary/ 는 gitignore 가 전제라, 추적되는 것은 실수로 들어온 것이다.
★ 지운 것은 ~/.claude/hooks/state/temp_cleanup.log 에 남긴다(무엇이 사라졌는지 나중에 볼 수 있게).
⚠️ 실패해도 세션 종료를 막지 않는다 — 언제나 종료코드 0.
"""
import json, os, shutil, subprocess, sys, time

DAYS = 7
LOG = os.path.expanduser("~/.claude/hooks/state/temp_cleanup.log")


def git_root(cwd: str) -> str | None:
    try:
        return subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def tracked(root: str) -> set[str]:
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-z", "temporary"],
                             capture_output=True, text=True, timeout=20).stdout
        return {os.path.join(root, p) for p in out.split("\0") if p}
    except Exception:
        return set()


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    root = git_root(data.get("cwd") or os.getcwd())
    if not root:
        return
    tmp = os.path.join(root, "temporary")
    if not os.path.isdir(tmp) or os.path.islink(tmp):
        return
    cutoff = time.time() - DAYS * 86400
    keep = tracked(root)
    gone, size = [], 0
    for name in os.listdir(tmp):
        top = os.path.join(tmp, name)
        files = [top] if not os.path.isdir(top) or os.path.islink(top) else \
            [os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs]
        try:
            stats = {p: os.lstat(p) for p in files}
        except OSError:
            continue
        newest = max((st.st_mtime for st in stats.values()), default=os.lstat(top).st_mtime)
        if newest > cutoff or any(p in keep for p in files):
            continue
        try:
            if top in stats:
                os.remove(top)
            else:
                shutil.rmtree(top)
            gone.append(name + ("/" if top not in stats else "")); size += sum(st.st_size for st in stats.values())
        except OSError:
            pass
    if gone:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as log:
            log.write(f"{time.strftime('%Y-%m-%d %H:%M')} {root} — {len(gone)}개 · {size // 1048576}MB\n")
            for p in gone[:200]:
                log.write(f"  temporary/{p}\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
