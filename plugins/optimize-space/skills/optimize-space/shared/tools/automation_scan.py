#!/usr/bin/env python3
"""
automation_scan.py — 자동화 배치 정합 스캐너 (R_Technical_Standards §6)

프로젝트 CLAUDE.md 「자동화 배치」표(선언)와 실제 설정(실물)을 양방향 대조하고,
§6 규칙 위반을 결정적으로 검출한다.

정본은 CLAUDE.md 표다. 표에 `⚠️` 로 이미 표시된 항목은 **알려진 부채**로 보고만 하고,
표에 없는 새 위반은 **차단**한다(래칫). 기존 프로젝트를 멈춰 세우지 않으면서
새로 새는 것만 막기 위해서다.

사용:
    python3 automation_scan.py [프로젝트경로]     # 보고
    python3 automation_scan.py --strict [경로]    # 새 위반이 있으면 exit 1
종료코드: 0=통과 · 1=새 위반 · 2=표 없음(미선언)
"""
import sys, os, re, json, glob

# 서비스 기능 키워드 — §6-1 ①. 「주기적」이 아니라 「사용자·데이터에 영향」이 기준이다.
SERVICE_KW = ('ingest','collect','crawl','backup','dump','sync','digest','report',
              'notify','alert','remind','send','mail','settle','payout','bake','publish')
# 감시자 키워드 — §6-3 ②. 감시 대상과 같은 실행처에 있으면 함께 죽는다.
WATCHER_KW = ('health','monitor','status','alert','notify','heartbeat','check')
# 코드 대상 주기 작업 — §6-1 ① 반례. 서비스 기능이 아니므로 CI 가 옳다.
CODE_KW    = ('security','scan','audit','lint','test','dependency','deps','license','codeql')

def read(p):
    try: return open(p, encoding='utf-8', errors='replace').read()
    except Exception: return ''

