#!/usr/bin/env python3
"""PostgreSQL 점검 — 읽기 전용 질의만 던져 부하·구조·보안 지적을 JSON 으로 낸다.

사용법
  python3 pg_inspect.py --via supabase [--out 결과.json]        # 현재 폴더의 supabase 연결(--linked)
  python3 pg_inspect.py --via psql --dsn "$DATABASE_URL" [--out 결과.json]

종료코드 (판정에는 '모름' 자리를 둔다)
  0  높은 지적 없음
  1  높은 지적(high) 있음
  3  모름 — DB 에 붙지 못했거나 핵심 질의가 실패했다(통과가 아니다)

질의는 전부 SELECT 다. 쓰기·잠금을 하지 않는다. 운영 DB 에서 돌려도 되지만 대상 DB 가
아파 보이면(연결 대기·시간 초과) 바로 멈추고 나중에 다시 돈다.
"""
import argparse
import json
import subprocess
import sys

Q = {}

Q['settings'] = """
select name, setting, unit from pg_settings
where name in ('max_connections','shared_buffers','effective_cache_size','work_mem',
  'statement_timeout','idle_in_transaction_session_timeout','max_worker_processes')
"""

Q['connections'] = """
select coalesce(application_name,'') app, state, count(*)::int n,
  coalesce(max(extract(epoch from now()-query_start))::int,0) longest_s
from pg_stat_activity where backend_type='client backend' group by 1,2 order by 3 desc
"""

Q['tables'] = """
select schemaname||'.'||relname tbl, n_live_tup::bigint rows, n_dead_tup::bigint dead,
  pg_total_relation_size(relid)::bigint bytes, seq_scan::bigint, seq_tup_read::bigint,
  coalesce(idx_scan,0)::bigint idx_scan
from pg_stat_all_tables
where schemaname not in ('pg_catalog','information_schema','pg_toast')
order by pg_total_relation_size(relid) desc limit 25
"""

Q['unused_indexes'] = """
select s.schemaname||'.'||s.relname tbl, s.indexrelname idx, pg_relation_size(s.indexrelid)::bigint bytes
from pg_stat_all_indexes s join pg_index i on i.indexrelid=s.indexrelid
where s.idx_scan=0 and not i.indisprimary and not i.indisunique
  and s.schemaname not in ('pg_catalog','information_schema','pg_toast','auth','storage','realtime','extensions','cron','vault','graphql','graphql_public','net','pgsodium','supabase_functions','supabase_migrations','_realtime','pgbouncer')
order by 3 desc limit 30
"""

Q['duplicate_indexes'] = """
select indrelid::regclass::text tbl, array_agg(indexrelid::regclass::text) idxs
from pg_index x where (select relnamespace::regnamespace::text from pg_class where oid=x.indrelid) not in ('pg_catalog','information_schema','pg_toast','auth','storage','realtime','extensions','cron','vault','graphql','graphql_public','net','pgsodium','supabase_functions','supabase_migrations','_realtime','pgbouncer')
group by indrelid, indkey::text, indclass::text, coalesce(indexprs::text,''), coalesce(indpred::text,'')
having count(*) > 1
"""

Q['unindexed_fks'] = """
select c.conrelid::regclass::text tbl, c.conname fk
from pg_constraint c
where c.contype='f' and c.connamespace='public'::regnamespace
  and not exists (select 1 from pg_index i where i.indrelid=c.conrelid
    and (i.indkey::int2[])[0:array_length(c.conkey,1)-1] @> c.conkey::int2[])
"""

Q['cache_hit'] = """
select round(100.0*sum(heap_blks_hit)/nullif(sum(heap_blks_hit+heap_blks_read),0),2)::float pct
from pg_statio_user_tables
"""

Q['top_statements'] = """
select left(regexp_replace(query,'\\s+',' ','g'),160) q, calls::bigint,
  round(mean_exec_time::numeric,1)::float mean_ms, round((total_exec_time/1000)::numeric)::bigint total_s
from pg_stat_statements order by total_exec_time desc limit 20
"""

