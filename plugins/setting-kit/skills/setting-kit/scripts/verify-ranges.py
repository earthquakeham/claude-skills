#!/usr/bin/env python3
"""setting-kit 문서의 범위 숫자(G1~G8 · R1~R21 · P1~P15 · F1~F19)가 실제 목록의 끝 번호와 같은가.

2026-11-19 실측: 하한선이 F19 까지 늘었는데 본문은 «F1~F13» 이라 비교 모드가 F14~F19 를 통째로 안 봤다.
종료코드 — 0 맞음 · 1 어긋남 · 3 검사 못 함(목록 파일·번호를 못 찾음).
"""
import re
import sys
from pathlib import Path

K = Path(__file__).resolve().parent.parent
try:
    menu = (K / 'reference/menu.md').read_text(encoding='utf-8')
    floor = (K / 'reference/floor.md').read_text(encoding='utf-8')
except OSError as e:
    print(f'모름: {e}')
    sys.exit(3)

top = {
    'G': max(map(int, re.findall(r'^\| G(\d+) ', menu, re.M)), default=0),
    'R': max(map(int, re.findall(r'\bR(\d+) ', menu)), default=0),
    'P': max(map(int, re.findall(r'\*\*P(\d+) ', menu)), default=0),
    'F': max(map(int, re.findall(r'^\| F(\d+) ', floor, re.M)), default=0),
}
if 0 in top.values():
    print(f'모름: 끝 번호를 못 찾음 {top}')
    sys.exit(3)

bad = []
for f in ['SKILL.md', 'README.md', 'reference/menu.md', 'reference/floor.md']:
    p = K / f
    if not p.exists():
        continue
    for n, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
        for x, hi in re.findall(r'\b([GRPF])1~\1(\d+)', line):
            if int(hi) != top[x]:
                bad.append(f'{f}:{n} {x}1~{x}{hi} — 실제 끝은 {x}{top[x]}')
if bad:
    print('범위 숫자 어긋남:\n  ' + '\n  '.join(bad))
    sys.exit(1)
print(f'범위 숫자 맞음 {top}')
