#!/usr/bin/env python3
"""검사 찾기 · 검사 장부 재점검.

  python3 inspection.py find <프로젝트 폴더> [--out 결과.json]
  python3 inspection.py recheck <장부.yaml> [--only I-03] [--out 결과.json]
  python3 inspection.py scope <기준 커밋> [--root 폴더]
  python3 inspection.py --selftest

find    흔한 자리(훅·스크립트·CI·예약·테스트·AI 훅·감시·공급망)를 훑어 검사 «후보»를 낸다.
        파일이 있다는 것만 본다. «실제로 도는가»는 사람이 실행 기록으로 확인한다(references/inventory.md).
        종료코드 0 · 프로젝트 폴더가 아니면 3(모름).
scope   기준 커밋 뒤로 바뀐 파일이 전부 «검사 자리»(테스트·훅·CI·검사 스크립트·문서)인지 본다. 이 스킬은 제품의
        기능·디자인을 건드리지 않는다. 제품 파일이 바뀌었으면 1, 가르지 못한 파일이 있으면 3, 전부 검사 자리면 0.
        커밋된 변경으로 판정하고, 커밋 안 된 변경은 따로 알린다(다른 세션의 작업일 수 있다).
recheck 장부 줄마다 유지 · 풀림 · 모름. 풀림이 있으면 1, 없고 모름이 있으면 3, 전부 유지면 0.
        check.cmd 는 장부가 있는 프로젝트 루트에서 돈다(0 유지 · 1 풀림 · 그 밖 모름). check.manual 은 언제나 모름.
"""
import argparse
import glob
import json
import os
import platform
import re
import subprocess
import sys

KEEP, BROKE, UNKNOWN, RETIRED = '유지', '풀림', '모름', '걷음'
CHECK_WORD = re.compile(r'lint|test|check|guard|verify|audit|typecheck|tsc|e2e|scan|contract', re.I)
CALLS = re.compile(r'(?:pnpm|npm|yarn|bun)\s+(?:run\s+|-r\s+|--filter\s+\S+\s+)*([\w:.-]+)|((?:scripts|tools)/[\w./-]+)|\b(gitleaks|lint-staged|eslint|prettier|tsc|pytest|ruff)\b')
MONITOR_DEPS = ('sentry', 'bugsnag', 'rollbar', 'datadog', 'newrelic', 'logrocket', 'crashlytics', 'posthog')
# JS·TS(.test/.spec) · Python·셸·C(test_*) · Kotlin·Java(*Test) · Swift(*Tests) · Go·Dart(*_test)
TEST_FILE = re.compile(r'(\.|_)(test|spec)\.[a-z]+$|^test_.*\.(py|sh|c|cc|cpp)$|Tests?\.(kt|java|swift)$')
# 패키지 스크립트가 없는 빌드 도구: 표지 파일 → 그 도구의 테스트 명령
BUILD_TOOLS = (('gradlew', './gradlew test (단위) · connectedAndroidTest (기기)'), ('platformio.ini', 'pio test'),
               ('pyproject.toml', 'pytest (설정이 있으면)'), ('Cargo.toml', 'cargo test'), ('go.mod', 'go test ./...'),
               ('pubspec.yaml', 'flutter test'), ('Package.swift', 'swift test'))
SKIP_DIRS = {'node_modules', '.git', '.next', 'dist', 'build', 'Pods', '.venv', 'venv', '__pycache__', '.turbo', 'temporary', 'tmp'}


def sh(cmd, cwd=None, timeout=120):
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, '시간 초과'


def read(path):
    try:
        return open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return ''


