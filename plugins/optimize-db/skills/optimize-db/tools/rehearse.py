#!/usr/bin/env python3
"""부하 리허설 — 확정한 «가장 몰리는 날» 시나리오를 단계적으로 걸고, 기준을 넘으면 즉시 멈춘다.

사용법
  python3 rehearse.py <시나리오.json> --plan                       # 네트워크 없이 단계별 초당 요청 수만 계산
  python3 rehearse.py <시나리오.json> --run --confirm <시나리오 이름> --out 결과.json

종료코드 (판정에는 '모름' 자리를 둔다)
  0  모든 단계를 기준 안에서 마쳤다
  1  기준을 넘어 멈췄다(멈춘 단계·까닭이 결과에 남는다) — 실패가 아니라 «한계를 찾은 것»
  2  사전 점검(precheck_cmd)이 «지금은 안 된다»고 했다 — 시작하지 않았다
  3  모름 — 설정 오류·대상에 닿지 못함·확인 문구 불일치

시나리오 형식은 references/scenario.md. 요청 본문의 {{i}}(가상 사용자 번호)·{{ts}}(지금 ISO 시각)·
{{tag}}(리허설 표시)를 바꿔 넣는다. 모든 요청에 X-Rehearsal: <tag> 헤더를 붙인다 — 끝난 뒤 그 표시로
리허설 데이터를 골라 지운다(지우기는 사용자 동의 뒤).
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request

WINDOW_S = 10


def env_sub(v):
    if isinstance(v, str):
        return re.sub(r'\$\{(\w+)\}', lambda m: os.environ.get(m.group(1), ''), v)
    if isinstance(v, dict):
        return {k: env_sub(x) for k, x in v.items()}
    if isinstance(v, list):
        return [env_sub(x) for x in v]
    return v


def fill(v, i, tag):
    if isinstance(v, str):
        return v.replace('{{i}}', str(i)).replace('{{tag}}', tag).replace(
            '{{ts}}', dt.datetime.now(dt.timezone.utc).isoformat())
    if isinstance(v, dict):
        return {k: fill(x, i, tag) for k, x in v.items()}
    if isinstance(v, list):
        return [fill(x, i, tag) for x in v]
    return v


def plan(sc):
    """단계마다 흐름별 초당 요청 수. 가상 사용자 수 × (1 / 주기)."""
    rows = []
    for st in sc['stages']:
        actors = max(1, round(sc['actors'] * st['pct'] / 100))
        flows = {f['name']: actors / f['per_actor_every_s'] for f in sc['flows']}
        rows.append({'pct': st['pct'], 'actors': actors, 'hold_s': st['hold_s'],
                     'rps': round(sum(flows.values()), 2), 'flows': {k: round(v, 2) for k, v in flows.items()}})
    return rows


def call(base, headers, f, i, tag, timeout):
    body = fill(f.get('body'), i, tag)
    data = json.dumps(body).encode() if body is not None else None
    h = {**headers, 'X-Rehearsal': tag, **({'Content-Type': 'application/json'} if data else {})}
    req = urllib.request.Request(base + fill(f['path'], i, tag), data=data, method=f.get('method', 'GET'), headers=h)
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ok = 200 <= r.status < 400
    except urllib.error.HTTPError as e:
        ok = e.code < 500 and e.code != 429
    except Exception:
        ok = False
    return ok, (time.monotonic() - t0) * 1000


def p95(xs):
    if not xs:
        return 0
    s = sorted(xs)
    return s[min(len(s) - 1, int(len(s) * 0.95))]


def health(url, timeout):
    if not url:
        return True, 0
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status < 400, (time.monotonic() - t0) * 1000
    except Exception:
        return False, (time.monotonic() - t0) * 1000


def run(sc, out_path):
    tgt = env_sub(sc['target'])
    base, headers = tgt['base_url'].rstrip('/'), tgt.get('headers', {})
    ab = sc['abort']
    tag = sc['tag']
    timeout = ab.get('request_timeout_s', 15)
    pool = cf.ThreadPoolExecutor(max_workers=sc.get('max_workers', 64))
    result = {'scenario': sc['name'], 'tag': tag, 'started': dt.datetime.now(dt.timezone.utc).isoformat(),
              'stages': [], 'aborted': None}
    bad_windows = 0
    for st in plan(sc):
        lat, err, n = [], 0, 0
        lock = threading.Lock()
        windows = []

        def done(fut):
            nonlocal err, n
            ok, ms = fut.result()
            with lock:
                n += 1
                lat.append(ms)
                if not ok:
                    err += 1

        end = time.monotonic() + st['hold_s']
        next_win = time.monotonic() + WINDOW_S
        seq = 0
        while time.monotonic() < end:
            tick = time.monotonic()
            for f in sc['flows']:
                k = st['actors'] / f['per_actor_every_s']  # 이번 1초에 보낼 수(소수는 확률로)
                cnt = int(k) + (1 if (seq * 0.618) % 1 < (k % 1) else 0)
                for _ in range(cnt):
                    seq += 1
                    pool.submit(call, base, headers, f, seq % st['actors'], tag, timeout).add_done_callback(done)
            if time.monotonic() >= next_win:
                with lock:
                    w = {'n': n, 'p95_ms': round(p95(lat)), 'err_rate': round(err / n, 4) if n else 0}
                    lat.clear(); err = 0; n = 0
                hok, hms = health(ab.get('health_url'), timeout)
                w['health_ms'] = round(hms)
                windows.append(w)
                over = (w['p95_ms'] > ab['p95_ms'] or w['err_rate'] > ab['error_rate']
                        or not hok or hms > ab.get('health_max_ms', 10**9))
                bad_windows = bad_windows + 1 if over else 0
                print(f"[{st['pct']}%] {w}", flush=True)
                if bad_windows >= ab.get('consecutive', 2):
                    result['aborted'] = {'stage_pct': st['pct'], 'window': w,
                                         'reason': 'p95·오류율·헬스 기준 초과가 연속'}
                    break
                next_win += WINDOW_S
            time.sleep(max(0, 1 - (time.monotonic() - tick)))
        result['stages'].append({**st, 'windows': windows})
        if result['aborted']:
            break
    pool.shutdown(wait=False, cancel_futures=True)
    result['ended'] = dt.datetime.now(dt.timezone.utc).isoformat()
    with open(out_path, 'w', encoding='utf8') as fp:
        json.dump(result, fp, ensure_ascii=False, indent=1)
    return 1 if result['aborted'] else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scenario')
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--run', action='store_true')
    ap.add_argument('--confirm', default='')
    ap.add_argument('--out', default='rehearsal-result.json')
    a = ap.parse_args()
    try:
        sc = json.load(open(a.scenario, encoding='utf8'))
        for k in ('name', 'tag', 'actors', 'flows', 'stages', 'abort', 'target'):
            assert k in sc, f'시나리오에 {k} 가 없다'
        assert sc['stages'][0]['pct'] <= 25, '첫 단계는 25% 이하로 시작한다'
        assert all(f['per_actor_every_s'] > 0 for f in sc['flows'])
    except Exception as e:
        print(f'모름 — 시나리오 오류: {e}', file=sys.stderr)
        return 3
    if a.plan or not a.run:
        for r in plan(sc):
            print(json.dumps(r, ensure_ascii=False))
        return 0
    if a.confirm != sc['name']:
        print('모름 — --confirm 이 시나리오 이름과 다르다(실행 의사를 글자 그대로 확인한다)', file=sys.stderr)
        return 3
    # 운영 리허설의 안전 조건은 건너뛰지 않는다 — 빠지면 시작하지 않는다(모름)
    pre = sc.get('precheck_cmd')
    if not pre or not sc['abort'].get('health_url'):
        print('모름 — precheck_cmd 와 abort.health_url 은 --run 에 필수다', file=sys.stderr)
        return 3
    missing = sorted({m for m in re.findall(r'\$\{(\w+)\}', json.dumps([sc['target'], sc['abort']])) if not os.environ.get(m)})
    if missing:
        print(f'모름 — 환경변수가 비었다: {", ".join(missing)}', file=sys.stderr)
        return 3
    if not env_sub(sc['target'])['base_url'].startswith('http'):
        print('모름 — target.base_url 이 http 로 시작하지 않는다', file=sys.stderr)
        return 3
    p = subprocess.run(pre, shell=True, capture_output=True, text=True)
    print(p.stdout.strip())
    if p.returncode != 0:
        print('사전 점검이 «지금은 안 된다» — 시작하지 않는다', file=sys.stderr)
        return 2
    hok, _ = health(env_sub(sc['abort']).get('health_url'), 10)
    if not hok:
        print('모름 — 시작 전 헬스 확인 실패. 아픈 대상에 부하를 걸지 않는다', file=sys.stderr)
        return 3
    return run(sc, a.out)


if __name__ == '__main__':
    sys.exit(main())
