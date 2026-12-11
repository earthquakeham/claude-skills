#!/usr/bin/env python3
"""legal-kit 자체 검사 — 혼자 돌려도 되고, 설정 저장소 도구(dot.py check)가 있으면 그것도 인자 없이 부른다.

① 카탈로그 Q·L 번호가 1부터 빈틈없고, 항목마다 근거·종류가 있다
② 본문의 범위 숫자(Q1~Q13 · L1~L34 · K1~K8)가 실제 끝 번호와 같다
③ check-ledger.py 가 견본 셋을 바르게 가른다 — 빈 틀 3(모름) · 좋은 장부 0 · 깨진 장부 1
종료코드 — 0 맞음 · 1 어긋남 · 3 검사 못 함.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

K = Path(__file__).resolve().parent.parent
try:
    cat = (K / 'reference/catalog.md').read_text(encoding='utf-8')
    floor = (K / 'reference/floor.md').read_text(encoding='utf-8')
except OSError as e:
    print(f'모름: {e}')
    sys.exit(3)

bad = []
qs = [int(x) for x in re.findall(r'^\| Q(\d+) \|', cat, re.M)]
rows = re.findall(r'^\| L(\d+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|', cat, re.M)
ls = [int(r[0]) for r in rows]
ks = [int(x) for x in re.findall(r'^\| K(\d+) \|', floor.split('## 보고')[0], re.M)]
for name, got in (('Q', qs), ('L', ls), ('K', ks)):
    if not got or got != list(range(1, len(got) + 1)):
        bad.append(f'① {name} 번호가 1부터 빈틈없지 않다: {got[:5]}…')
for n, q, todo, law, kind in rows:
    if not law.strip() or not todo.strip():
        bad.append(f'① L{n}: 할 일·근거가 비었다')
    if not set(re.split(r'[·\s]+', kind.strip())) <= {'절차', '코드', '문서'}:
        bad.append(f'① L{n}: 종류가 틀렸다({kind.strip()})')
    for qq in q.strip().split('·'):
        if not re.fullmatch(r'Q\d+', qq) or int(qq[1:]) not in qs:
            bad.append(f'① L{n}: 없는 특징 {qq}')

top = {'Q': max(qs, default=0), 'L': max(ls, default=0), 'K': max(ks, default=0)}
for f in ['SKILL.md', 'README.md', 'reference/catalog.md', 'reference/floor.md', 'reference/exampleb.md']:
    p = K / f
    if not p.exists():
        continue
    for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
        for x, hi in re.findall(r'\b([QLK])1~\1(\d+)', line):
            if int(hi) != top[x]:
                bad.append(f'② {f}:{i} {x}1~{x}{hi} — 실제 끝은 {x}{top[x]}')

check = K / 'scripts/check-ledger.py'


def run(ledger_text, root):
    led = Path(root) / 'LEGAL.yaml'
    led.write_text(ledger_text, encoding='utf-8')
    return subprocess.run([sys.executable, str(check), str(root), str(led)], capture_output=True, text=True).returncode


feats_none = '\n'.join(f'  Q{i}: {{ state: 없음, evidence: "grep 0건" }}' for i in range(2, 14))
good = f"""features:
  Q1: {{ state: 있음, evidence: "app.json" }}
{feats_none}
items:
""" + ''.join(
    f"""  - {{ id: L{n}, law: "법", source: "https://www.law.go.kr", kind: [문서], status: 예정, verified: 2026-11-30 }}
""" for n in [r[0] for r in rows if 'Q1' in r[1].split('·')]
)
with tempfile.TemporaryDirectory() as d:
    r_tpl = run((K / 'templates/LEGAL.yaml').read_text(encoding='utf-8'), d)
    r_good = run(good, d)
    r_bad = run(good.replace('id: L1,', 'id: L99,', 1), d)  # Q1 있음인데 L1 이 빠짐
if (r_tpl, r_good, r_bad) != (3, 0, 1):
    bad.append(f'③ check-ledger 판정이 틀렸다 — 빈 틀 {r_tpl}(3) · 좋은 장부 {r_good}(0) · 깨진 장부 {r_bad}(1)')

if bad:
    print('어긋남:\n  ' + '\n  '.join(bad))
    sys.exit(1)
print(f'맞음 {top} · 견본 판정 3·0·1')