def collect(root):
    """실물 수집."""
    wf = []
    for f in sorted(glob.glob(os.path.join(root, '.github/workflows/*.y*ml'))):
        t = read(f)
        m = re.search(r'^name:\s*(.+)$', t, re.M)
        # `on:` 블록 안의 트리거만 본다 — 주석 처리된 것은 제외
        body = re.sub(r'(?m)^\s*#.*$', '', t)
        crons = re.findall(r'cron:\s*["\']([^"\']+)["\']', body)
        wf.append({
            'file': os.path.basename(f),
            'name': (m.group(1).strip() if m else os.path.basename(f)),
            'schedule': bool(re.search(r'^\s*schedule:', body, re.M)),
            'crons': crons,
            'push': bool(re.search(r'^\s*push:', body, re.M)),
            'matrix': len(re.findall(r'^\s{6,}-\s+\S+', body[body.find('matrix:'):body.find('matrix:')+400], re.M)) if 'matrix:' in body else 0,
            'text': t,
        })
    prebuild = {}
    for pj in glob.glob(os.path.join(root, 'package.json')) + glob.glob(os.path.join(root, '*/package.json')):
        try: d = json.load(open(pj, encoding='utf-8'))
        except Exception: continue
        scripts = d.get('scripts', {})
        for k in ('prebuild','postbuild','prepare'):
            if k in scripts: prebuild[k] = scripts[k]
        # ⚠️ prebuild 훅만 보면 게이트를 놓친다. `npm config get ignore-scripts` 가 true 인
        #    환경에서는 pre/post 훅이 **실행되지 않아**, 게이트를 `build`·`dev` 본문에 직접
        #    물리는 것이 정답이다(§6-1 ②). 그 형태를 못 보면 중복 비교가 통째로 건너뛰어진다.
        #    실측: Web_Example 2026-08-29 — 빌드·CI·훅 3중 배치인데 「위반 없음」으로 통과했다.
        for k in ('build','dev','start'):
            v = scripts.get(k, '')
            # 프레임워크 명령 하나만 있는 스크립트는 게이트가 아니다 (next build / vite build …)
            if v and ('&&' in v or ';' in v):
                prebuild[k] = v

    # ── 로컬 훅(§6-1 ④) 수집 — 종전에는 아예 보지 않아 ②↔④ 중복을 못 잡았다 ──
    hooks = {}
    hookdirs = []
    hp = ''
    try:
        import subprocess
        hp = subprocess.run(['git','-C',root,'config','core.hooksPath'],
                            capture_output=True, text=True).stdout.strip()
        # ⚠️ husky v9 는 core.hooksPath 를 `.husky/_` 로 잡는다. 그 디렉터리는 husky 가 만든
        #    **디스패처 껍데기**(39바이트)만 담는다 — 상위 `.husky/<hook>` 에 실제 훅이 없으면
        #    `[ ! -f "$s" ] && exit 0` 으로 그냥 끝난다. 여기를 세면 **하지도 않는 일을 훅으로 잡아
        #    「배치표 미등재」 오탐**이 난다(2026-08-29 App_Example 실측: 오탐 4건).
        #    실제 훅은 언제나 그 부모(`.husky/`)에 있으므로 `_` 는 부모로 접어 준다.
        if hp:
            hp_abs = hp if os.path.isabs(hp) else os.path.join(root, hp)
            if os.path.basename(os.path.normpath(hp_abs)) == '_':
                hp_abs = os.path.dirname(os.path.normpath(hp_abs))
            hookdirs.append(hp_abs)
    except Exception:
        pass
    hookdirs += [os.path.join(root, '.husky'), os.path.join(root, '.githooks')]
    # ⚠️ git **기본 위치**(`.git/hooks`)를 빠뜨리면 훅이 있어도 「로컬훅 0」이 나온다.
    #    husky·githooks 를 안 쓰고 훅을 직접 심은 저장소가 통째로 안 보이는 것이다.
    #    그러면 배치표의 로컬 훅 항목이 **유령 판정도 미등재 판정도 없이 조용히 통과**한다
    #    (2026-09-03 Web_Example 실측: `.git/hooks/pre-commit`·`pre-push` 가 실제로 돌고 있는데
    #     스캐너는 「로컬훅 0」을 보고했고, 그 값이 그대로 감사 보고서에 실렸다).
    #    core.hooksPath 가 설정돼 있으면 git 이 기본 위치를 무시하므로 그때만 건너뛴다.
    if not hp:
        try:
            import subprocess as _sp
            gh = _sp.run(['git','-C',root,'rev-parse','--git-path','hooks'],
                         capture_output=True, text=True).stdout.strip()
            if gh:
                hookdirs.append(gh if os.path.isabs(gh) else os.path.join(root, gh))
        except Exception:
            pass
    for hd in hookdirs:
        if not os.path.isdir(hd): continue
        for hf in glob.glob(os.path.join(hd, '*')):
            if os.path.isfile(hf) and os.path.basename(hf) in (
                    'pre-commit','pre-push','commit-msg','post-merge'):
                body = read(hf)
                # 디스패처 껍데기(husky 가 생성)는 훅으로 세지 않는다 — 내용이 사실상 없다.
                stripped = '\n'.join(
                    ln for ln in body.splitlines()
                    if ln.strip() and not ln.strip().startswith('#'))
                if stripped.strip() in ('. "$(dirname "$0")/h"', '. "$(dirname "$0")/_/husky.sh"'):
                    continue
                hooks[os.path.basename(hf)] = body
    vcrons = []
    for vj in glob.glob(os.path.join(root, 'vercel.json')) + glob.glob(os.path.join(root, '*/vercel.json')):
        try: d = json.load(open(vj, encoding='utf-8'))
        except Exception: continue
        vcrons += d.get('crons', [])
    return wf, prebuild, vcrons, hooks

