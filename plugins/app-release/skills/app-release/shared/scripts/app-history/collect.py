#!/usr/bin/env python3
"""프로젝트의 «연혁 재료»를 저장소에서 기계적으로 긁어 모은다 — /app-history 스킬의 수집부.

사용:  python3 ~/.claude/scripts/app-history/collect.py <프로젝트 루트> [--since YYYY-MM-DD] [--out <요약.md>] [--json <재료.json>]

무엇을 보나(있는 것만 — 프로젝트마다 다르다):
  ① git      — 첫·마지막 커밋, 월별 커밋 수, 태그, 기능 커밋(feat·fix·perf·refactor) 전부
  ② 변경 이력 — CHANGELOG*.md 의 판(## 제목)과 그 아래 항목(- 줄)
  ③ 결정 기록 — DECISIONS.yaml(id·date·decision) · docs/adr/·docs/decisions/ 의 파일
  ④ 날짜 붙은 문서 — docs/ 아래 이름이 YYMMDD- 또는 YYYY-MM-DD 로 시작하는 파일(인터뷰·보고서·회의록)
  ⑤ 버전 파일 — app.json · package.json · build.gradle · Info.plist · pubspec.yaml 의 «값»
  ⑥ 이미 있는 연혁 — *RevisionHistory_v* · *연혁_v* 가 있으면 «판 올리기» 모드의 기준점

출력: --out 마크다운 요약(사람이 읽는 재료) · --json 구조화 재료(ledger.py 가 엑셀 상세 시트로 쓴다).
종료코드: 0 = 재료를 찾았다 · 3 = 아무것도 못 찾았다(「모름」 — 통과가 아니다. 저장소 밖 자료를 물어야 한다)
         · 1 = 루트가 없다 등 실패.
"""
import collections
import json
import os
import re
import subprocess
import sys

FEATURE_TYPES = {'feat': '추가', 'fix': '수정', 'perf': '보완', 'refactor': '보완', 'polish': '보완'}
SECTION_KIND = [(r'added|추가|새 기능', '추가'), (r'changed|변경|보완|개선', '보완'),
                (r'fixed|수정|고침', '수정'), (r'removed|제거|삭제', '제거')]
SKIP_SECTION = re.compile(r'notes|노트|출시 노트|release note|형식|format|남은', re.I)
SKIP_DIRS = {'node_modules', '.git', 'build', 'dist', '.next', 'Pods', '.expo', 'vendor', '__pycache__'}
DATE_DOC = re.compile(r'^(\d{6})-|^(\d{4}-\d{2}-\d{2})[-_]')


def git(root, *args):
    try:
        return subprocess.run(['git', '-C', root, *args], capture_output=True, text=True, check=True).stdout
    except Exception:
        return ''


def walk(root, max_depth=6):
    base = root.rstrip('/').count('/')
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith('.')]
        if d.count('/') - base >= max_depth:
            dirs[:] = []
        for f in files:
            yield os.path.join(d, f)


def parse_commit(subject):
    s = re.sub(r'^\d{4}-\d{2}-\d{2}:\s*', '', subject)
    m = re.match(r'(\w+)(?:\(([^)]*)\))?!?:\s*(.*)', s)
    typ, scope, text = (m.group(1).lower(), m.group(2) or '', m.group(3)) if m else ('', '', s)
    return typ, scope, text, sorted(set(re.findall(r'D-\d{3}', s)))


def parse_changelog(path):
    """## 제목 = 판(버전·날짜) · ### 제목 = 구분 · 맨 앞 «- » 줄 = 항목. 코드 블록·노트 절은 건너뛴다."""
    items, ver, date, kind, skip, fence = [], None, '', '', False, False
    for line in open(path, encoding='utf-8', errors='ignore'):
        if line.startswith('```'):
            fence = not fence
            continue
        if fence:
            continue
        if line.startswith('## '):
            h = line[3:].strip()
            vm = re.search(r'\b\d+\.\d+(?:\.\d+)?\b', h)
            ver = vm.group(0) if vm else h[:30]
            if re.match(r'(미배포|unreleased)', h, re.I):
                ver = '미배포' + (f'({vm.group(0)})' if vm else '')
            dm = re.search(r'\d{4}-\d{2}-\d{2}', h)
            date, kind, skip = (dm.group(0) if dm else ''), '', False
        elif line.startswith('### '):
            h = line[4:].strip()
            skip = bool(SKIP_SECTION.search(h))
            kind = next((k for p, k in SECTION_KIND if re.search(p, h, re.I)), '')
        elif ver and not skip and line.startswith('- '):
            text = line[2:].strip()
            commits = re.findall(r'\b[0-9a-f]{7,8}\b', text)
            kind2 = kind or next((k for p, k in SECTION_KIND if re.search(p, text[:12], re.I)), '추가')
            items.append({'version': ver, 'date': date, 'kind': kind2,
                          'text': re.sub(r'\s*·\s*\)', ')', re.sub(r'\s*\b[0-9a-f]{7,8}\b', '', text.replace('**', '').replace('`', ''))).strip(' ·'), 'commits': commits,
                          'decisions': sorted(set(re.findall(r'D-\d{3}', text)))})
    return items


