#!/usr/bin/env python3
"""모드 6 완벽 기준표 검사 — 표가 갖춰졌는가, 끝내도 되는가.

  python3 purpose_check.py <기준표.md>           # 끝낼 때: 0 끝내도 됨 · 1 실패·모름이 남음 · 3 표가 틀림
  python3 purpose_check.py <기준표.md> --draft   # 첫 표: 꼴만 본다(실패가 있어도 0)
  python3 purpose_check.py - [--draft] < 표       # 파일 없이 표준 입력으로
  python3 purpose_check.py --selftest

표 꼴: | # | 조건 | 확인 | 판정 | — 판정은 통과 · 실패 · 모름 · 남음(— 사유). 첫 칸은 아무것이나.
반드시 있어야 하는 줄 — 조건 칸이 이 낱말로 «시작»하는 줄: 목적 · 헛경보 · 과한 절차 · 기능 유지 · 시험.
(다른 줄 안에 낱말이 지나가듯 나오는 것으로는 안 된다 — 2026-12-15 실측: 목적 줄의 «기능 유지 문턱» 때문에 기능 유지 줄이 빠져도 통과했다.)
완벽을 위해 들인 기준이 역효과를 내는지(헛경보·과한 절차)와 원래 기능이 그대로인지를 빼고 «완벽»을 말하지 않게 한다.
"""
import re
import sys

REQUIRED = ['목적', '헛경보', '과한 절차', '기능 유지', '시험']
VERDICTS = ('통과', '실패', '모름', '남음')


def rows(text):
    out = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')] if line.strip().startswith('|') else []
        if len(cells) < 4 or set(''.join(cells)) <= set('-: '):
            continue
        out.append(cells)
    return out[1:] if out else []  # 첫 줄은 머리


def check(text, draft=False):
    """→ (종료코드, 사유 목록)"""
    rs = rows(text)
    if not rs:
        return 3, ['기준표가 없다']
    errs, fails = [], []
    for c in rs:
        cond, how, verdict = c[1], c[2], c[3]
        v = re.sub(r'[*_`]', '', verdict).strip()
        if not how:
            errs.append(f'«{cond}» — 무엇으로 확인하는지가 비었다')
        kind = next((k for k in VERDICTS if v.startswith(k)), None)
        if not kind:
            errs.append(f'«{cond}» — 판정이 {"·".join(VERDICTS)} 가 아니다: {verdict!r}')
        elif kind == '남음' and not re.search(r'[—:-]\s*\S', v[2:]):
            errs.append(f'«{cond}» — 남음에는 사유를 적는다(남음 — 사유)')
        elif kind in ('실패', '모름'):
            fails.append(f'«{cond}» {kind}')
    heads = [re.sub(r'[*_`]', '', c[1]).strip() for c in rs]
    errs += [f'반드시 있어야 하는 줄 «{k}» 이 없다(조건 칸이 «{k}» 로 시작)' for k in REQUIRED if not any(h.startswith(k) for h in heads)]
    if errs:
        return 3, errs
    if fails and not draft:
        return 1, fails
    return 0, []


def selftest():
    good = """| # | 조건 | 확인 | 판정 |
|---|---|---|---|
| 1 | 목적이 설명·본문에서 같다(기능 유지 문턱 포함) | 낱말 검색 | 통과 |
| 2 | 헛경보가 없다 | 실물 실측 | 통과 |
| 3 | 과한 절차가 없다 | 절차 본문 | **통과(고침)** |
| 4 | 기능 유지 | 전후 비교 | 남음 — 외부 콘솔이라 사용자 몫 |
| 5 | 시험 — 지키는 시험이 돈다 | 판정을 끄면 실패 | 통과 |"""
    assert check(good) == (0, []), check(good)
    assert check(good.replace('| 통과 |\n| 3', '| 실패 |\n| 3'))[0] == 1
    assert check(good.replace('| 통과 |\n| 3', '| 실패 |\n| 3'), draft=True)[0] == 0
    assert check(good.replace('헛경보가 없다', '오탐 없음'))[0] == 3            # 반드시 줄 빠짐
    assert check(good.replace('| 4 | 기능 유지 |', '| 4 | 원래 일 |'))[0] == 3   # 다른 줄에 낱말이 지나가도 안 됨
    assert check(good.replace('남음 — 외부 콘솔이라 사용자 몫', '남음'))[0] == 3  # 사유 없는 남음
    assert check(good.replace('| 낱말 검색 |', '|  |'))[0] == 3                # 확인 방법 빈칸
    assert check(good.replace('판정을 끄면 실패 | 통과', '판정을 끄면 실패 | 아마 됨'))[0] == 3   # 판정 낱말 아님
    assert check('표 없음')[0] == 3
    print('purpose_check --selftest: 통과 — 9건')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--selftest']:
        selftest(); sys.exit(0)
    if not a:
        print(__doc__); sys.exit(3)
    text = sys.stdin.read() if a[0] == '-' else open(a[0], encoding='utf-8').read()
    code, why = check(text, draft='--draft' in a)
    print({0: '통과 — 끝내도 된다' if '--draft' not in a else '꼴 통과', 1: '실패·모름이 남았다', 3: '표가 틀렸다'}[code])
    for w in why:
        print('  ·', w)
    sys.exit(code)
