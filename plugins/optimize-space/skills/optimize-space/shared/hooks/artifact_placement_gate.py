#!/usr/bin/env python3
"""산출물 자리 게이트 — 코드가 아닌 문서·미디어를 「자리 없는 곳」에 새로 만드는 것을 막는다.

강제하는 규칙: **R_Project_Structure H1.6.12**(자리가 없는 산출물은 만들기 전에 묻는다 · MUST).
  판정 방법 = 아래 「무엇을 막나」의 ①~⑥ 면제에 걸리지 않는 신규 문서·미디어 생성.
  위반 시 조치 = PreToolUse 에서 **차단**하고 자리·파일명을 제안해 확인받게 한다.
  ⚠️ 이 줄이 규칙 ID 를 인용하는 자리다 — `governance_scan` 의 ⑧규칙 ID 대조가 여기를 읽어
     「정본이 지목한 검사 주체가 실제로 그 규칙을 아는가」를 본다. 지우면 규칙이 미검사로 잡힌다.

왜 필요한가 (R_Project_Structure §1.6):
  `docs/` 에 내부 구획이 없으면 프로젝트마다 다른 이름이 자란다 — 2026-08-19 실측에서
  14개 프로젝트의 보고서 폴더가 6가지 이름으로 갈라졌다. 표준은 자리를 고정했지만
  **규칙만으로는 지켜지지 않는다**(글로벌 CLAUDE.md: 「괄호가 빈 규칙은 장식이다」).

무엇을 막나:
  문서·미디어 확장자 파일을 **새로** 만들려는 시도 중, 아래 어디에도 해당하지 않는 것.
  해당하면 그냥 통과한다 — 표준이 이미 자리를 정한 것은 묻지 않는다(R_User_Question ⑥).
    ① 이미 있는 파일(수정은 대상이 아니다)      ② 임시 자리(스크래치패드·temporary/)
    ③ §1.6 고정 폴더(docs/reports 등)·정본 파일명  ④ 거버넌스·설정 폴더
    ⑤ 같은 확장자 형제가 이미 2개 이상인 폴더(자리가 이미 선 곳 — 네이밍 표준 4)
    ⑥ 사전 승인된 경로(`--allow <경로>` 로 1회 등록)

「모름」 자리: 판정할 수 없으면 **차단 쪽**에 둔다. 통과 쪽에 두면 검사 못 한 것이
  전부 통과로 섞여 게이트가 조용히 비게 된다.

부분 강제 〔⚠️〕: 모델이 사용자에게 묻지 않고 `--allow` 를 부를 수는 있다. 이 훅이 막는 것은
  「깜빡 잊고 아무 데나 만드는 일」이고, 「물어야 한다」는 규율 자체는 CLAUDE.md 가 지킨다.
"""
from __future__ import annotations

import json
import os
import unicodedata
import re
import shlex
import sys
import time
from pathlib import Path

STATE = Path.home() / '.claude' / 'hooks' / 'state' / 'artifact_allow.json'
ALLOW_TTL_SEC = 2 * 60 * 60

# 대상 확장자 — 「코드와 직접 상관 없는 문서·미디어」. 코드·설정·데이터는 넣지 않는다.
DOC_EXT = {
    '.md', '.txt', '.rtf', '.pdf', '.doc', '.docx', '.ppt', '.pptx',
    '.xls', '.xlsx', '.odt', '.odp', '.ods', '.hwp', '.hwpx', '.epub',
}
MEDIA_EXT = {
    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.heic', '.bmp', '.tiff', '.svg',
    '.mp4', '.mov', '.webm', '.avi', '.mkv', '.mp3', '.wav', '.m4a', '.aac', '.flac',
}
TARGET_EXT = DOC_EXT | MEDIA_EXT

# §1.6 이 자리를 고정한 폴더 — 여기 넣는 것은 묻지 않는다.
FIXED_DIRS = (
    'docs/manual', 'docs/reports', 'docs/reference', 'docs/app-clone',
    'assets', 'dist', 'device', 'config',
)

