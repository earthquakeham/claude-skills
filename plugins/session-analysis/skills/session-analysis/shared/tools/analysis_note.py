#!/usr/bin/env python3
"""analysis_note — 옵시디언 세션 노트에서 **사용자의 요청 원문**을 뽑아 세고, 성향 원장의 숫자를 검증한다.

★ 왜 있나 — `/session-analysis` 스킬의 «기계 층»이다. 원칙의 해석은 Claude 가 하지만,
  「몇 번 · 언제 · 어느 프로젝트에서」는 **사람도 Claude 도 손으로 적지 않는다.** 손으로 적은 횟수는
  짐작이 되고, 짐작이 원장에 쌓이면 이후 브리핑·검토가 전부 그 짐작을 잣대로 돈다.
  그래서 원칙마다 `pattern`(정규식)을 두고, 숫자·근거 링크는 이 도구가 다시 세어 채운다(`recount`).

★ 무엇을 읽나 — `3.Development/1.History/*.md`(`/session-note` 산출물)의 머리(project·tags·updated)와
  `**질문(요청)** :` 칸(다음 `**결론**` 앞까지 · 여러 줄 허용). 원문 대화 기록(`~/.claude/projects`)은 읽지 않는다(사용자 결정 2026-11-17).

종료코드 — 0 통과 · 1 어긋남(verify) · 3 **모름**(노트 0건 · 형식이 깨진 노트 · 원장 없음 — 통과로 섞지 않는다).

사용 —
  python3 analysis_note.py extract                 노트 → 캐시(_cache/requests.jsonl) · 형식 깨진 노트를 알린다
  python3 analysis_note.py stats                   프로젝트·달·꼬리표별 요청 수
  python3 analysis_note.py pending [--json]        마지막 분석(mark) 뒤 새로 생기거나 고쳐진 노트
  python3 analysis_note.py mark                    지금 노트 전부를 «분석함»으로 적는다
  python3 analysis_note.py find <정규식> [--project P] [--limit N] [--json]   요청 원문에서 센다
  python3 analysis_note.py recount                 원장(PROFILE.yaml)의 횟수·날짜·프로젝트·근거를 다시 센다
  python3 analysis_note.py verify                  원장 검사 — 필수 칸 · 정규식 · 숫자가 지금 센 값과 같은가
  python3 analysis_note.py show [--area A] [--status S]   원장 원칙을 골라 본다(brief 모드의 입력)
  python3 analysis_note.py selftest
경로는 환경변수 ANALYSIS_NOTE_ROOT(= `3.Development` 폴더)로 바꿀 수 있다.
"""
import argparse, json, os, re, sys, tempfile, shutil
from collections import Counter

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
AREAS = ('design', 'security', 'db', 'usability', 'process', 'docs', 'release', 'claude')
STATUSES = ('candidate', 'confirmed', 'guarded', 'rejected', 'unsure', 'retired')
REQUIRED = ('id', 'text', 'area', 'pattern', 'status')
EVIDENCE_MAX = 5


def paths(root=None):
    r = root or ROOT
    a = os.path.join(r, '2.Analysis')
    return {'notes': os.path.join(r, '1.History'), 'analysis': a, 'cache': os.path.join(a, '_cache', 'requests.jsonl'),
            'state': os.path.join(a, '_cache', 'state.json'), 'profile': os.path.join(a, 'PROFILE.yaml')}


def parse_note(path):
    """노트 한 편 → (머리, 요청 목록). 요청이 0개면 형식이 깨진 것이다."""
    text = open(path, encoding='utf-8', errors='ignore').read()
    head = {}
    m = re.match(r'---\n(.*?)\n---', text, re.S)
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(':')
            head[k.strip()] = v.strip()
    tags = [t.strip() for t in head.get('tags', '').strip('[]').split(',') if t.strip()]
    stem = os.path.splitext(os.path.basename(path))[0]
    reqs, title, buf, on, n, qid = [], '', [], False, 0, None
    for line in text.splitlines():
        h = re.match(r'^###\s+(.*)', line)
        if h:
            title, qid = h.group(1).strip(), None
            continue
        m = re.match(r'^<!-- q: ([0-9a-f]{8}-\d+) -->', line)   # 노트 형식 v2 — 흡수로 옮겨도 안 바뀌는 쌍 번호(note_index.py)
        if m:
            qid = m.group(1)
            continue
        q = re.match(r'^\*\*질문\(요청\)\*\*\s*:?\s*(.*)', line)
        if q:
            on, buf = True, [q.group(1)]
            continue
        if on and line.startswith('**결론**'):
            n += 1
            reqs.append({'id': qid or f'{stem}#{n}', 'note': stem, 'date': head.get('date', stem[:10]),
                         'updated': head.get('updated', head.get('date', '')), 'project': head.get('project', ''),
                         'tags': tags, 'title': title, 'ask': ' '.join(x.strip() for x in buf if x.strip())})
            on = False
            continue
        if on:
            buf.append(line)
    return head, reqs


