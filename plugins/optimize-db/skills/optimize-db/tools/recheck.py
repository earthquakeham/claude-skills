#!/usr/bin/env python3
"""DB 조치 장부 재점검 — 전에 한 조치가 아직 유지되는지 하나씩 다시 잰다.

  python3 recheck.py docs/reports/db-ledger.yaml --via supabase [--out 결과.json] [--only L-03]
  python3 recheck.py docs/reports/db-ledger.yaml --via psql --dsn "$DATABASE_URL"

장부 한 줄의 check 는 셋 중 하나다(references/ledger.md):
  sql:    한 줄을 돌려주고 그 줄의 ok 칸이 true 면 유지, false 면 풀림
  cmd:    프로젝트 루트에서 셸 명령. 종료코드 0 유지 · 1 풀림 · 그 밖(도구 없음·시간 초과) 모름
  manual: 기계가 못 재는 것(대시보드 설정 등). 언제나 모름 — 사람이 보고 적는다

판정마다 유지 · 풀림 · 모름. 종료코드: 풀림이 하나라도 있으면 1, 없고 모름이 있으면 3, 전부 유지면 0.
status: retired 인 줄은 재지 않는다(조치를 일부러 걷은 것).
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

KEEP, BROKE, UNKNOWN = '유지', '풀림', '모름'


def judge_one(entry, run_sql, run_cmd):
    c = entry.get('check') or {}
    try:
        if 'sql' in c:
            rows = run_sql(c['sql'])
            if len(rows) != 1 or 'ok' not in rows[0]:
                return UNKNOWN, f'한 줄·ok 칸을 돌려주지 않았다({len(rows)}줄)'
            v = rows[0]['ok']
            if v is True:
                return KEEP, ''
            if v is False:
                return BROKE, rows[0].get('why') or 'ok=false'
            return UNKNOWN, f'ok 가 참/거짓이 아니다({v!r})'
        if 'cmd' in c:
            code, out = run_cmd(c['cmd'])
            if code == 0:
                return KEEP, ''
            if code == 1:
                return BROKE, out[-200:]
            return UNKNOWN, f'종료코드 {code}: {out[-200:]}'
        if 'manual' in c:
            return UNKNOWN, f'손 확인: {c["manual"]}'
        return UNKNOWN, '검사가 없다 — check 를 적는다'
    except Exception as e:  # 질의 실패·연결 실패는 모름이지 유지가 아니다
        return UNKNOWN, str(e)[-200:]


def evaluate(entries, run_sql, run_cmd, only=None):
    out = []
    for e in entries:
        if only and e.get('id') != only:
            continue
        if e.get('status') == 'retired':
            out.append({'id': e.get('id'), 'verdict': '걷음', 'note': e.get('retired_why', '')})
            continue
        v, note = judge_one(e, run_sql, run_cmd)
        out.append({'id': e.get('id'), 'title': e.get('title', ''), 'verdict': v, 'note': note,
                    'fix': e.get('fix', ''), 'watcher': e.get('watcher', '')})
    return out


def dup_ids(entries):
    seen, dup = set(), []
    for e in entries:
        i = e.get('id')
        if i in seen and i not in dup:
            dup.append(i)
        seen.add(i)
    return dup


def exit_code(results):
    vs = {r['verdict'] for r in results}
    return 1 if BROKE in vs else 3 if UNKNOWN in vs else 0


def shell(cmd):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, '시간 초과'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ledger')
    ap.add_argument('--via', choices=['supabase', 'psql'], required=True)
    ap.add_argument('--dsn', default='')
    ap.add_argument('--only', default='')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    try:
        import yaml
        doc = yaml.safe_load(open(a.ledger, encoding='utf-8')) or {}
    except Exception as e:
        print(f'장부를 못 읽었다: {e}', file=sys.stderr)
        return 3
    entries = doc.get('entries') or []
    if not entries:
        print('장부에 줄이 없다 — 모름', file=sys.stderr)
        return 3
    dup = dup_ids(entries)
    if dup:  # 세션 둘이 같은 다음 번호를 집는다 — 겹친 번호는 «어느 조치인가»를 모호하게 만든다
        print(f'번호가 겹친다: {", ".join(dup)} — 뒤에 쓴 쪽을 다음 빈 번호로 옮긴다', file=sys.stderr)
        return 3
    import pg_inspect
    res = evaluate(entries, lambda q: pg_inspect.run(a.via, a.dsn, q), shell, a.only or None)
    for r in res:
        print(f"[{r['verdict']}] {r['id']} {r.get('title', '')}" + (f" — {r['note']}" if r['note'] else ''))
    n = {k: sum(r['verdict'] == k for r in res) for k in (KEEP, BROKE, UNKNOWN, '걷음')}
    print(' · '.join(f'{k} {v}' for k, v in n.items()))
    if a.out:
        json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return exit_code(res)


if __name__ == '__main__':
    sys.exit(main())
