#!/usr/bin/env python3
"""세션 노트 찾기 — 세션 노트(옵시디언 `3.Development/1.History`)를 읽는 모든 도구가 거치는 한 자리.

★ 왜 — 2026-11-19 사용자 지시: /session-summary 가 노트를 흡수·개명해도 노트를 읽는 도구(session-note·session-link·
  session-analysis·pjt-check·design apply·project-hubs)가 깨지지 않게, 이름이 바뀌어도 «따라 읽도록 강제»한다.
  도구마다 `grep "session: …"`·파일 이름을 직접 읽으면 흡수된 세션을 못 찾아 노트가 중복되거나 링크가 끊긴다.

노트 형식 v2(흡수를 견디는 형식) — 옛 형식(session: 하나·쌍 번호 없음)도 그대로 읽는다:
  머리말  session: <받는 노트 자신의 세션>   sessions: [<담은 세션 전부>]   absorbed: [<흡수해 지운 옛 이름>]   aliases: […]
  쌍마다  `### N. 제목` 다음 줄에 `<!-- q: <세션아이디 앞 8자리>-<그 세션 안 순번> -->`

  python3 note_index.py session <세션ID>          그 세션을 담은 노트 경로 (0 찾음 · 1 없음)
  python3 note_index.py known                      정리된 세션 아이디 전부
  python3 note_index.py resolve <노트이름>         _redirects.json 을 따라간 지금 이름 (0 · 1 모름)
  python3 note_index.py upgrade <노트.md>          v2 로 바꾼다(sessions: · 쌍 번호). 이미 v2 면 그대로
  python3 note_index.py redirect <옛이름> <새이름>  대응표에 적고 볼트·PROFILE·대기 파일의 링크를 고친다
  python3 note_index.py snapshot <파일.json>       흡수 전 상태(쌍 수·세션 목록)
  python3 note_index.py check [--before <파일>]    감시자 — 0 통과 · 1 실패 · 3 모름(볼트를 못 읽음)
  python3 note_index.py selftest
  python3 note_index.py where                      노트 폴더(1.History) 경로를 한 줄로 (0 있음 · 3 없음 — 처음이면 사용자에게 묻고 설정 파일에 적는다)
--root 는 `3.Development` 폴더(기본: 환경 변수 SESSION_NOTES_ROOT → ~/.config/claude-skills/session-notes.json → 맥이면 iCloud 옵시디언) · --links 는 대기 파일 폴더(기본 ~/.claude/session-links).
"""
import argparse, json, os, re, shutil, sys, tempfile

def _notes_root():
    """세션 노트의 3.Development 폴더 — 환경 변수 → ~/.config/claude-skills/session-notes.json 의 root → 운영체제별 기본 자리."""
    env = os.environ.get('SESSION_NOTES_ROOT') or os.environ.get('ANALYSIS_NOTE_ROOT')
    if env:
        return env
    try:
        return os.path.expanduser(json.load(open(os.path.expanduser('~/.config/claude-skills/session-notes.json')))['root'])
    except (OSError, ValueError, KeyError):
        pass
    if sys.platform == 'darwin':  # 맥: iCloud 의 옵시디언 볼트
        return os.path.expanduser('~/Library/Mobile Documents/iCloud~md~obsidian/Documents/3.Development')
    return os.path.expanduser('~/Notes/3.Development')  # 맥이 아니면: 설정 파일로 정하기 전의 자리(없으면 «모름»)


ROOT = _notes_root()
LINKS = os.environ.get('SESSION_LINKS_DIR') or os.path.expanduser('~/.claude/session-links')
NAME_RE = re.compile(r'^\d{4}-\d{2}-\d{2}_.+_.+\.md$')
LINK_RE = re.compile(r'\[\[([^\]|#]+)(#[^\]|]*)?(\|[^\]]*)?\]\]')
QID_RE = re.compile(r'<!-- q: ([0-9a-f]{8}-\d+) -->')
ASK_RE = re.compile(r'^\*\*질문\(요청\)\*\*', re.M)
SESSION_NOTE = re.compile(r'^\d{4}-\d{2}-\d{2}_')


def hist(root): return os.path.join(root, '1.History')
def vault(root): return os.path.dirname(os.path.abspath(root))
def redirects_path(root): return os.path.join(hist(root), '_redirects.json')


def head(text):
    m = re.match(r'---\n(.*?)\n---', text, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else []):
        k, _, v = line.partition(':')
        out[k.strip()] = v.strip()
    return out


def listval(v):
    return [x.strip().strip('"\'') for x in v.strip('[]').split(',') if x.strip()]