# 표의 「무엇」칸에서 실물과 이어질 키를 뽑는 정규식.
#
# ⚠️ 확장자 있는 파일명만 받으면 **git 훅은 어떤 표기로도 등록되지 않는다** — husky·githooks 는
#    `pre-commit`·`pre-push` 처럼 확장자가 없다. 그러면 훅을 적은 표 줄이 `rows` 에 아예 들어가지 않아
#    「줄 본문을 뒤지는」 우회로도 소용이 없다(2026-08-29 App_Example 실측 — 표를 올바르게 채웠는데도
#    계속 [미등재]로 막혀 커밋이 불가능했다). 훅 이름을 **키로** 허용하는 것이 근본 해소다.
HOOK_NAMES = ('prepare-commit-msg', 'commit-msg', 'pre-commit', 'pre-push', 'post-merge')
KEY_RE = (r'`((?:[\w\-./]+\.(?:ya?ml|sh|mjs|js|json|py))'
          r'|(?:[\w\-./]*(?:' + '|'.join(HOOK_NAMES) + r')))`')


def table_block(claude_md):
    """CLAUDE.md 「자동화 배치」절의 현재 배치 표 본문을 돌려준다."""
    if '## 자동화 배치' not in claude_md: return None
    seg = claude_md[claude_md.index('## 자동화 배치'):]
    nxt = re.search(r'\n## (?!자동화 배치)', seg)
    return seg[:nxt.start()] if nxt else seg

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    strict = '--strict' in sys.argv
    root = os.path.abspath(args[0] if args else '.')
    cm = read(os.path.join(root, 'CLAUDE.md'))
    tbl = table_block(cm)
    name = os.path.basename(root)

    if tbl is None:
        print(f'[{name}] ⚠️ 배치 미선언 — CLAUDE.md 에 「자동화 배치」절이 없다 (R_Technical_Standards §6)')
        return 2

    wf, prebuild, vcrons, hooks = collect(root)
    # 표를 행 단위로 파싱 — 행 안의 `파일명` 이 실물과 표를 잇는 키다.
    rows = {}
    for line in tbl.splitlines():
        if not line.strip().startswith('|'): continue
        for f in re.findall(KEY_RE, line):
            rows[os.path.basename(f)] = line
    for line in tbl.splitlines():                      # 표 밖 주석줄도 근거로 인정
        if line.strip().startswith('-'):
            for f in re.findall(KEY_RE, line):
                rows.setdefault(os.path.basename(f), line)

    known, new = [], []                       # 표에 기재된 부채 / 새로 발견된 위반
    def flag(code, msg, key):
        line = rows.get(key, '')
        (known if '⚠️' in line else new).append(f'{code} {msg}')

    for w in wf:
        low = (w['file'] + ' ' + w['name']).lower()
        is_service = any(k in low for k in SERVICE_KW)
        is_code    = any(k in low for k in CODE_KW)
        is_watcher = any(k in low for k in WATCHER_KW)

        # §6-1 ① 오배치 — 서비스 기능이 CI 스케줄에 있다 (코드 대상 작업은 제외)
        if w['schedule'] and is_service and not is_code:
            flag('[오배치]', f"{w['file']} — 서비스 기능이 CI 스케줄에 있다. 플랫폼 스케줄러로 (§6-1 ①)", w['file'])
        # §6-3 ② 감시자 동거 — 감시자가 감시 대상 안에 있다
        if w['schedule'] and is_watcher and not is_code:
            flag('[감시자동거]', f"{w['file']} — 감시자가 감시 대상(CI)과 같은 실행처다. 밖으로 (§6-3 ②)", w['file'])
        # §6-2 ㈑ 병렬 분할 — matrix 3개 이상
        if w['matrix'] >= 3:
            flag('[병렬분할]', f"{w['file']} — matrix {w['matrix']}개. 조각이 1분 미만이면 합친다(독립처리·실패집계 전제, §6-2㈑)", w['file'])
        # §6-3 ③ 중복 — 빌드에서 도는 것이 CI 에도 있다 (스크립트 파일명 + npm 스크립트명 양쪽)
        for _, cmd in prebuild.items():
            for tok in re.findall(r'[\w\-/]+\.(?:sh|mjs|js)', cmd):
                if tok in w['text']:
                    flag('[중복]', f"{w['file']} — `{tok}` 은 빌드({_})에서 이미 돈다 (§6-3 ③)", w['file'])
            for tok in re.findall(r'npm run ([\w:-]+)', cmd):
                if re.search(r'npm run %s\b' % re.escape(tok), w['text']):
                    flag('[중복]', f"{w['file']} — `npm run {tok}` 은 빌드({_})에서 이미 돈다 (§6-3 ③)", w['file'])

    # §6-3 ③ 중복 — 빌드에서 도는 것이 로컬 훅에도 있다 (②가 잡은 검사를 ④에 또 두는 형태).
    # 판정 순서는 처음 「예」에서 멈추므로, ② 에 해당하는 정적 검사는 ④ 에 둘 자리가 없다.
    for hname, htext in hooks.items():
        for bk, cmd in prebuild.items():
            for tok in set(re.findall(r'npm run ([\w:-]+)', cmd)) | set(re.findall(r'[\w\-/]+\.(?:sh|mjs|js)', cmd)):
                if tok in htext:
                    key = hname
                    line = rows.get(key, '')
                    msg = (f"[중복] {hname} — `{tok}` 은 빌드({bk})에서 이미 돈다. "
                           f"판정 순서 ②에서 멈춘 검사는 ④에 두지 않는다 (§6-1·§6-3 ③)")
                    (known if '⚠️' in line else new).append(msg)
    # 훅이 배치표에 없으면 미등재
    for hname in hooks:
        # ⚠️ 훅 이름은 확장자가 없어 `rows` 의 **키**로는 절대 잡히지 않는다(키는 파일명뿐).
        #    표 줄 **본문**을 봐야 「로컬 (`pre-commit`)」 같은 기재를 인정할 수 있다.
        #    종전에는 키를 순회해 늘 False 였고, 표에 적어 둬도 미등재로 잡혔다
        #    (2026-08-29 App_Example 실측).
        if hname not in rows and not any(hname in line for line in rows.values()):
            # flag() 를 거친다 — 직접 new 에 넣으면 표의 `⚠️`(알려진 부채) 래칫이 먹지 않아
            # 「의도된 것이면 ⚠️ 와 함께 기재하라」는 안내 자체가 실행 불가능해진다(2026-08-29 실측).
            flag('[미등재]', f"{hname} — 로컬 훅이 실재하는데 CLAUDE.md 배치표에 없다", hname)

    # 양방향 대조 — 실물이 표에 없는가
    for w in wf:
        if w['file'] not in rows:
            new.append(f"[미등재] {w['file']} — 실물에 있는데 CLAUDE.md 배치표에 없다. "
                       f"표의 「무엇」칸에 `{w['file']}` 을 적어 실물과 잇는다")
    for f in rows:
        if f.endswith(('.yml','.yaml')) and not os.path.exists(os.path.join(root,'.github/workflows',f)):
            new.append(f"[유령] {f} — 배치표에 있는데 실물이 없다")
    if vcrons and 'vercel' not in tbl.lower() and '스케줄러' not in tbl:
        new.append(f"[미등재] vercel.json crons {len(vcrons)}건 — 배치표에 없다")

    print(f'[{name}] 워크플로 {len(wf)} · Vercel cron {len(vcrons)} · 빌드게이트 {len(prebuild)} · 로컬훅 {len(hooks)}')
    for x in known: print(f'  · (표에 기재된 부채) {x}')
    for x in new:   print(f'  ✗ {x}')
    if not known and not new: print('  ✓ 위반 없음')
    if new and strict:
        print(f'\n새 위반 {len(new)}건 — 배치를 고치거나, 의도된 것이면 CLAUDE.md 배치표에 ⚠️ 와 함께 기재한다.')
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