Q['cron_jobs'] = """
with s as (select regexp_replace(query,'\\s+',' ','g') q, mean_exec_time m, calls from pg_stat_statements)
select j.jobname, j.schedule, j.active, round(coalesce(max(s.m),0)::numeric)::int mean_ms
from cron.job j left join s on s.q = regexp_replace(rtrim(j.command,'; '),'\\s+',' ','g')
  or s.q = regexp_replace(j.command,'\\s+',' ','g')
group by 1,2,3 order by 4 desc
"""

Q['cron_history'] = """
select count(*)::bigint n, pg_total_relation_size('cron.job_run_details')::bigint bytes,
  min(start_time)::text oldest from cron.job_run_details
"""

Q['rls_off'] = """
select n.nspname||'.'||c.relname tbl from pg_class c join pg_namespace n on n.oid=c.relnamespace
where c.relkind='r' and n.nspname='public' and not c.relrowsecurity
  and not exists (select 1 from pg_depend d where d.objid=c.oid and d.deptype='e')
"""

Q['definer_no_path'] = """
select distinct p.proname fn from pg_proc p join pg_namespace n on n.oid=p.pronamespace
where n.nspname='public' and p.prosecdef and not exists (select 1 from pg_depend d where d.objid=p.oid and d.deptype='e')
  and not exists (select 1 from unnest(coalesce(p.proconfig,'{}')) x where x like 'search_path=%')
"""


Q['extra'] = """
select
  (select max(age(datfrozenxid))::bigint from pg_database) xid_age,
  exists(select 1 from pg_extension where extname='http') has_http_ext,
  (select count(*)::int from pg_proc p join pg_namespace n on n.oid=p.pronamespace
     where n.nspname='public' and p.prosrc ~* 'http_(get|post|put|delete|request)\\(') sync_http_fns,
  coalesce(current_setting('cron.use_background_workers', true),'') cron_bgw,
  (select coalesce(string_agg(r.rolname||':'||coalesce((select x from unnest(s.setconfig) x where x like 'statement_timeout=%'),'none'),','),'')
     from pg_roles r left join pg_db_role_setting s on s.setrole=r.oid
     where r.rolname in ('authenticated','anon','authenticator')) role_timeouts
"""

Q['cron_same_minute'] = """
select count(*)::int n from cron.job where active and schedule like '* * * * *%'
"""

# 되풀이 쓰기 — «같은 제목, 매번 다른 본문»이 몰린 행. 중복 막기(같은 제목·본문이면 건너뛰기)가
#   본문 속 바뀌는 값(「N분 전」·「N회」) 때문에 안 걸릴 때 남는 흔적이다. 쓸 때마다 푸시·메일이 함께 나간다.
#   title·body·created_at 이 다 있는 public 표만 본다. query_to_xml 은 읽기 전용 동적 질의다.
#   2026-11-16 실측: 감시 알림 한 제목에 30일 68건·본문 33종 — 정상 알림은 본문 1~7종이었다.
Q['repeat_writes'] = """
with t as (select c.table_schema||'.'||c.table_name tbl from information_schema.columns c
  where c.table_schema='public' and c.column_name in ('title','body','created_at') group by 1 having count(*)=3)
select t.tbl, (xpath('/row/title/text()', r))[1]::text title,
  (xpath('/row/n/text()', r))[1]::text::int n, (xpath('/row/bodies/text()', r))[1]::text::int bodies
from t, unnest(xpath('/table/row', query_to_xml(format(
  'select title, count(*) n, count(distinct body) bodies from %s where created_at > now() - interval ''30 days''
   group by title having count(*) >= 30 and count(distinct body) >= 10 order by 2 desc limit 5', t.tbl), false, false, ''))) r
"""

CORE = {'settings', 'connections', 'tables'}