def load_all(root=None):
    p = paths(root)
    if not os.path.isdir(p['notes']):
        return [], [], {}
    rows, broken, updated = [], [], {}
    for f in sorted(os.listdir(p['notes'])):
        if not f.endswith('.md'):
            continue
        head, reqs = parse_note(os.path.join(p['notes'], f))
        stem = f[:-3]
        updated[stem] = head.get('updated', head.get('date', ''))
        (rows.extend(reqs) if reqs else broken.append(stem))
    return rows, broken, updated


def cmd_extract(a):
    rows, broken, _ = load_all(a.root)
    if not rows:
        print('모름 — 읽을 노트·요청이 0건이다'); return 3
    p = paths(a.root)
    os.makedirs(os.path.dirname(p['cache']), exist_ok=True)
    with open(p['cache'], 'w', encoding='utf-8') as fp:
        for r in rows:
            fp.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(f'노트 {len({r["note"] for r in rows})} · 요청 {len(rows)} · 프로젝트 {len({r["project"] for r in rows})} → {p["cache"]}')
    if broken:
        print(f'⚠ 요청 칸을 못 읽은 노트 {len(broken)}편(모름): ' + ', '.join(broken[:10]))
        return 3
    return 0


def cmd_stats(a):
    rows, _, _ = load_all(a.root)
    if not rows:
        return 3
    for name, key in (('프로젝트', lambda r: [r['project']]), ('달', lambda r: [r['date'][:7]]),
                      ('꼬리표', lambda r: [t for t in r['tags'] if t.startswith(('area/', 'task/'))])):
        c = Counter(k for r in rows for k in key(r))
        print(f'## {name}'); [print(f'  {v:5d}  {k}') for k, v in c.most_common(30)]
    return 0


def read_state(root):
    try:
        return json.load(open(paths(root)['state'], encoding='utf-8'))
    except Exception:
        return {}


def cmd_pending(a):
    _, _, updated = load_all(a.root)
    if not updated:
        return 3
    done = read_state(a.root).get('analyzed', {})
    todo = sorted(s for s, u in updated.items() if done.get(s) != u)
    if a.json:
        print(json.dumps(todo, ensure_ascii=False))
    else:
        print(f'분석할 노트 {len(todo)} / 전체 {len(updated)}' + (' (첫 분석)' if not done else ''))
        [print('  ' + s) for s in todo[:50]]
    return 0