def main():
    if len(sys.argv) < 2 or not os.path.isdir(sys.argv[1]):
        print(__doc__, file=sys.stderr)
        return 1
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    root, since, out, jout = os.path.abspath(sys.argv[1]), arg('--since'), arg('--out'), arg('--json')
    data = {'root': root, 'since': since, 'commits': [], 'changelog': [], 'decisions': [], 'docs': [], 'versions': []}
    L, found = [f'# 연혁 재료 — {os.path.basename(root)}', f'(수집: collect.py · 기준 {since + " 이후" if since else "전 기간"})\n'], 0

    # ① git
    log = git(root, 'log', '--reverse', '--date=short', '--format=%ad\t%h\t%s', *(['--since', since] if since else []))
    rows = [r.split('\t', 2) for r in log.splitlines() if r.count('\t') >= 2]
    L.append('## ① git')
    if rows:
        found += 1
        months = collections.Counter(r[0][:7] for r in rows)
        types = collections.Counter(parse_commit(r[2])[0] for r in rows)
        L.append(f'- 첫 커밋 {rows[0][0]} `{rows[0][1]}` {rows[0][2]}')
        L.append(f'- 마지막 커밋 {rows[-1][0]} `{rows[-1][1]}` {rows[-1][2]}')
        L.append(f'- 커밋 {len(rows)}건 · 월별 ' + ' · '.join(f'{m} {n}' for m, n in sorted(months.items())))
        L.append('- 종류 ' + ' · '.join(f'{t or "(형식 없음)"} {n}' for t, n in types.most_common(10)))
        for d, h, s in rows:
            typ, scope, text, decs = parse_commit(s)
            if typ in FEATURE_TYPES:
                data['commits'].append({'date': d, 'hash': h, 'type': typ, 'kind': FEATURE_TYPES[typ],
                                        'scope': scope, 'text': text, 'decisions': decs})
        L.append(f'- 기능 커밋(feat·fix·perf·refactor) {len(data["commits"])}건 → --json 에 전부')
        tags = git(root, 'tag', '--sort=creatordate', '--format=%(creatordate:short) %(refname:short)').strip()
        if tags:
            L.append('- 태그:\n' + '\n'.join(f'  - {t}' for t in tags.splitlines()[-40:]))
    else:
        L.append('- (git 이력 없음)')

    # ② 변경 이력
    L.append('\n## ② 변경 이력(CHANGELOG)')
    for p in [p for p in walk(root) if re.match(r'CHANGELOG.*\.md$', os.path.basename(p), re.I)]:
        items = parse_changelog(p)
        if since:
            items = [i for i in items if not i['date'] or i['date'] >= since]
        for i in items:
            i['file'] = os.path.relpath(p, root)
        data['changelog'] += items
        vers = list(dict.fromkeys((i['version'], i['date']) for i in items))
        if items:
            found += 1
        L.append(f'- `{os.path.relpath(p, root)}` — 판 {len(vers)}개 · 항목 {len(items)}건')
        L += [f'  - {v} ({d or "날짜 없음"})' for v, d in vers[:60]]
    if not data['changelog']:
        L.append('- (항목 없음)')

    # ③ 결정 기록
    L.append('\n## ③ 결정 기록')
    for p in walk(root):
        b = os.path.basename(p)
        if re.match(r'DECISIONS?\.ya?ml$', b, re.I):
            t = open(p, encoding='utf-8', errors='ignore').read()
            items = re.findall(r'-\s*id:\s*(\S+)\s*\n\s+date:\s*(\S+)\s*\n\s+(?:decision|title):\s*"?(.+?)"?\s*\n', t)
            items = [i for i in items if not since or i[1] >= since]
            data['decisions'] += [{'id': i, 'date': d[:10], 'text': re.sub(r'\*\*', '', s)} for i, d, s in items]
            found += 1
            L.append(f'- `{os.path.relpath(p, root)}` — 날짜 붙은 결정 {len(items)}건 (전체 id {len(re.findall(r"- *id:", t))}개)')
        elif re.search(r'/(adr|decisions?)/', p) and b.endswith('.md'):
            found += 1
            data['decisions'].append({'id': b, 'date': '', 'text': os.path.relpath(p, root)})
            L.append(f'- ADR `{os.path.relpath(p, root)}`')
    if not data['decisions']:
        L.append('- (없음)')

    # ④ 날짜 붙은 문서
    L.append('\n## ④ 날짜 붙은 문서(docs/ 의 YYMMDD- · YYYY-MM-DD)')
    for p in sorted(walk(os.path.join(root, 'docs'))):
        m = DATE_DOC.match(os.path.basename(p))
        if not m or p.endswith(('.html', '.meta.json', '.png', '.jpg', '.jpeg')):
            continue
        d = m.group(2) or f'20{m.group(1)[:2]}-{m.group(1)[2:4]}-{m.group(1)[4:6]}'
        if since and d < since:
            continue
        found += 1
        data['docs'].append({'date': d, 'path': os.path.relpath(p, root)})
        L.append(f'- {d} {os.path.relpath(p, root)}')
    if not data['docs']:
        L.append('- (없음)')

    # ⑤ 버전 파일
    L.append('\n## ⑤ 버전 파일(지금 값)')
    for p in walk(root, 4):
        b, rel, val = os.path.basename(p), os.path.relpath(p, root), ''
        try:
            if b == 'app.json':
                e = json.load(open(p)).get('expo', {})
                if e.get('version'):
                    val = f'version {e["version"]} · iOS {e.get("ios", {}).get("buildNumber")} · Android {e.get("android", {}).get("versionCode")}'
            elif b == 'package.json':
                v = json.load(open(p)).get('version')
                val = f'version {v}' if v and v != '0.0.0' else ''
            elif b in ('build.gradle', 'build.gradle.kts', 'pubspec.yaml', 'Info.plist'):
                t = open(p, errors='ignore').read()
                key = r'(version)' if b == 'pubspec.yaml' else r'(versionName|versionCode)'
                pairs = [] if b == 'Info.plist' else re.findall(key + r'\s*[:=]?\s*["\']?(\d[\w.+-]*)', t)
                pairs += re.findall(r'<key>(CFBundleShortVersionString|CFBundleVersion)</key>\s*<string>([^<]+)', t)
                val = ' · '.join(dict.fromkeys(f'{k} {v}' for k, v in pairs if not v.startswith('$')))[:160]
        except Exception:
            val = ''
        if val:
            data['versions'].append({'file': rel, 'value': val})
            L.append(f'- `{rel}` {val}')
    if data['versions']:
        found += 1
    else:
        L.append('- (없음)')

    # ⑥ 기존 연혁
    L.append('\n## ⑥ 이미 있는 연혁')
    olds = sorted(p for p in walk(root) if re.search(r'(RevisionHistory|연혁)_v[\d.]+_\w+\.(md|xlsx)$', os.path.basename(p)))
    L += [f'- {os.path.relpath(p, root)}' for p in olds] or ['- (없음 — 새로 만들기 모드)']
    data['previous'] = [os.path.relpath(p, root) for p in olds]

    L.append('\n## ⚠️ 이 수집기가 못 보는 것')
    L.append('- 저장소 밖 자료: 기획서·회의 메모·현장 녹음·사진·다른 저장소·스토어 콘솔 상태 — 사용자에게 묻는다')
    L.append('- 첫 커밋 «이전»의 일: 기획·협의는 대개 코드보다 먼저다')
    text = '\n'.join(L) + '\n'
    if jout:
        json.dump(data, open(jout, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if out:
        open(out, 'w', encoding='utf-8').write(text)
    if out or jout:
        print(f'재료 {found}건 · 기능 커밋 {len(data["commits"])} · 변경 이력 항목 {len(data["changelog"])} · 결정 {len(data["decisions"])}'
              + (f' → {out}' if out else '') + (f' · {jout}' if jout else ''))
    else:
        print(text)
    return 0 if found else 3


if __name__ == '__main__':
    sys.exit(main())
