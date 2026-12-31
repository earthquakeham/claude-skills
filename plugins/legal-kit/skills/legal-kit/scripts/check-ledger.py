#!/usr/bin/env python3
"""legal-kit 장부 검사 — python3 check-ledger.py <프로젝트 루트> [장부 경로]

완료 기준(floor.md) 중 기계가 볼 수 있는 K1·K2·K3·K4·K5·K7 을 본다.
종료코드 — 0 맞음 · 1 어긋남 · 3 모름(장부가 없다 · 판정 못 한 특징 · 미강제 코드 항목).
"""
import datetime as dt
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # 그냥 죽으면 종료코드 1(어긋남)로 읽힌다
    print(f'모름: 이 파이썬에 PyYAML 이 없다 — {sys.executable} -m pip install pyyaml')
    sys.exit(3)

KIT = Path(__file__).resolve().parent.parent
STATES = {'있음', '없음', '모름'}
STATUS = {'완료', '진행', '예정', '해당없음', '범위밖'}
KINDS = {'절차', '코드', '문서'}


def catalog():
    """카탈로그 표에서 L → 걸린 Q 목록."""
    text = (KIT / 'reference/catalog.md').read_text(encoding='utf-8')
    out = {}
    for lid, qs in re.findall(r'^\| (L\d+) \| ([Q\d·]+) \|', text, re.M):
        out[lid] = set(qs.split('·'))
    return out


def find_guard(root: Path, g: str) -> bool:
    if g.startswith('점검표:'):
        return True
    p = root / g
    if p.exists():
        return True
    if '/' not in g:  # 이름만 적었으면 테스트 폴더에서 찾는다
        return any(root.glob(f'tests/**/{g}')) or any(root.glob(f'**/__tests__/{g}'))
    return False


def main(argv):
    if len(argv) < 2:
        print('모름: 사용법 — check-ledger.py <프로젝트 루트> [장부 경로]')
        return 3
    root = Path(argv[1]).resolve()
    led = Path(argv[2]) if len(argv) > 2 else root / 'docs/legal/LEGAL.yaml'
    if not led.exists():
        print(f'모름: 장부가 없다 — {led}')
        return 3
    try:
        data = yaml.safe_load(led.read_text(encoding='utf-8')) or {}
        cat = catalog()
    except Exception as e:  # 장부·카탈로그를 못 읽으면 판정하지 않는다
        print(f'모름: 읽기 실패 — {e}')
        return 3

    bad, unknown, notes = [], [], []
    feats = data.get('features') or {}
    for i in range(1, 14):
        q = f'Q{i}'
        f = feats.get(q) or {}
        st = f.get('state')
        if st not in STATES:
            bad.append(f'K1 {q}: state 가 없거나 틀렸다({st!r})')
        elif st == '모름':
            unknown.append(f'K1 {q}: 판정 못 함')
        elif not str(f.get('evidence') or '').strip():
            bad.append(f'K1 {q}: {st} 인데 근거가 비었다')

    items = data.get('items') or []
    ids = [it.get('id') for it in items]
    dup = {x for x in ids if ids.count(x) > 1}
    if dup:
        bad.append(f'항목 번호 중복: {sorted(dup)}')
    have = set(ids)
    on = {q for q, f in feats.items() if (f or {}).get('state') == '있음'}
    for lid, qs in cat.items():
        if qs & on and lid not in have:
            bad.append(f'K2 {lid}: {"·".join(sorted(qs & on))} 가 «있음»인데 장부에 없다')

    today = dt.date.today()
    for it in items:
        lid = it.get('id', '?')
        st = it.get('status')
        kind = set(it.get('kind') or [])
        if st not in STATUS:
            bad.append(f'{lid}: status 틀림({st!r})')
        if not kind or not kind <= KINDS:
            bad.append(f'{lid}: kind 틀림({sorted(kind)})')
        if st in ('해당없음', '범위밖'):
            if not str(it.get('note') or '').strip():
                bad.append(f'{lid}: {st} 인데 이유(note)가 없다')
            continue
        if not str(it.get('law') or '').strip():
            bad.append(f'K3 {lid}: 근거 조항이 없다')
        if not str(it.get('source') or '').startswith('http'):
            bad.append(f'K3 {lid}: 공식 출처 주소가 없다')
        v = it.get('verified')
        try:
            vd = v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v))
            if (today - vd).days > 365:
                notes.append(f'K3 {lid}: 조문 확인이 1년 넘었다({vd}) — 다시 확인')
        except ValueError:
            bad.append(f'K3 {lid}: 조문을 확인한 날(verified)이 없다')
        guards = [str(g) for g in (it.get('guard') or [])]
        if '코드' in kind and st == '완료':
            real = [g for g in guards if '미강제' not in g]
            if not guards:
                bad.append(f'K4 {lid}: 완료인데 지키는 것이 없다')
            elif not real:
                unknown.append(f'K4 {lid}: ⚠️ 미강제')
            for g in real:
                if not find_guard(root, g):
                    bad.append(f'K4 {lid}: 지키는 테스트가 없다 — {g}')
            if real and it.get('reverse_verified') is not True:
                bad.append(f'K5 {lid}: 역검증 기록이 없다')
        if '절차' in kind and st == '완료' and not it.get('evidence'):
            bad.append(f'K7 {lid}: 절차를 마쳤다는 증거(접수·수리 번호 등)가 없다')

    for n in notes:
        print('알림 ' + n)
    if bad:
        print('어긋남:\n  ' + '\n  '.join(bad))
        if unknown:
            print('모름:\n  ' + '\n  '.join(unknown))
        return 1
    if unknown:
        print('모름:\n  ' + '\n  '.join(unknown))
        return 3
    left = [it.get('id') for it in items if it.get('status') in ('진행', '예정')]
    print(f'맞음 — 특징 13 · 항목 {len(items)} · 남은 항목 {len(left)}' + (f' ({", ".join(left)})' if left else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