def cmd_mark(a):
    _, _, updated = load_all(a.root)
    if not updated:
        return 3
    p = paths(a.root)
    os.makedirs(os.path.dirname(p['state']), exist_ok=True)
    json.dump({'analyzed': updated}, open(p['state'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'분석함으로 적었다 — 노트 {len(updated)}편')
    return 0


def match(rows, pattern, project=None):
    rx = re.compile(pattern)
    return [r for r in rows if rx.search(r['ask']) and (not project or r['project'] == project)]


def summary(hits):
    """원장에 쓰는 셈 — 손으로 적지 않는 칸 전부. 근거는 최근 노트부터."""
    notes = sorted({h['note'] for h in hits}, reverse=True)
    return {'count': len(hits), 'notes': len(notes), 'projects': sorted({h['project'] for h in hits}),
            'first': min((h['date'] for h in hits), default=None), 'last': max((h['date'] for h in hits), default=None),
            'evidence': [f'[[{n}]]' for n in notes[:EVIDENCE_MAX]]}


def cmd_find(a):
    rows, _, _ = load_all(a.root)
    if not rows:
        return 3
    try:
        hits = match(rows, a.pattern, a.project)
    except re.error as e:
        print(f'정규식 오류: {e}'); return 1
    s = summary(hits)
    if a.json:
        print(json.dumps({**s, 'hits': hits[:a.limit]}, ensure_ascii=False, indent=1)); return 0
    print(f'{s["count"]}건 · 노트 {s["notes"]} · 프로젝트 {len(s["projects"])} · {s["first"]} ~ {s["last"]}')
    for h in sorted(hits, key=lambda h: h['date'], reverse=True)[:a.limit]:
        print(f'  {h["date"]} [{h["project"]}] {h["ask"][:110]}  ([[{h["note"]}]])')
    return 0


def load_profile(root):
    import yaml
    p = paths(root)['profile']
    if not os.path.exists(p):
        return None
    return yaml.safe_load(open(p, encoding='utf-8')) or {}


def save_profile(root, prof):
    import yaml
    with open(paths(root)['profile'], 'w', encoding='utf-8') as fp:
        yaml.safe_dump(prof, fp, allow_unicode=True, sort_keys=False, width=1000)


def cmd_recount(a):
    prof = load_profile(a.root)
    if prof is None:
        print('모름 — PROFILE.yaml 이 없다'); return 3
    rows, _, _ = load_all(a.root)
    bad = 0
    for pr in prof.get('principles') or []:
        try:
            pr.update(summary(match(rows, pr['pattern'], pr.get('project'))))
        except (KeyError, re.error) as e:
            print(f'  ✗ {pr.get("id")}: 정규식을 못 쓴다 — {e}'); bad += 1
    prof.setdefault('meta', {}).update({'notes_total': len({r['note'] for r in rows}), 'requests_total': len(rows)})
    save_profile(a.root, prof)
    print(f'다시 셌다 — 원칙 {len(prof.get("principles") or [])}개')
    return 1 if bad else 0


def cmd_verify(a):
    prof = load_profile(a.root)
    if prof is None:
        print('모름 — PROFILE.yaml 이 없다'); return 3
    rows, _, _ = load_all(a.root)
    if not rows:
        return 3
    errs, ids = [], set()
    for pr in prof.get('principles') or []:
        pid = pr.get('id', '?')
        errs += [f'{pid}: «{k}» 칸이 없다' for k in REQUIRED if not pr.get(k)]
        if pid in ids:
            errs.append(f'{pid}: 같은 번호가 둘이다')
        ids.add(pid)
        if pr.get('area') not in AREAS:
            errs.append(f'{pid}: 분야 «{pr.get("area")}» 는 목록({"·".join(AREAS)})에 없다')
        if pr.get('status') not in STATUSES:
            errs.append(f'{pid}: 상태 «{pr.get("status")}» 는 목록에 없다')
        if pr.get('status') in ('confirmed', 'guarded', 'rejected', 'retired') and not pr.get('answers'):
            errs.append(f'{pid}: «{pr["status"]}» 인데 사용자 답 기록(answers)이 없다 — 확정은 승인으로만 한다')
        if pr.get('status') == 'guarded' and not pr.get('guard'):
            errs.append(f'{pid}: «가드됨» 인데 무엇이 지키는지(guard)가 없다')
        try:
            s = summary(match(rows, pr.get('pattern', '(?!)'), pr.get('project')))
        except re.error as e:
            errs.append(f'{pid}: 정규식 오류 — {e}'); continue
        if pr.get('count') != s['count']:
            errs.append(f'{pid}: 적힌 횟수 {pr.get("count")} ≠ 지금 센 값 {s["count"]} — recount 를 돌린다')
        if s['count'] == 0 and pr.get('status') != 'retired':
            errs.append(f'{pid}: 정규식이 요청을 하나도 못 잡는다 — 근거 없는 원칙이다')
    for e in errs:
        print('  ✗ ' + e)
    print(f'원장 검사 — 원칙 {len(ids)}개 · 어긋남 {len(errs)}')
    return 1 if errs else 0


def cmd_show(a):
    prof = load_profile(a.root)
    if prof is None:
        print('모름 — PROFILE.yaml 이 없다'); return 3
    for pr in prof.get('principles') or []:
        if a.area and pr.get('area') not in a.area:
            continue
        if a.status and pr.get('status') not in a.status:
            continue
        print(f'{pr["id"]} [{pr["area"]}·{pr["status"]}] {pr["text"]} — {pr.get("count")}회 · '
              f'{pr.get("last")} · {" ".join(pr.get("evidence") or [])}')
    return 0


def cmd_selftest(_):
    tmp = tempfile.mkdtemp()
    try:
        notes = os.path.join(tmp, '1.History'); os.makedirs(notes)
        open(os.path.join(notes, '2026-01-01_A_x.md'), 'w').write(
            '---\ndate: 2026-01-01\nupdated: 2026-01-02\nproject: A\ntags: [area/design, task/fix]\n---\n'
            '### 1. 하나\n**질문(요청)** : 버튼을 통일하라\n**결론** : 했다\n'
            '### 2. 둘\n**질문(요청)** : 여러 줄\n이어서 통일 요청\n**결론** : 했다\n')
        open(os.path.join(notes, '2026-02-01_B_y.md'), 'w').write(
            '---\ndate: 2026-02-01\nproject: B\ntags: []\n---\n### 1. 셋\n**질문(요청)** : 설명 글 빼라\n**결론** : 했다\n')
        open(os.path.join(notes, '2026-03-01_C_z.md'), 'w').write('---\ndate: 2026-03-01\n---\n본문만\n')
        open(os.path.join(notes, '2026-04-01_D_v2.md'), 'w').write(
            '---\ndate: 2026-04-01\nproject: D\nsession: dddddddd-1\nsessions: [dddddddd-1, eeeeeeee-2]\n---\n'
            '### 1. 넷\n<!-- q: eeeeeeee-3 -->\n**질문(요청)** : 흡수된 요청\n**결론** : 했다\n')
        rows, broken, upd = load_all(tmp)
        assert [r['id'] for r in rows if r['note'] == '2026-04-01_D_v2'] == ['eeeeeeee-3']   # v2 쌍 번호를 쓴다
        rows = [r for r in rows if r['note'] != '2026-04-01_D_v2']
        assert len(rows) == 3 and broken == ['2026-03-01_C_z'], (len(rows), broken)
        os.remove(os.path.join(notes, '2026-04-01_D_v2.md'))
        assert rows[1]['ask'] == '여러 줄 이어서 통일 요청', rows[1]['ask']
        assert upd['2026-01-01_A_x'] == '2026-01-02'
        s = summary(match(rows, '통일'))
        assert s['count'] == 2 and s['projects'] == ['A'] and s['evidence'] == ['[[2026-01-01_A_x]]'], s
        ns = argparse.Namespace(root=tmp, json=False)
        assert cmd_verify(ns) == 3 and cmd_extract(ns) == 3          # 원장 없음 · 깨진 노트 → 모름
        os.makedirs(os.path.join(tmp, '2.Analysis'), exist_ok=True)
        save_profile(tmp, {'principles': [{'id': 'P-001', 'text': '통일', 'area': 'design', 'pattern': '통일',
                                           'status': 'candidate', 'count': 9}]})
        assert cmd_verify(ns) == 1                                     # 손으로 적은 9 ≠ 2
        assert cmd_recount(ns) == 0 and cmd_verify(ns) == 0
        prof = load_profile(tmp); prof['principles'][0]['status'] = 'confirmed'; save_profile(tmp, prof)
        assert cmd_verify(ns) == 1                                     # 답 기록 없이 확정 → 막힌다
        assert cmd_mark(ns) == 0 and read_state(tmp)['analyzed']['2026-01-01_A_x'] == '2026-01-02'
    finally:
        shutil.rmtree(tmp)
    print('selftest 통과'); return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', default=None, help='3.Development 폴더(기본: SESSION_NOTES_ROOT → 설정 파일 → 맥이면 iCloud 옵시디언)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for n in ('extract', 'stats', 'mark', 'recount', 'verify', 'selftest'):
        sub.add_parser(n)
    sp = sub.add_parser('pending'); sp.add_argument('--json', action='store_true')
    sp = sub.add_parser('find'); sp.add_argument('pattern'); sp.add_argument('--project')
    sp.add_argument('--limit', type=int, default=10); sp.add_argument('--json', action='store_true')
    sp = sub.add_parser('show'); sp.add_argument('--area', nargs='*'); sp.add_argument('--status', nargs='*')
    a = ap.parse_args()
    sys.exit({'extract': cmd_extract, 'stats': cmd_stats, 'pending': cmd_pending, 'mark': cmd_mark, 'find': cmd_find,
              'recount': cmd_recount, 'verify': cmd_verify, 'show': cmd_show, 'selftest': cmd_selftest}[a.cmd](a))


if __name__ == '__main__':
    main()