def run(via, dsn, sql):
    sql = ' '.join(sql.split())
    if via == 'supabase':
        p = subprocess.run(['supabase', 'db', 'query', '--linked', sql, '-o', 'json'],
                           capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout)[-300:])
        return json.loads(p.stdout)['rows']
    p = subprocess.run(['psql', dsn, '-X', '-A', '-t', '-c',
                        f"select coalesce(json_agg(t),'[]') from ({sql}) t"],
                       capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-300:])
    return json.loads(p.stdout.strip() or '[]')


def judge(r):
    """결과 → 지적 목록. 기준은 references/checklist.md 의 «통과 기준»과 같다."""
    f = []
    add = lambda lvl, what, why: f.append({'level': lvl, 'what': what, 'why': why})
    st = {x['name']: x['setting'] for x in r.get('settings') or []}
    maxc = int(st.get('max_connections', 0) or 0)
    used = sum(x['n'] for x in r.get('connections') or [])
    if maxc and used > 0.7 * maxc:
        add('high', f'연결 {used}/{maxc}', '연결의 70% 넘게 쓰고 있다 — 몰리면 연결 대기로 멈춘다')
    if st.get('statement_timeout') in ('0', None):
        add('mid', 'statement_timeout=0', '쿼리 시간 제한이 없다 — 막힌 쿼리가 연결을 무한정 붙잡는다(역할별로라도 건다)')
    for x in r.get('connections') or []:
        if x['state'] == 'active' and x['longest_s'] > 60 and x['app'] not in ('pg_cron',):
            add('mid', f"{x['app'] or '(이름 없음)'} 활성 {x['longest_s']}초", '1분 넘게 도는 쿼리가 있다')
        if x['state'] == 'idle in transaction' and x['longest_s'] > 30:
            add('high', f"트랜잭션 열린 채 {x['longest_s']}초", '잠금·연결을 붙잡는다 — idle_in_transaction_session_timeout')
    for t in r.get('tables') or []:
        if t['rows'] > 10000 and t['seq_scan'] > 1000 and t['seq_tup_read'] > 50 * t['rows'] * max(1, t['idx_scan'] // 1_000_000):
            add('high', f"{t['tbl']} 순차 훑기 {t['seq_scan']}회({t['seq_tup_read']}행)",
                '큰 표를 색인 없이 처음부터 훑는 쿼리가 있다 — top_statements 에서 범인을 찾는다')
        if t['rows'] > 1000 and t['dead'] > 0.2 * t['rows']:
            add('mid', f"{t['tbl']} 죽은 행 {t['dead']}", '정리(autovacuum)가 따라가지 못한다')
    for x in r.get('duplicate_indexes') or []:
        add('low', f"{x['tbl']} 중복 색인 {x['idxs']}", '쓰기만 무겁게 한다 — 하나만 남긴다')
    big_unused = [x for x in r.get('unused_indexes') or [] if x['bytes'] > 1_000_000]
    for x in big_unused:
        add('low', f"{x['tbl']}.{x['idx']} 미사용 {x['bytes']//1_000_000}MB", '한 번도 안 쓴 색인(통계 초기화 시점 확인 뒤 정리)')
    if r.get('unindexed_fks'):
        add('low', f"색인 없는 외래키 {len(r['unindexed_fks'])}개", '부모 행을 지우거나 그 칸으로 찾을 때 순차 훑기')
    ch = (r.get('cache_hit') or [{}])[0].get('pct')
    if ch is not None and ch < 95:
        add('high', f'캐시 적중 {ch}%', '자주 읽는 자료가 메모리에 안 들어간다 — 등급·쿼리·양을 본다')
    per_min = [j for j in r.get('cron_jobs') or [] if j['active'] and j['schedule'].startswith('* * * * *')]
    if len(per_min) > 10:
        add('high', f'1분 주기 cron {len(per_min)}개',
            '작업마다 새 연결·시동 비용을 낸다 — 한 함수로 묶어 한 연결에서 차례로 부른다')
    for j in r.get('cron_jobs') or []:
        if j['active'] and j['mean_ms'] > 5000:
            add('high', f"cron {j['jobname']} 평균 {j['mean_ms']}ms", '오래 붙잡는 정기 작업 — 외부 호출·큰 표 훑기를 의심한다')
    h = (r.get('cron_history') or [{}])[0]
    if h.get('n', 0) > 100000:
        add('mid', f"cron 실행 기록 {h['n']}행", '보관 기간을 줄이고 (jobid,start_time) 색인 — 감시 질의가 훑는다')
    for x in r.get('rls_off') or []:
        add('high', f"{x['tbl']} RLS 꺼짐", '공개 스키마 표에 행 권한이 없다 — 누구나 읽고 쓸 수 있는지 확인')
    for x in r.get('definer_no_path') or []:
        add('mid', f"{x['fn']} SECURITY DEFINER search_path 없음", '권한 상승 함수가 경로를 고정하지 않았다')

    ex = (r.get('extra') or [{}])[0]
    if ex.get('xid_age', 0) > 200_000_000:
        add('high', f"트랜잭션 번호 나이 {ex['xid_age']}", '번호 고갈(wraparound) 위험 — 청소(vacuum)가 따라가는지 본다')
    if ex.get('sync_http_fns', 0) > 0:
        add('high', f"DB 함수 {ex['sync_http_fns']}개가 외부 HTTP 를 동기로 부른다",
            '응답을 기다리는 동안 연결·트랜잭션을 붙잡는다 — pg_net(비동기)이나 DB 밖(서버 기능)으로 옮긴다')
    if ex.get('cron_bgw') == 'off' and len(per_min) > 0:
        add('mid', 'cron 이 작업마다 새 연결을 연다(use_background_workers=off)', '작은 작업이 많으면 시동 비용이 쌓인다 — 묶는다')
    rt = ex.get('role_timeouts', '')
    if 'authenticated:none' in rt or 'anon:none' in rt:
        add('mid', f'역할별 시간 제한 없음({rt})', '앱 사용자 역할에 statement_timeout 을 건다(예: 8s)')
    for x in r.get('repeat_writes') or []:
        add('mid', f"{x['tbl']} 「{x['title'][:40]}」 30일 {x['n']}건 · 본문 {x['bodies']}종",
            '같은 제목이 본문만 바뀌며 되풀이 쓰였다 — references/checklist.md 「되풀이 쓰기」 절 순서로 쓰는 곳·비교 칸·근본 원인까지 따라간다')
    same = (r.get('cron_same_minute') or [{}])[0].get('n', 0)
    if same > 8:
        add('high', f'같은 분에 함께 도는 cron {same}개', 'Supabase 권장은 동시 8개 이하 — 묶거나 시각을 흩는다')
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--via', choices=['supabase', 'psql'], required=True)
    ap.add_argument('--dsn', default='')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if a.via == 'psql' and not a.dsn:
        print('--via psql 에는 --dsn 이 필요하다', file=sys.stderr)
        return 3
    res, skipped = {}, {}
    for k, sql in Q.items():
        try:
            res[k] = run(a.via, a.dsn, sql)
        except Exception as e:  # 확장이 없거나(pg_cron·pg_stat_statements) 권한이 없으면 그 항목만 «모름»
            skipped[k] = str(e)[:200]
            if k in CORE:
                print(f'모름 — 핵심 질의 {k} 실패: {skipped[k]}', file=sys.stderr)
                return 3
    findings = judge(res)
    out = {'results': res, 'skipped': skipped, 'findings': findings}
    if a.out:
        with open(a.out, 'w', encoding='utf8') as fp:
            json.dump(out, fp, ensure_ascii=False, indent=1, default=str)
    for x in findings:
        print(f"[{x['level']}] {x['what']} — {x['why']}")
    for k, e in skipped.items():
        print(f'[모름] {k}: {e[:120]}')
    return 1 if any(x['level'] == 'high' for x in findings) else 0


if __name__ == '__main__':
    sys.exit(main())