# 임시 자리 — 수명이 짧아 자리를 협의할 대상이 아니다.
TEMP_MARKERS = ('/scratchpad/', '/temporary/', '/node_modules/', '/.git/', '/tmp/', '/.venv/')

# H1.5 표준 산출물 정본 사전 — 이름이 곧 자리다.
CANON_NAMES = {
    'readme.md', 'changelog.md', 'license.md', 'license', 'claude.md',
    'agents.md', 'contributing.md', 'backlog.md', 'todo.md', 'notice.md',
}

# 거버넌스·설정 폴더 — 규칙 문서 자체는 이 게이트의 대상이 아니다.
GOVERNANCE_MARKERS = ('/.claude/', '/.agents/', '/.github/', '/.husky/', '/.cursor/', '/.vscode/')

RE_REDIRECT = re.compile(r'>>?\s*([^\s;&|<>()]+)')
RE_TEE = re.compile(r'\btee\s+(?:-a\s+)?([^\s;&|<>()]+)')


def _load_allow() -> dict:
    try:
        data = json.loads(STATE.read_text(encoding='utf-8'))
    except Exception:
        return {}
    now = time.time()
    return {k: v for k, v in data.items() if isinstance(v, (int, float)) and now - v < ALLOW_TTL_SEC}


def _save_allow(data: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')


def register_allow(paths: list[str]) -> None:
    data = _load_allow()
    for p in paths:
        data[unicodedata.normalize('NFC', str(Path(p).expanduser().resolve()))] = time.time()   # 2026-12-02: 구글 드라이브는 한글 경로를 NFD 로 돌려줌 — 저장·비교 모두 NFC
    _save_allow(data)


def _candidate_paths(tool: str, tool_input: dict) -> list[str]:
    """도구 호출에서 「새로 만들려는 파일 경로」를 뽑는다. 확실한 형태만 본다."""
    if tool in ('Write', 'NotebookEdit'):
        p = tool_input.get('file_path') or tool_input.get('notebook_path')
        return [p] if p else []
    if tool != 'Bash':
        return []

    cmd = tool_input.get('command') or ''
    found = [m.group(1) for m in RE_REDIRECT.finditer(cmd)]
    found += [m.group(1) for m in RE_TEE.finditer(cmd)]

    # cp·mv 의 마지막 인자. 셸 문법이 복잡하면 파싱을 포기한다(여기서의 「모름」은
    # 차단이 아니라 포기다 — 명령 전체를 못 읽은 채 막으면 오탐만 쌓인다).
    for seg in re.split(r'&&|\|\||;', cmd):
        try:
            parts = shlex.split(seg)
        except ValueError:
            continue
        if parts and parts[0] in ('cp', 'mv') and len(parts) >= 3:
            found.append(parts[-1])
    return [f.strip('\'"') for f in found if f.strip('\'"')]


def verdict(raw: str, cwd: str, allow: dict) -> tuple[bool, str]:
    """(통과여부, 사유). 사유는 차단 메시지·역검증에 쓴다."""
    if raw.startswith('/dev/') or raw in ('-', ''):
        return True, 'not-a-file'

    ext = os.path.splitext(raw)[1].lower()
    if ext not in TARGET_EXT:
        return True, 'ext-not-target'

    path = Path(os.path.expanduser(raw))
    if not path.is_absolute():
        path = Path(cwd) / path
    path = Path(os.path.normpath(str(path)))
    posix = path.as_posix()

    if path.exists():
        return True, 'already-exists'
    if unicodedata.normalize('NFC', str(path.resolve())) in {unicodedata.normalize('NFC', k) for k in allow}:
        return True, 'pre-approved'
    if any(m in posix + '/' for m in TEMP_MARKERS):
        return True, 'temp-area'
    if any(m in posix for m in GOVERNANCE_MARKERS):
        return True, 'governance-area'
    if posix.startswith(str(Path.home() / '.claude')) or posix.startswith(str(Path.home() / '.agents')):
        return True, 'governance-area'
    if path.name.lower() in CANON_NAMES:
        return True, 'canonical-name'
    if any(f'/{d}/' in posix + '/' for d in FIXED_DIRS):
        return True, 'fixed-dir'

    # 같은 확장자 형제가 이미 여럿이면 그 폴더는 자리가 선 곳이다.
    #   ⚠️ 두 가지를 빼지 않으면 이 규칙이 게이트를 통째로 비운다(2026-09-19 역검증에서 걸렸다).
    #     ① **저장소 루트는 자리가 아니다.** 루트에는 CLAUDE.md·README.md 가 늘 있어서
    #        「형제 2개」가 항상 성립하고, 그 결과 루트가 아무 문서나 받는 곳이 됐다.
    #     ② 정본 파일명(README 등)은 「그 폴더가 문서를 담는 곳」이라는 증거가 아니다.
    parent = path.parent
    if parent.is_dir() and not (parent / '.git').exists():
        try:
            siblings = sum(
                1 for f in parent.iterdir()
                if f.is_file() and f.suffix.lower() == ext and f.name.lower() not in CANON_NAMES
            )
        except OSError:
            siblings = 0
        if siblings >= 2:
            return True, 'established-dir'

    return False, 'no-home'


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0  # 입력을 못 읽으면 통과 — 게이트가 세션을 죽이지 않는다.

    tool = payload.get('tool_name', '')
    tool_input = payload.get('tool_input') or {}
    cwd = payload.get('cwd') or os.getcwd()

    allow = _load_allow()
    blocked: list[str] = []
    consumed: list[str] = []

    for raw in _candidate_paths(tool, tool_input):
        ok, why = verdict(raw, cwd, allow)
        if ok:
            if why == 'pre-approved':
                q = Path(os.path.expanduser(raw)); q = q if q.is_absolute() else Path(cwd) / q
                consumed.append(unicodedata.normalize('NFC', str(Path(os.path.normpath(str(q))).resolve())))
            continue
        blocked.append(raw)

    if consumed:  # 승인은 1회용 — 남겨 두면 그 자리가 영구 허용이 된다.
        for c in consumed:
            for k in [k for k in allow if unicodedata.normalize('NFC', k) == c]: allow.pop(k, None)
        _save_allow(allow)

    if not blocked:
        return 0

    lines = '\n'.join(f'  - {b}' for b in blocked)
    print(
        'BLOCK: 자리가 정해지지 않은 문서·미디어를 새로 만들려 합니다 '
        '(R_Project_Structure §1.6 · 자율 진행 기준 6번째 정지 사유)\n'
        f'{lines}\n\n'
        '먼저 AskUserQuestion 으로 **저장 위치와 파일 이름을 제안하고 확인**받으세요.\n'
        '  · 표준 자리: docs/manual · docs/reports · docs/reference · assets/ · dist/\n'
        '  · 파일명: YYMMDD-<자료명>[_v<판>]_<언어>.<확장자> (H1.6.5 v3.10 · 언어 Kor/Chn/Jpn/Eng · 공백·대괄호 금지 · 한글 허용)\n'
        '확인받은 뒤 다음을 실행하면 그 경로 1회가 열립니다:\n'
        '  python3 ~/.claude/hooks/artifact_placement_gate.py --allow <확정경로>\n'
        '임시 파일이면 스크래치패드나 temporary/ 에 만드세요(묻지 않아도 됩니다).',
        file=sys.stderr,
    )
    return 2


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--allow':
        register_allow(sys.argv[2:])
        print(f'승인 등록 {len(sys.argv) - 2}건 (2시간 · 1회용)')
        sys.exit(0)
    sys.exit(main())