def notes(root):
    """1.History 바로 아래 노트 → {이름(확장자 없음): (경로, 본문)}"""
    d = hist(root)
    return {f[:-3]: (os.path.join(d, f), open(os.path.join(d, f), encoding='utf-8', errors='ignore').read())
            for f in sorted(os.listdir(d)) if f.endswith('.md')}


def sessions_of(text):
    h = head(text)
    s = listval(h.get('sessions', ''))
    if h.get('session') and h['session'] not in s:
        s.insert(0, h['session'])
    return s


def find_session(root, sid):
    hits = [p for _, (p, t) in notes(root).items() if sid in sessions_of(t)]
    return hits


def load_redirects(root):
    try:
        return json.load(open(redirects_path(root), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def resolve(root, name):
    r, seen = load_redirects(root), set()
    while name in r and name not in seen:
        seen.add(name); name = r[name]
    return name


def link_files(root, links):
    """링크를 고치고 검사할 파일: 볼트 전체 .md(.trash 제외) + PROFILE.yaml + 대기 파일."""
    out = []
    for d, ds, fs in os.walk(vault(root)):
        ds[:] = [x for x in ds if not x.startswith('.')]
        out += [os.path.join(d, f) for f in fs if f.endswith('.md')]
    prof = os.path.join(root, '2.Analysis', 'PROFILE.yaml')
    if os.path.exists(prof):
        out.append(prof)
    if os.path.isdir(links):
        out += [os.path.join(links, f) for f in os.listdir(links) if f.endswith('.md')]
    return out


def cmd_upgrade(a):
    p = a.path
    t = open(p, encoding='utf-8').read()
    s = sessions_of(t)
    if not s:
        print(f'모름 — session: 이 없는 노트: {p}'); return 3
    if 'sessions:' not in head(t):
        t = re.sub(r'^(session: .*)$', lambda m: m.group(1) + f'\nsessions: [{s[0]}]', t, count=1, flags=re.M)
    # 한 세션이 노트 둘로 나뉜 경우(실측 5곳)가 있어, 볼트에서 그 세션이 이미 쓴 가장 큰 번호 다음부터 매긴다
    used = [int(q.split('-')[1]) for k, (pp, tt) in notes(a.root).items() if os.path.abspath(pp) != os.path.abspath(p)
            for q in QID_RE.findall(tt) if q.startswith(s[0][:8] + '-')]
    lines, out, n = t.split('\n'), [], max(used, default=0)
    for i, line in enumerate(lines):
        out.append(line)
        if re.match(r'^###\s+\d+\.', line):
            nxt = lines[i + 1] if i + 1 < len(lines) else ''
            if QID_RE.search(nxt):
                n = max(n, int(QID_RE.search(nxt).group(1).split('-')[1])) if nxt.startswith(f'<!-- q: {s[0][:8]}') else n
                continue
            n += 1
            out.append(f'<!-- q: {s[0][:8]}-{n} -->')
    open(p, 'w', encoding='utf-8').write('\n'.join(out))
    print(f'v2: {os.path.basename(p)}'); return 0


def cmd_redirect(a):
    old, new = a.old.removesuffix('.md'), a.new.removesuffix('.md')
    r = load_redirects(a.root); r[old] = new
    for k, v in r.items():                      # 옛 대응이 old 를 가리켰으면 끝까지 당겨 놓는다
        if v == old:
            r[k] = new
    json.dump(r, open(redirects_path(a.root), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    changed = 0
    for f in link_files(a.root, a.links):
        t = open(f, encoding='utf-8', errors='ignore').read()
        def sub(m):
            target = m.group(1)
            if os.path.basename(target) != old:
                return m.group(0)
            return '[[' + target[:len(target) - len(old)] + new + (m.group(2) or '') + (m.group(3) or '') + ']]'
        t2 = LINK_RE.sub(sub, t)
        if t2 != t:
            open(f, 'w', encoding='utf-8').write(t2); changed += t2.count(new) - t.count(new)
    print(f'대응 {old} → {new} · 고친 링크 {changed}개'); return 0


def state(root, links):
    ns = notes(root)
    return {'pairs': {k: len(ASK_RE.findall(t)) for k, (_, t) in ns.items()},
            'sessions': {k: sessions_of(t) for k, (_, t) in ns.items()},
            'problems': problems(root, links, ns)}   # 기준선 — --before 검사는 여기 없던 문제만 실패로 센다


def cmd_snapshot(a):
    s = state(a.root, a.links)
    json.dump(s, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'노트 {len(s["pairs"])} · 쌍 {sum(s["pairs"].values())} · 기준선 문제 {len(s["problems"])}'); return 0


def cmd_check(a):
    try:
        ns = notes(a.root)
    except OSError as e:
        print(f'모름 — 볼트를 못 읽음: {e}'); return 3
    bad = problems(a.root, a.links, ns)
    if a.before:
        b = json.load(open(a.before, encoding='utf-8'))
        old = set(b.get('problems', []))
        kept = [x for x in bad if x in old]
        bad = [x for x in bad if x not in old]
        before, now = sum(b['pairs'].values()), sum(len(ASK_RE.findall(t)) for _, (_, t) in ns.items())
        if before != now:
            bad.append(f'질문 쌍 수가 달라짐: {before} → {now}')
        have = {s for _, (_, t) in ns.items() for s in sessions_of(t)}
        lost = {s for v in b['sessions'].values() for s in v} - have
        bad += [f'세션 {s[:8]} 을 찾을 수 없음' for s in sorted(lost)]
        if kept:
            print(f'  (기준선에 있던 문제 {len(kept)}건은 세지 않음)')
    for x in bad:
        print('  ✗', x)
    print(f'[note_index check] 노트 {len(ns)} · 문제 {len(bad)}')
    return 1 if bad else 0


def problems(root, links, ns):
    bad = []
    names = set()
    for d, ds, fs in os.walk(vault(root)):
        ds[:] = [x for x in ds if not x.startswith('.')]
        names |= {f[:-3] for f in fs if f.endswith('.md')}
    for f in link_files(root, links):
        for m in LINK_RE.finditer(open(f, encoding='utf-8', errors='ignore').read()):
            t = os.path.basename(m.group(1).strip())
            if SESSION_NOTE.match(t) and t not in names:
                bad.append(f'끊긴 링크 [[{t}]] ← {os.path.relpath(f, vault(root)) if f.startswith(vault(root)) else f}')
    owner = {}
    for k, (_, t) in ns.items():
        if not NAME_RE.match(k + '.md'):
            bad.append(f'이름 형식 밖: {k}.md')
        for s in sessions_of(t):
            if s in owner:
                bad.append(f'세션 {s[:8]} 이 두 노트에: {owner[s]} · {k}')
            owner[s] = k
        q = QID_RE.findall(t)
        for x in {x for x in q if q.count(x) > 1}:
            bad.append(f'쌍 번호 겹침 {x}: {k}')
    allq = [x for _, (_, t) in ns.items() for x in QID_RE.findall(t)]
    for x in {x for x in allq if allq.count(x) > 1}:
        bad.append(f'쌍 번호가 여러 노트에: {x}')
    return bad


def cmd_selftest(_):
    tmp = tempfile.mkdtemp()
    try:
        root = os.path.join(tmp, '3.Development'); h = hist(root); os.makedirs(h)
        links = os.path.join(tmp, 'links'); os.makedirs(links)
        os.makedirs(os.path.join(root, '2.Analysis'))
        def w(p, s): open(p, 'w', encoding='utf-8').write(s)
        w(os.path.join(h, '2026-01-01_A_큰주제.md'), '---\ndate: 2026-01-01\nproject: A\nsession: aaaaaaaa-1111\n---\n'
          '## 질문·결론\n\n### 1. 하나\n**질문(요청)** : 일\n**결론** : 했다\n\n## 관련\n- [[2026-01-05_A_작은주제]]\n')
        w(os.path.join(h, '2026-01-05_A_작은주제.md'), '---\ndate: 2026-01-05\nproject: A\nsession: bbbbbbbb-2222\n---\n'
          '## 질문·결론\n\n### 1. 둘\n**질문(요청)** : 일\n**결론** : 했다\n### 2. 셋\n**질문(요청)** : 일\n**결론** : 했다\n')
        w(os.path.join(root, '2.Analysis', 'PROFILE.yaml'), "evidence:\n- '[[2026-01-05_A_작은주제]]'\n")
        w(os.path.join(links, 'x.md'), '- [[3.Development/1.History/2026-01-05_A_작은주제|작은]]\n')
        ns = lambda **k: argparse.Namespace(root=root, links=links, **k)
        assert cmd_check(ns(before=None)) == 0
        assert find_session(root, 'bbbbbbbb-2222')[0].endswith('작은주제.md')
        snap = os.path.join(tmp, 's.json'); assert cmd_snapshot(ns(out=snap)) == 0
        big, small = os.path.join(h, '2026-01-01_A_큰주제.md'), os.path.join(h, '2026-01-05_A_작은주제.md')
        assert cmd_upgrade(ns(path=big)) == 0 and cmd_upgrade(ns(path=small)) == 0
        assert cmd_upgrade(ns(path=big)) == 0 and open(big).read().count('<!-- q:') == 1     # 두 번 돌려도 같다
        split = os.path.join(h, '2026-01-02_A_같은세션.md')                                  # 한 세션이 노트 둘로 나뉨
        w(split, '---\nsession: aaaaaaaa-1111\n---\n### 1. 넷\n**질문(요청)** : 일\n**결론** : 했다\n')
        assert cmd_upgrade(ns(path=split)) == 0 and '<!-- q: aaaaaaaa-2 -->' in open(split).read()
        os.remove(split)
        # 흡수: 작은 노트의 쌍과 세션을 큰 노트로 옮기고 원본을 지운다(session-summary 3·7단계를 흉내)
        t, s = open(big).read(), open(small).read()
        pairs = s.split('## 질문·결론', 1)[1].strip()
        t = t.replace('sessions: [aaaaaaaa-1111]', 'sessions: [aaaaaaaa-1111, bbbbbbbb-2222]\nabsorbed: ["2026-01-05_A_작은주제"]')
        t = t.replace('\n## 관련', '\n' + pairs + '\n\n## 관련')
        w(big, t)
        assert cmd_check(ns(before=snap)) == 1                         # 원본이 남아 세션이 두 노트에 → 실패
        os.remove(small)
        assert cmd_check(ns(before=snap)) == 1                         # 링크가 아직 옛 이름 → 실패
        assert cmd_redirect(ns(old='2026-01-05_A_작은주제', new='2026-01-01_A_큰주제')) == 0
        assert cmd_check(ns(before=snap)) == 0
        assert find_session(root, 'bbbbbbbb-2222')[0] == big                       # 흡수된 세션 → 받는 노트
        assert resolve(root, '2026-01-05_A_작은주제') == '2026-01-01_A_큰주제'
        assert '[[3.Development/1.History/2026-01-01_A_큰주제|작은]]' in open(os.path.join(links, 'x.md')).read()
        assert '[[2026-01-01_A_큰주제]]' in open(os.path.join(root, '2.Analysis', 'PROFILE.yaml')).read()
        t = open(big).read(); w(big, t.rsplit('### 2. 셋', 1)[0])        # 쌍 하나를 잃으면
        assert cmd_check(ns(before=snap)) == 1
        w(os.path.join(h, '잘못된이름.md'), '---\nsession: cccccccc\n---\n')
        assert cmd_check(ns(before=None)) == 1
        # 기준선에 있던 문제는 --before 검사에서 세지 않는다(이번 흡수와 무관한 옛 문제로 매번 멈추지 않게)
        snap2 = os.path.join(tmp, 's2.json'); assert cmd_snapshot(ns(out=snap2)) == 0
        assert cmd_check(ns(before=snap2)) == 0
        w(os.path.join(h, '또잘못된이름.md'), '---\nsession: dddddddd\n---\n')
        os.remove(os.path.join(h, '또잘못된이름.md'))
        w(os.path.join(h, '2026-02-01_A_새문제.md'), '---\nsession: aaaaaaaa-1111\n---\n')   # 새로 생긴 세션 중복
        assert cmd_check(ns(before=snap2)) == 1
    finally:
        shutil.rmtree(tmp)
    print('selftest 통과'); return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', default=ROOT); ap.add_argument('--links', default=LINKS)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('session').add_argument('sid'); sub.add_parser('known')
    sub.add_parser('resolve').add_argument('name'); sub.add_parser('upgrade').add_argument('path')
    sp = sub.add_parser('redirect'); sp.add_argument('old'); sp.add_argument('new')
    sub.add_parser('snapshot').add_argument('out')
    sub.add_parser('check').add_argument('--before'); sub.add_parser('selftest'); sub.add_parser('where')
    a = ap.parse_args()
    if a.cmd == 'where':
        print(hist(a.root)); sys.exit(0 if os.path.isdir(hist(a.root)) else 3)
    if a.cmd == 'session':
        hits = find_session(a.root, a.sid)
        print('\n'.join(hits)); sys.exit(0 if hits else 1)
    if a.cmd == 'known':
        print('\n'.join(sorted({s for _, (_, t) in notes(a.root).items() for s in sessions_of(t)}))); sys.exit(0)
    if a.cmd == 'resolve':
        n = resolve(a.root, a.name.removesuffix('.md')); print(n)
        sys.exit(0 if os.path.exists(os.path.join(hist(a.root), n + '.md')) else 1)
    sys.exit({'upgrade': cmd_upgrade, 'redirect': cmd_redirect, 'snapshot': cmd_snapshot,
              'check': cmd_check, 'selftest': cmd_selftest}[a.cmd](a))


if __name__ == '__main__':
    main()
