#!/usr/bin/env python3
"""프로젝트가 쓰는 DB 종류를 파일 흔적으로 판별한다 — 점검 항목·도구가 DB 종류마다 다르다.

사용법: python3 detect_db.py [프로젝트 루트=.]   → 표준출력에 JSON

종료코드
  0  하나 이상 찾았다(여럿이면 전부 나열 — 주 DB 는 사람이 정한다)
  3  모름 — 흔적이 없다. 짐작하지 말고 사용자에게 묻는다
"""
import json
import os
import re
import sys

# (종류, 근거 파일 패턴 또는 의존성 이름, 점검 경로)
SIGNS = [
    ('supabase-postgres', ['supabase/config.toml'], ['@supabase/supabase-js', 'supabase'], 'pg_inspect.py --via supabase'),
    ('postgres', ['prisma/schema.prisma:postgresql', 'drizzle.config.*:postgres'], ['pg', 'postgres', 'psycopg', 'psycopg2', 'asyncpg', '@neondatabase/serverless'], 'pg_inspect.py --via psql'),
    ('mysql', ['prisma/schema.prisma:mysql'], ['mysql', 'mysql2', 'pymysql', 'mysqlclient', '@planetscale/database'], 'references/db-types.md#mysql'),
    ('sqlite', ['prisma/schema.prisma:sqlite', '*.sqlite', '*.sqlite3'], ['sqlite3', 'better-sqlite3', 'expo-sqlite', '@libsql/client'], 'references/db-types.md#sqlite'),
    ('mongodb', ['prisma/schema.prisma:mongodb'], ['mongodb', 'mongoose', 'pymongo', 'motor'], 'references/db-types.md#mongodb'),
    ('firestore', ['firestore.rules', 'firebase.json'], ['firebase', 'firebase-admin', '@react-native-firebase/firestore', 'google-cloud-firestore'], 'references/db-types.md#firestore'),
    ('redis', [], ['redis', 'ioredis', '@upstash/redis'], 'references/db-types.md#redis'),
]
SKIP = {'node_modules', '.git', '.next', 'dist', 'build', '.venv', 'venv', 'Pods', 'ios', 'android', '.expo'}


def deps(root):
    """package.json·requirements·pyproject 의 의존성 이름을 모은다(하위 워크스페이스 포함)."""
    names = set()
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        if d.count(os.sep) - root.count(os.sep) > 4:
            dirs[:] = []
        for f in files:
            p = os.path.join(d, f)
            try:
                if f == 'package.json':
                    j = json.load(open(p, encoding='utf8'))
                    for k in ('dependencies', 'devDependencies'):
                        names |= set((j.get(k) or {}).keys())
                elif f in ('requirements.txt', 'pyproject.toml', 'Pipfile'):
                    names |= set(re.findall(r'^\s*"?([A-Za-z0-9_.\-]+)', open(p, encoding='utf8').read(), re.M))
            except Exception:
                pass
    return {n.lower() for n in names}


def file_hit(root, pat):
    path, _, needle = pat.partition(':')
    if '*' in path:
        rx = re.compile('^' + re.escape(path).replace(r'\*', '.*') + '$')
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP]
            for f in files:
                if rx.match(f):
                    p = os.path.join(d, f)
                    if not needle or needle in open(p, encoding='utf8', errors='ignore').read():
                        return os.path.relpath(p, root)
        return None
    p = os.path.join(root, path)
    if os.path.exists(p) and (not needle or needle in open(p, encoding='utf8', errors='ignore').read()):
        return path
    return None


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
    have = deps(root)
    found = []
    for kind, files, pkgs, how in SIGNS:
        ev = [h for h in (file_hit(root, f) for f in files) if h] + sorted(p for p in pkgs if p.lower() in have)
        if ev:
            found.append({'kind': kind, 'evidence': ev, 'inspect': how})
    # supabase 가 잡히면 같은 근거의 일반 postgres 줄은 겹친다 — 뺀다
    if any(x['kind'] == 'supabase-postgres' for x in found):
        found = [x for x in found if not (x['kind'] == 'postgres' and set(x['evidence']) <= {'pg', 'postgres'})]
    mig = [d for d in ('supabase/migrations', 'prisma/migrations', 'migrations', 'drizzle', 'db/migrate') if os.path.isdir(os.path.join(root, d))]
    print(json.dumps({'root': root, 'databases': found, 'migration_dirs': mig}, ensure_ascii=False, indent=1))
    return 0 if found else 3


if __name__ == '__main__':
    sys.exit(main())
