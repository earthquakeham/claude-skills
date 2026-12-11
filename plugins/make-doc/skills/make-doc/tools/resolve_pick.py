#!/usr/bin/env python3
"""운영판 «폴더 지정·파일 지정»으로 고른 것의 전체 위치를 찾는다(2026-11-21 사용자: 반영 중 없이 바로 Finder).
브라우저는 전체 경로를 주지 않아 이름과 단서(폴더: 안쪽 파일 상대 경로 · 파일: 크기)만 남긴다.
맥은 Spotlight(mdfind)로, 다른 운영체제는 홈 폴더를 훑어 같은 이름 후보를 모으고 단서가 맞는 것만 고른다.

  resolve_pick.py '{"name":"Beer_Gin","kind":"dir","hint":["Beer_Gin/a.jpg"]}'   → 맞는 경로(줄마다) · 종료 0 하나 · 3 없음·여럿
  resolve_pick.py --fav <prep/fav 문서 JSON 파일>   → 위치가 빈 항목(path 없음)을 모두 찾아 path 를 채운 items 를 출력(같은 파일에 덮어씀)
                                                   · 종료 0 모두 찾음 · 3 못 찾은 것 남음(그 항목에 cands 후보를 적음)
  resolve_pick.py --finder dir|file   → 맥에 Finder 고르기 창을 띄워 고른 전체 경로를 줄마다 출력 · 종료 0 고름 · 3 취소(맥이 아니면 창을 못 띄운다고 알리고 3 — 경로를 글로 받는다)
                                       (2026-11-21 사용자 결정: 운영판 «폴더 지정·파일 지정»은 이것으로 — 브라우저는 전체 경로를 주지 않는다)
  resolve_pick.py --selftest
  (2026-11-21 사용자: 지정한 경로를 기억해 나중에 쓴다 — Claude 가 깨어날 때마다 --fav 로 빈 위치를 채운다)
"""
import json, os, subprocess, sys

def fits(item, cand):
    """후보 경로가 고른 것과 맞나 — 폴더는 단서 파일이 모두 그 안에 있어야, 파일은 크기가 같아야."""
    if item.get('kind') == 'dir':
        if not os.path.isdir(cand): return False
        return all(os.path.exists(os.path.join(cand, *h.split('/')[1:])) for h in item.get('hint') or [])
    if not os.path.isfile(cand): return False
    return item.get('size') is None or os.path.getsize(cand) == item['size']

def walk_home(name, top=None):
    """Spotlight 가 없는 운영체제 — 홈 아래에서 이름이 똑같은 것을 찾는다."""
    # shortcut: 홈 밖(다른 드라이브)은 안 본다, 그런 자료가 필요해지면 찾을 자리를 인자로 받는다
    hit = []
    for r, ds, fs in os.walk(top or os.path.expanduser('~')):
        ds[:] = [d for d in ds if not d.startswith('.') and d not in ('node_modules', 'AppData')]
        hit += [os.path.join(r, n) for n in ds + fs if n == name]
    return hit

def candidates(name):
    if sys.platform != 'darwin': return walk_home(name)
    out = subprocess.run(['mdfind', '-name', name], capture_output=True, text=True).stdout.splitlines()
    return [p for p in out if os.path.basename(p) == name]   # -name 은 부분 일치라 이름이 똑같은 것만

def resolve(item, cands=None):
    return [c for c in (candidates(item['name']) if cands is None else cands) if fits(item, c)]

def fill_fav(items, find=resolve):
    """기억 목록에서 위치가 빈 것을 채운다. 하나로 정해지면 path, 아니면 cands(후보)만 남긴다."""
    left = 0
    for it in items:
        if it.get('path') or not it.get('name'): continue
        r = find(it)
        if len(r) == 1: it['path'] = r[0]; it.pop('cands', None)
        else: it['cands'] = r[:5]; left += 1
    return left

FINDER = {
    'dir': 'tell application "Finder"\nactivate\nset L to choose folder with prompt "자료 폴더를 고르세요 (경로만 기억, 복사 없음)" with multiple selections allowed\nend tell',
    'file': 'tell application "Finder"\nactivate\nset L to choose file with prompt "자료 파일을 고르세요 (경로만 기억, 복사 없음)" with multiple selections allowed\nend tell',
}
TAIL = '\nset o to ""\nrepeat with f in L\nset o to o & POSIX path of (f as alias) & linefeed\nend repeat\nreturn o'

def finder(kind):
    """Finder 고르기 창 — 취소하면 빈 목록. 폴더 경로 끝의 / 는 뗀다."""
    if sys.platform != 'darwin':
        print('고르기 창은 macOS 에서만 뜬다 — 사용자에게 전체 경로를 글로 받는다', file=sys.stderr); return []
    r = subprocess.run(['osascript', '-e', FINDER[kind] + TAIL], capture_output=True, text=True)
    return [p.rstrip('/') or '/' for p in r.stdout.splitlines() if p.strip()]

def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        a = os.path.join(t, 'x', 'Beer'); b = os.path.join(t, 'y', 'Beer')
        os.makedirs(os.path.join(a, 'img')); os.makedirs(b)
        open(os.path.join(a, 'img', 'p.jpg'), 'w').write('12345')
        assert resolve({'name': 'Beer', 'kind': 'dir', 'hint': ['Beer/img/p.jpg']}, [a, b]) == [a]       # 단서로 같은 이름 둘을 가름
        assert resolve({'name': 'Beer', 'kind': 'dir', 'hint': []}, [a, b]) == [a, b]                  # 단서 없으면 둘 다 → 모름
        f = os.path.join(a, 'img', 'p.jpg')
        assert resolve({'name': 'p.jpg', 'kind': 'file', 'size': 5}, [f]) == [f]
        assert resolve({'name': 'p.jpg', 'kind': 'file', 'size': 6}, [f]) == []                        # 크기 다르면 다른 파일
        L = [{'name': 'p.jpg', 'kind': 'file', 'size': 5}, {'name': 'Beer', 'kind': 'dir', 'hint': []}, {'path': '/이미/있음', 'name': 'z'}]
        cand = {'p.jpg': [f], 'Beer': [a, b]}
        assert fill_fav(L, lambda it: resolve(it, cand.get(it['name'], []))) == 1
        assert L[0]['path'] == f and 'path' not in L[1] and L[1]['cands'] == [a, b] and L[2]['path'] == '/이미/있음'   # 정해진 것만 채우고, 있던 경로는 그대로
        assert sorted(walk_home('Beer', t)) == [a, b] and walk_home('p.jpg', t) == [f]                  # Spotlight 없이도 같은 후보
    print('selftest 6건 통과')

if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']: selftest(); sys.exit(0)
    if sys.argv[1:2] == ['--finder']:
        r = finder(sys.argv[2]); print('\n'.join(r)); sys.exit(0 if r else 3)
    if sys.argv[1:2] == ['--fav']:
        f = sys.argv[2]; d = json.load(open(f, encoding='utf-8')); d = d.get('data', d)
        left = fill_fav(d.setdefault('items', []))
        json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f"위치 채움 · 남은 것 {left}"); sys.exit(3 if left else 0)
    r = resolve(json.loads(sys.argv[1]))
    print('\n'.join(r))
    sys.exit(0 if len(r) == 1 else 3)
