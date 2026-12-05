#!/usr/bin/env python3
"""도구 자체 시험 — 네트워크·DB 없이 돈다. 실행: python3 tools/test_tools.py"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rehearse  # noqa: E402

# 단계별 초당 요청 = 사람 수 × 비율 ÷ 주기
sc = {'actors': 400, 'flows': [{'name': 'a', 'per_actor_every_s': 10}, {'name': 'b', 'per_actor_every_s': 100}],
      'stages': [{'pct': 25, 'hold_s': 1}, {'pct': 100, 'hold_s': 1}]}
p = rehearse.plan(sc)
assert p[0]['actors'] == 100 and p[0]['rps'] == 11.0, p[0]
assert p[1]['rps'] == 44.0, p[1]

with tempfile.TemporaryDirectory() as d:
    def rc(*a):
        return subprocess.run([sys.executable, *a], capture_output=True, text=True).returncode
    # 흔적 없는 폴더는 모름(3)
    assert rc(os.path.join(HERE, 'detect_db.py'), d) == 3
    # 첫 단계가 25% 를 넘으면 모름(3)
    bad = dict(sc, name='x', tag='t', abort={}, target={'base_url': ''}, stages=[{'pct': 50, 'hold_s': 1}])
    f = os.path.join(d, 's.json')
    json.dump(bad, open(f, 'w'))
    assert rc(os.path.join(HERE, 'rehearse.py'), f, '--plan') == 3
    # 확인 문구가 이름과 다르면 모름(3)
    json.dump(dict(bad, stages=sc['stages']), open(f, 'w'))
    assert rc(os.path.join(HERE, 'rehearse.py'), f, '--run', '--confirm', 'y') == 3
    # 사전 점검·헬스 주소가 없거나 환경변수가 비면 모름(3) — 조용히 건너뛰지 않는다
    good = dict(bad, name='y', stages=sc['stages'], precheck_cmd='true',
                abort={'health_url': 'http://127.0.0.1:9/h', 'p95_ms': 1, 'error_rate': 0},
                target={'base_url': 'http://127.0.0.1:9', 'headers': {'Authorization': 'Bearer ${NO_SUCH_TOKEN_X}'}})
    for drop in ('precheck_cmd', None):
        s2 = {k: v for k, v in good.items() if k != drop}
        if drop is None:
            s2['abort'] = {'p95_ms': 1, 'error_rate': 0}
        json.dump(s2, open(f, 'w'))
        r = subprocess.run([sys.executable, os.path.join(HERE, 'rehearse.py'), f, '--run', '--confirm', 'y'],
                           capture_output=True, text=True)
        assert r.returncode == 3 and '필수' in r.stderr, (drop, r.stderr)
    json.dump(good, open(f, 'w'))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'rehearse.py'), f, '--run', '--confirm', 'y'],
                       capture_output=True, text=True)
    assert r.returncode == 3 and 'NO_SUCH_TOKEN_X' in r.stderr, r.stderr  # 빈 토큰은 그 이름으로 막는다
    # supabase 흔적은 supabase-postgres 로 잡는다
    os.makedirs(os.path.join(d, 'supabase'))
    open(os.path.join(d, 'supabase', 'config.toml'), 'w').close()
    out = subprocess.run([sys.executable, os.path.join(HERE, 'detect_db.py'), d], capture_output=True, text=True)
    assert out.returncode == 0 and json.loads(out.stdout)['databases'][0]['kind'] == 'supabase-postgres'

# 되풀이 쓰기 판정 — 본문이 매번 바뀐 줄만 지적하고, 질의가 못 돌면(키 없음) 지적하지 않는다
import pg_inspect  # noqa: E402
fs = pg_inspect.judge({'repeat_writes': [{'tbl': 'public.notification', 'title': '서버 작업 이상 — x', 'n': 68, 'bodies': 33}]})
assert any(f['level'] == 'mid' and '본문 33종' in f['what'] for f in fs), fs
assert not any('본문' in f['what'] for f in pg_inspect.judge({})), '결과 없음에 지적이 나왔다'

# 장부 재점검 — 유지·풀림·모름을 가르고, 못 잰 것을 유지로 섞지 않는다
import recheck  # noqa: E402
def fake_sql(q):
    if 'boom' in q: raise RuntimeError('연결 실패')
    if 'two' in q: return [{'ok': True}, {'ok': True}]
    return [{'ok': 'true' in q}]
E = [{'id': 'a', 'check': {'sql': 'select true as ok'}}, {'id': 'b', 'check': {'sql': 'select false as ok'}},
     {'id': 'c', 'check': {'sql': 'boom'}}, {'id': 'd', 'check': {'sql': 'two'}}, {'id': 'e', 'check': {'manual': '대시보드'}},
     {'id': 'f'}, {'id': 'g', 'check': {'cmd': 'x'}}, {'id': 'h', 'status': 'retired', 'check': {'sql': 'boom'}}]
codes = {'x': (127, 'not found')}
R = {r['id']: r['verdict'] for r in recheck.evaluate(E, fake_sql, lambda c: codes[c])}
assert R == {'a': '유지', 'b': '풀림', 'c': '모름', 'd': '모름', 'e': '모름', 'f': '모름', 'g': '모름', 'h': '걷음'}, R
assert recheck.exit_code([{'verdict': '유지'}, {'verdict': '모름'}]) == 3
assert recheck.exit_code([{'verdict': '풀림'}, {'verdict': '모름'}]) == 1
assert recheck.exit_code([{'verdict': '유지'}, {'verdict': '걷음'}]) == 0

assert recheck.dup_ids([{'id': 'L-1'}, {'id': 'L-2'}, {'id': 'L-1'}]) == ['L-1']
assert recheck.dup_ids([{'id': 'L-1'}, {'id': 'L-2'}]) == []

print('ok')