def walk(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            yield os.path.join(d, f)


def live_lines(text):
    """주석 줄을 뺀다 — 주석에 적힌 명령 이름은 부르는 것이 아니다(실측: 훅 주석의 'pnpm build' 가 호출처로 세어졌다)."""
    return '\n'.join(l for l in text.splitlines() if not l.lstrip().startswith('#'))


def find(root):
    root = os.path.abspath(root)
    out = []

    def add(place, name, file, note=''):
        out.append({'place': place, 'name': name, 'file': os.path.relpath(file, root) if file.startswith(root) else file,
                    'note': note, 'ran_evidence': UNKNOWN})

    # 1. 커밋·푸시 훅
    _, hooks_path = sh('git config core.hooksPath', cwd=root)
    # .husky/_ 는 husky 가 깔아 둔 껍데기라 검사가 아니다
    for d in {'.husky', '.git/hooks', hooks_path} - {'', '.husky/_'}:
        for f in sorted(glob.glob(os.path.join(root, d, '*'))):
            b = os.path.basename(f)
            if os.path.isfile(f) and not b.endswith('.sample') and not b.startswith('_') and '.' not in b:
                body = '\n'.join(l for l in read(f).splitlines() if not l.lstrip().startswith('#'))
                called = sorted({next(x for x in m if x) for m in CALLS.findall(body)} - {'run', 'exec', 'install'})
                add('훅', b, f, ('' if os.access(f, os.X_OK) or d == '.husky' else '실행 권한 없음 · ') +
                    f'부르는 것 {len(called)}종: ' + ', '.join(called)[:400])
    for f in ('lefthook.yml', '.pre-commit-config.yaml'):
        if os.path.exists(os.path.join(root, f)):
            add('훅', f, os.path.join(root, f))

    # 2·3. 스크립트(빌드에 붙은 검사 포함)
    pkgs = [p for p in walk(root) if os.path.basename(p) == 'package.json']
    deps = set()
    for p in pkgs:
        try:
            j = json.loads(read(p))
        except ValueError:
            continue
        deps |= set(j.get('dependencies') or {}) | set(j.get('devDependencies') or {})
        for k, v in (j.get('scripts') or {}).items():
            if CHECK_WORD.search(k) or (k == 'build' and CHECK_WORD.search(v)):
                add('스크립트', k, p, v[:160])
    mk = os.path.join(root, 'Makefile')
    for m in re.findall(r'^([A-Za-z0-9_-]+):', read(mk), re.M):
        if CHECK_WORD.search(m):
            add('스크립트', f'make {m}', mk)

    # 패키지 스크립트가 없는 프로젝트(안드로이드·펌웨어·파이썬 등)는 빌드 도구의 테스트 명령을 후보로 낸다
    hook_text = '\n'.join(read(os.path.join(root, o['file'])) for o in out if o['place'] == '훅')
    for marker, cmd in BUILD_TOOLS:
        hits = [p for p in walk(root) if os.path.basename(p) == marker][:3]
        for p in hits:
            tool = cmd.split()[0].lstrip('./')
            add('스크립트', cmd, p, '빌드 도구의 테스트 명령 · ' + ('훅이 부른다' if tool in hook_text else
                '훅에서 부르는 곳을 못 찾았다 — CI·예약이 부르는지 본다'))
    if glob.glob(os.path.join(root, '*.xcodeproj')) or glob.glob(os.path.join(root, '*/*.xcodeproj')):
        add('스크립트', 'xcodebuild test', '(Xcode 프로젝트)', '빌드 도구의 테스트 명령 · 부르는 곳은 사람이 확인')

    # 4. CI — 파일 · 켜짐 여부 · 마지막 실행을 한 줄에
    state, last = {}, {}
    rc, wf = sh('gh workflow list --all --json name,state,path', cwd=root, timeout=20)
    if rc == 0 and wf.startswith('['):
        state = {w['path']: (w['name'], w['state']) for w in json.loads(wf)}
        rc, runs = sh('gh run list --limit 40 --json workflowName,conclusion,createdAt,event', cwd=root, timeout=30)
        for r in json.loads(runs) if rc == 0 and runs.startswith('[') else []:
            last.setdefault(r['workflowName'], f"{r['createdAt'][:10]} {r['conclusion'] or '진행 중'} ({r['event']})")
    for f in sorted(glob.glob(os.path.join(root, '.github/workflows/*.y*ml'))) + \
            [x for x in (os.path.join(root, '.gitlab-ci.yml'),) if os.path.exists(x)]:
        t = read(f)
        on = ' '.join(sorted(set(re.findall(r'^\s{0,4}(push|pull_request|schedule|workflow_dispatch):', t, re.M))))
        name, st = state.get(os.path.relpath(f, root), (None, None))
        add('CI', os.path.basename(f), f, f'계기: {on or UNKNOWN}' + (f' · 상태: {st}' if st else ' · 상태: 모름(gh 없음)') +
            (' — 꺼져 있다' if st and st != 'active' else ''))
        if name in last:
            out[-1]['ran_evidence'] = last[name]

    # 5·6. 배포 플랫폼 · 예약 작업
    for f in ('vercel.json', 'netlify.toml'):
        p = os.path.join(root, f)
        if os.path.exists(p):
            t = read(p)
            paths = re.findall(r'"path"\s*:\s*"([^"]+)"\s*,\s*"schedule"\s*:\s*"([^"]+)"', t)
            build = re.search(r'"buildCommand"\s*:\s*"([^"]+)"', t)
            add('배포·예약', f, p, (f'빌드 명령: {build.group(1)} · ' if build else '') +
                ('예약: ' + ', '.join(f'{a} [{b}]' for a, b in paths) if paths else ''))
    crons = set()
    for p in glob.glob(os.path.join(root, 'supabase/migrations/*.sql')):
        crons |= set(re.findall(r"cron\.schedule\(\s*'([^']+)'", read(p)))
    if crons:
        add('예약', f'DB 예약 작업 {len(crons)}개(마이그레이션 기준 — 지금 켜져 있는지는 cron.job 을 본다)',
            os.path.join(root, 'supabase/migrations'), ', '.join(sorted(crons))[:300])
    mac = platform.system() == 'Darwin'  # launchd 는 macOS 에만 있다. Linux·Windows 는 아래 crontab 과 사람 확인
    for p in glob.glob(os.path.expanduser('~/Library/LaunchAgents/*.plist')) if mac else []:
        if root in read(p) or os.path.basename(root).lower() in os.path.basename(p).lower():
            label = os.path.basename(p)[:-6]
            rc, _ = sh(f'launchctl list {label}', timeout=10)
            _, pr = sh(f'launchctl print gui/{os.getuid()}/{label}', timeout=10)
            runs = re.search(r'\bruns = (\d+)', pr)
            add('예약', os.path.basename(p), p, 'macOS 예약(launchd) · ' + ('등록됨' if rc == 0 else '등록 안 됨')
                + (f' · 등록 뒤 스스로 돈 횟수 {runs.group(1)}' + (' — 아직 스스로 돈 적이 없다' if runs.group(1) == '0' else '') if runs else ''))
    rc, ct = sh('crontab -l', timeout=10)
    for line in ct.splitlines() if rc == 0 else []:
        if root in line and not line.lstrip().startswith('#'):
            add('예약', 'crontab', '(crontab)', line[:160])

    # 7. 테스트 파일 — 폴더별 개수
    counts = {}
    for p in walk(root):
        if TEST_FILE.search(os.path.basename(p)):
            d = os.path.relpath(os.path.dirname(p), root).split(os.sep)
            counts['/'.join(d[:3])] = counts.get('/'.join(d[:3]), 0) + 1
    for d, n in sorted(counts.items()):
        add('테스트', f'{d} ({n}개)', os.path.join(root, d), '어느 명령·단계가 부르는지 거꾸로 찾는다')

    # 8. AI 도구 훅
    ai_home = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude')
    ai_cfgs = glob.glob(os.path.join(root, '.claude/settings*.json'))  # 있으면 읽는다 — 다른 AI 도구면 빈 목록
    for p in ai_cfgs + [os.path.join(ai_home, 'settings.json')]:
        try:
            hooks = json.loads(read(p)).get('hooks') or {}
        except ValueError:
            continue
        n = sum(len(g.get('hooks') or []) for v in hooks.values() for g in v)
        if n:
            add('AI 훅', f'{n}개 ({", ".join(sorted(hooks))})', p)

    # 9·10. 운영 감시 · 공급망 — 없는 것도 적는다
    mon = sorted(d for d in deps if any(m in d.lower() for m in MONITOR_DEPS))
    add('운영 감시', '오류 수집 도구', '(의존성)', ', '.join(mon) if mon else '없음 — 의존성에 오류 수집 도구가 안 보인다')
    watch = sorted(set(re.findall(r'[\w/.-]*(?:health|watch|monitor|heartbeat)[\w/.-]*', ' '.join(o['note'] for o in out if o['place'] in ('배포·예약', '예약')))))
    if watch:
        add('운영 감시', '생존 감시로 보이는 예약', '(예약 이름)', ', '.join(watch)[:200] + ' — 무엇을 보고 누구에게 알리는지 본문을 읽는다')
    sup = [f for f in ('.github/dependabot.yml', 'renovate.json', '.gitleaks.toml', '.gitleaksignore')
           if os.path.exists(os.path.join(root, f))]
    hooked = any('gitleaks' in read(os.path.join(root, o['file'])) for o in out if o['place'] == '훅')
    add('공급망', '의존성 취약점·비밀값 검사', '(설정)',
        (', '.join(sup) or '설정 파일 없음') + (' · 비밀값 검사가 훅에 물려 있다' if hooked else ' · 훅에서 비밀값 검사를 못 찾았다'))

    # 선언 → 부르는 자리: 아무 자동 단계도 안 부르는 스크립트는 «손으로만» 도는 것이다
    auto = {}
    for o in out:
        if o['place'] in ('훅', 'CI', '배포·예약', '예약') and os.path.isfile(os.path.join(root, o['file'])):
            auto[o['file']] = live_lines(read(os.path.join(root, o['file'])))
    for sc in glob.glob(os.path.join(root, 'scripts/*.sh')):
        if any(os.path.relpath(sc, root) in t for t in auto.values()):
            auto[os.path.relpath(sc, root)] = live_lines(read(sc))                       # 자동 단계가 부르는 셸 스크립트 한 겹
    scripts = {o['name']: o['note'] for o in out if o['place'] == '스크립트' and o['file'] == 'package.json'}
    for o in out:
        if o['place'] != '스크립트' or o['file'] != 'package.json':
            continue
        pat = re.compile(r'(?:pnpm|npm|yarn|bun)\s+(?:run\s+)?' + re.escape(o['name']) + r'(?![\w:-])')
        off = {o2['file'] for o2 in out if o2['place'] == 'CI' and '꺼져 있다' in o2['note']}
        body = scripts.get(o['name'], '').split(' · ')[0].strip()
        direct = lambda t: len(body) >= 12 and not re.search(r'&&|\|\||;', body) and body in t
        who = sorted(f + ('(꺼짐)' if f in off else '') for f, t in auto.items() if pat.search(t) or direct(t)) + \
            sorted(f'스크립트 {k}' for k, v in scripts.items() if k != o['name'] and pat.search(v))
        o['called_by'] = who
        live = [w for w in who if not w.endswith('(꺼짐)')]
        o['note'] += ' · 부르는 곳: ' + (', '.join(who) or '없음') + \
            ('' if live else ' — 살아 있는 자동 단계가 없다. 손으로만 돈다(다른 스크립트를 거쳐 불리는지는 따라가 본다)')

    # 11·12 는 기계가 못 본다
    add('사람·외부', '손 점검 · 스토어 심사 · 외부 콘솔', '(사람이 확인)', 'references/inventory.md 11·12번 자리')
    return out


# 검사 자리: 고쳐도 제품의 기능·디자인이 달라지지 않는 곳
SAFE = re.compile(r"(^|/)(tests?|__tests__|e2e|spec|\.husky|\.githooks|\.github|scripts|tools|docs)/|"
                  r"(^|/)[^/]*(\.|_)(test|spec)\.[a-z]+$|Tests?\.(kt|java|swift)$|(^|/)test_[^/]*$|"
                  r"\.md$|(^|/)(lefthook\.yml|\.pre-commit-config\.yaml|\.gitleaks\.toml|\.gitleaksignore|\.gitlab-ci\.yml|Makefile)$|"
                  r"(^|/)(eslint|prettier|\.eslintrc|\.prettierrc)[^/]*$")
# 제품이 나가는 길·제품의 꼴을 정하는 설정: 기계가 못 가른다 → 모름(사람이 본다)
GRAY = re.compile(r"(^|/)(vercel\.(json|ts)|netlify\.toml|Dockerfile|tsconfig[^/]*\.json|next\.config\.[a-z]+|app\.json|"
                  r"[^/]*\.gradle(\.kts)?|Podfile|pyproject\.toml|Cargo\.toml|pubspec\.yaml)$")


SHIP_SCRIPTS = ('build', 'start', 'prepare', 'postinstall', 'preinstall')  # 제품이 나가는 길


def pkg_scripts_only(root, base, path):
    """package.json 에서 scripts 만 바뀌었는가(의존성·설정이 바뀌면 제품이 달라질 수 있다)."""
    rc, old = sh(f'git show {base}:"{path}"', cwd=root)
    try:
        a, b = json.loads(old) if rc == 0 else {}, json.loads(read(os.path.join(root, path)))
    except ValueError:
        return False
    sa, sb = a.pop('scripts', None) or {}, b.pop('scripts', None) or {}
    if a != b:
        return False
    return 'ship' if any(sa.get(k) != sb.get(k) for k in SHIP_SCRIPTS) else True


def classify(path, scripts_only=lambda p: False):
    if os.path.basename(path) == 'package.json':
        so = scripts_only(path)
        return UNKNOWN if so == 'ship' else '검사 자리' if so else '제품'
    if GRAY.search(path):
        return UNKNOWN
    return '검사 자리' if SAFE.search(path) else '제품'


def scope(root, base):
    """기준 커밋 뒤 «커밋된» 변경을 가른다. 커밋 안 된 변경은 따로 돌려준다(다른 세션의 작업일 수 있다)."""
    q = 'git -c core.quotepath=false'
    rc, done = sh(f'{q} diff --name-only {base} HEAD --', cwd=root)
    if rc != 0:
        return None
    _, loose = sh(f'{q} status --porcelain', cwd=root)
    so = lambda x: pkg_scripts_only(root, base, x)
    return [(p, classify(p, so)) for p in sorted(set(done.splitlines()))], \
        [(l[2:].strip(), classify(l[2:].strip(), so)) for l in loose.splitlines() if l[2:].strip()]


def judge(entry, root):
    c = entry.get('check') or {}
    if 'cmd' in c:
        rc, o = sh(c['cmd'], cwd=root)
        return (KEEP, '') if rc == 0 else (BROKE, o[-200:] or 'exit 1') if rc == 1 else (UNKNOWN, f'종료코드 {rc}: {o[-200:]}')
    if 'manual' in c:
        return UNKNOWN, f"손 확인: {c['manual']}"
    return UNKNOWN, 'check 가 없다'


def recheck(entries, root, only=None):
    res = []
    for e in entries:
        if only and e.get('id') != only:
            continue
        v, note = (RETIRED, e.get('retired_why', '')) if e.get('status') == 'retired' else judge(e, root)
        res.append({'id': e.get('id'), 'title': e.get('title', ''), 'verdict': v, 'note': note})
    return res


def exit_code(res):
    vs = [r['verdict'] for r in res]
    return 1 if BROKE in vs else 3 if UNKNOWN in vs or not vs else 0


def selftest():
    es = [{'id': 'a', 'check': {'cmd': 'true'}}, {'id': 'b', 'check': {'cmd': 'false'}},
          {'id': 'c', 'check': {'manual': 'x'}}, {'id': 'd', 'check': {'cmd': 'exit 7'}},
          {'id': 'e', 'status': 'retired', 'check': {'cmd': 'false'}}, {'id': 'f'}]
    got = [r['verdict'] for r in recheck(es, '.')]
    assert got == [KEEP, BROKE, UNKNOWN, UNKNOWN, RETIRED, UNKNOWN], got
    assert exit_code(recheck(es[:1], '.')) == 0 and exit_code(recheck(es[:2], '.')) == 1
    assert exit_code(recheck(es[2:3], '.')) == 3 and exit_code([]) == 3      # 빈 장부는 통과가 아니다
    assert exit_code(recheck(es[4:5], '.')) == 0
    import tempfile
    with tempfile.TemporaryDirectory() as d:                                  # 빈 폴더에서도 죽지 않는다
        places = {o['place'] for o in find(d)}
        assert {'운영 감시', '공급망', '사람·외부'} <= places, places
        os.makedirs(os.path.join(d, '.husky'))
        open(os.path.join(d, '.husky', 'pre-commit'), 'w').write('gitleaks protect\n')
        open(os.path.join(d, 'package.json'), 'w').write('{"scripts":{"lint":"eslint .","dev":"next dev"}}')
        got = find(d)
        assert any(o['place'] == '훅' and o['name'] == 'pre-commit' for o in got)
        assert [o['name'] for o in got if o['place'] == '스크립트'] == ['lint']
        assert '손으로만 돈다' in got[[o['name'] for o in got].index('lint')]['note']
        open(os.path.join(d, '.husky', 'pre-commit'), 'w').write('gitleaks protect\npnpm run lint\n# pnpm run nope\n')
        got = find(d)
        assert next(o for o in got if o['name'] == 'lint')['called_by'] == ['.husky/pre-commit']
        assert 'gitleaks' in next(o for o in got if o['place'] == '훅')['note'] and 'nope' not in next(o for o in got if o['place'] == '훅')['note']
        assert '물려 있다' in next(o['note'] for o in got if o['place'] == '공급망')
    for name, want in (('AimLogicTest.kt', 1), ('test_update.sh', 1), ('AppTests.swift', 1), ('x_test.go', 1),
                       ('a.test.mjs', 1), ('Contest.tsx', 0), ('latest.json', 0), ('TestFlight.md', 0)):
        assert bool(TEST_FILE.search(name)) == bool(want), name
    with tempfile.TemporaryDirectory() as d:                                  # 패키지 스크립트가 없는 프로젝트
        os.makedirs(os.path.join(d, 'app/src/test'))
        open(os.path.join(d, 'gradlew'), 'w').write('')
        open(os.path.join(d, 'app/src/test/AimLogicTest.kt'), 'w').write('')
        got = find(d)
        assert any(o['place'] == '스크립트' and 'gradlew test' in o['name'] for o in got)
        assert any(o['place'] == '테스트' and '(1개)' in o['name'] for o in got)
    for path, want in (('tests/contract/a.test.mjs', '검사 자리'), ('.husky/pre-push', '검사 자리'), ('scripts/run.mjs', '검사 자리'),
                       ('docs/reports/x.yaml', '검사 자리'), ('CLAUDE.md', '검사 자리'), ('app/src/test/AimTest.kt', '검사 자리'),
                       ('apps/web/app/page.tsx', '제품'), ('packages/tokens/theme.css', '제품'), ('supabase/migrations/1.sql', '제품'),
                       ('src/latest.ts', '제품'), ('vercel.json', UNKNOWN), ('apps/app/app.json', UNKNOWN), ('eslint.config.mjs', '검사 자리')):
        assert classify(path) == want, (path, classify(path))
    with tempfile.TemporaryDirectory() as d:                                  # 실제 저장소에서: 제품 파일을 커밋하면 잡는가
        g = lambda c: sh(f'git -c user.name=t -c user.email=t@t -c commit.gpgsign=false {c}', cwd=d)
        g('init -q'); open(os.path.join(d, 'package.json'), 'w').write('{"scripts":{"a":"1"},"dependencies":{}}')
        g('add -A'); g('commit -qm base --no-verify'); base = g('rev-parse HEAD')[1]
        os.makedirs(os.path.join(d, 'tests')); open(os.path.join(d, 'tests/a.test.mjs'), 'w').write('x')
        open(os.path.join(d, 'package.json'), 'w').write('{"scripts":{"a":"2"},"dependencies":{}}')
        g('add -A'); g('commit -qm checks --no-verify')
        assert {k for _, k in scope(d, base)[0]} == {'검사 자리'}, scope(d, base)
        open(os.path.join(d, 'page.tsx'), 'w').write('x'); g('add -A'); g('commit -qm product --no-verify')
        assert ('page.tsx', '제품') in scope(d, base)[0]
        open(os.path.join(d, 'package.json'), 'w').write('{"scripts":{"a":"2"},"dependencies":{"x":"1"}}')
        g('add -A'); g('commit -qm dep --no-verify')
        assert ('package.json', '제품') in scope(d, base)[0], '의존성이 바뀌면 제품이다'
        assert scope(d, 'no-such-commit') is None
    assert classify('package.json', lambda p: True) == '검사 자리' and classify('package.json', lambda p: False) == '제품'
    assert classify('package.json', lambda p: 'ship') == UNKNOWN            # build·start 가 바뀌면 사람이 본다
    assert 'pnpm build' not in live_lines('# 루트 pnpm build 에만\npnpm run lint')  # 주석은 부르는 것이 아니다
    print('selftest 통과')
    return 0


def main():
    if '--selftest' in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    f = sub.add_parser('find'); f.add_argument('root'); f.add_argument('--out', default='')
    sc = sub.add_parser('scope'); sc.add_argument('base'); sc.add_argument('--root', default='.')
    r = sub.add_parser('recheck'); r.add_argument('ledger'); r.add_argument('--only', default=''); r.add_argument('--out', default='')
    r.add_argument('--dry', action='store_true', help='실행하지 않고 장부의 검사 명령만 보여 준다')
    a = ap.parse_args()

    if a.mode == 'scope':
        got = scope(a.root, a.base)
        if got is None:
            print(f'기준 커밋을 못 읽었다: {a.base}', file=sys.stderr)
            return 3
        changed, loose = got
        for kind in ('제품', UNKNOWN, '검사 자리'):
            hit = [p for p, k in changed if k == kind]
            if hit:
                print(f'[{kind}] {len(hit)}개' + ''.join(f'\n  {p}' for p in hit))
        risky = [p for p, k in loose if k != '검사 자리']
        if loose:
            print(f'[커밋 안 됨] {len(loose)}개 — 판정에 넣지 않았다. 이번 실행이 만든 것이면 커밋하거나 되돌린다'
                  + (f' · 그중 제품·설정 {len(risky)}개: ' + ', '.join(risky[:5]) if risky else ''))
        kinds = {k for _, k in changed}
        print('제품 파일이 바뀌었다 — 이 스킬은 기능·디자인을 건드리지 않는다. 되돌린다'
              if '제품' in kinds else '가르지 못한 설정 파일이 있다 — 무엇이 달라지는지 사람이 본다' if UNKNOWN in kinds
              else '커밋된 변경은 전부 검사 자리다' if changed else '기준 커밋 뒤로 커밋된 변경이 없다')
        return 1 if '제품' in kinds else 3 if UNKNOWN in kinds else 0
    if a.mode == 'find':
        if not os.path.isdir(a.root):
            print(f'폴더가 아니다: {a.root}', file=sys.stderr)
            return 3
        res = find(a.root)
        place = None
        for o in res:
            if o['place'] != place:
                place = o['place']
                print(f'\n[{place}]')
            print(f"  {o['name']}  ← {o['file']}" + (f"  · {o['note']}" if o['note'] else '') +
                  (f"  · 마지막 실행: {o['ran_evidence']}" if o['ran_evidence'] != UNKNOWN else ''))
            n = sum(o['ran_evidence'] == UNKNOWN for o in res)
        print(f'\n후보 {len(res)}건 · 그중 «마지막으로 돈 증거: 모름» {n}건 — 실행 기록으로 채운다.')
    else:
        try:
            import yaml
            doc = yaml.safe_load(open(a.ledger, encoding='utf-8')) or {}
        except Exception as e:  # 장부를 못 읽으면 통과가 아니라 모름
            print(f'장부를 못 읽었다: {e}', file=sys.stderr)
            return 3
        entries = doc.get('entries') or []
        ids = [e.get('id') for e in entries]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            print(f'번호가 겹친다: {", ".join(map(str, dup))}', file=sys.stderr)
            return 3
        if a.dry:  # 장부의 명령은 남이 적은 것일 수 있다 — 돌리기 전에 읽는다
            for e in entries:
                c = e.get('check') or {}
                print(f"{e.get('id')} {e.get('title', '')}\n  " + (c.get('cmd') or f"(손 확인) {c.get('manual', '없음')}"))
            return 0
        # 장부는 <루트>/docs/reports/ 에 있다 — check.cmd 는 git 루트(없으면 장부 폴더)에서 돈다
        here = os.path.dirname(os.path.abspath(a.ledger))
        rc, top = sh('git rev-parse --show-toplevel', cwd=here)
        res = recheck(entries, top if rc == 0 else here, a.only or None)
        for x in res:
            print(f"[{x['verdict']}] {x['id']} {x['title']}" + (f" — {x['note']}" if x['note'] else ''))
        print(' · '.join(f"{k} {sum(x['verdict'] == k for x in res)}" for k in (KEEP, BROKE, UNKNOWN, RETIRED)))
    if a.out:
        json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if a.mode == 'find' else exit_code(res)


if __name__ == '__main__':
    sys.exit(main())
