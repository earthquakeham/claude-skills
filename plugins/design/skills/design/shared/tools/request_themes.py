#!/usr/bin/env python3
"""반복 요구 분석 — 대화 세션·세션 노트에서 **사용자가 되풀이한 요구**를 주제별로 센다.

★ 왜 필요한가 (2026-09-30 ExampleApp 실측)
  사용자는 같은 디자인 요구를 여러 날에 걸쳐 되풀이했다(「이미 예전에 지시한 부분인데 반영이 안 되고 있다」).
  요구가 **대화에만 있고** 규칙·가드로 옮겨지지 않으면 다음 화면에서 다시 갈린다. 게다가 새 지시가 **과거 요구와
  충돌**해도 그 자리에서는 모른다 — 그날 이름표를 전부 「위」로 바꿨는데 17일 전 「왼쪽 한 줄」 요구와 어긋났다.

★ 무엇을 읽나
  ① `~/.claude/projects/<프로젝트 경로를 - 로 바꾼 이름>/*.jsonl` — 사용자가 **직접 친 말**만(도구 결과·시스템
     알림·명령 본문·붙여넣은 이어받기 요약은 뺀다). `--alias` 로 옛 이름의 폴더도 함께 읽는다(개명한 프로젝트).
  ② 세션 노트(기본 Obsidian `3.Development/1.History`)의 `**질문(요청)** :` 줄 — 파일명에 프로젝트 이름·별칭이 든 것.
  ⚠️ 대화 기록은 오래되면 지워진다 — 그 앞은 **노트 원문만** 센다(과소 집계 쪽이다). 보고서에 그 사실을 적는다.

★ 무엇을 내나 — 주제별 「횟수 · 날수 · 처음~마지막 · 최근 원문 3줄」. 날수가 많을수록 **되풀이된 것**이다.
  기본 주제는 디자인이다(`--domain design`). 다른 영역은 `--themes <json>` 로 정규식을 준다.

종료코드 — 0 셌다 · 3 **못 셌다**(읽을 대화·노트가 0건 — 통과로 섞지 않는다).
사용 —  python3 request_themes.py <프로젝트 경로> [--alias 옛이름 ...] [--notes <노트 폴더>] [--json out.json] [--md out.md]
"""
import argparse, glob, json, os, re, sys

DESIGN_THEMES = {
    '통일·컴포넌트화(한 곳에서)': r'통일|일치시|동일하게|컴포넌트화|컴포넌트|공통|한 벌|모든 (항목|버튼|팝업|화면)|전체적',
    '정렬·배치': r'정렬|가운데|중앙|배치|왼쪽|오른쪽',
    '색·로고 철학': r'색상|색감|다크|어두운|밝|대비|로고',
    '빈 공간·꽉 채우기': r'꽉|공간이 남|빈 ?공간|여백|좌우 ?폭|우측.{0,6}공간|낭비',
    '한 줄·줄바꿈': r'1행|한 ?줄|2행|두 ?줄|줄바꿈',
    '촌스러움→세련·심플': r'촌스|세련|이쁘|예쁘|심플|이질감|엉망|가관|규칙',
    '버튼 크기·슬림': r'슬림|컴팩트|버튼.{0,10}(크기|작|크|높이)|작게|크게',
    '설명 글 줄이기': r'설명.{0,8}(없|빼|줄|필요 없|제거)|문구|글자가 많',
    '팝업·닫기': r'팝업|닫기|x ?버튼|X버튼',
    '화면 밖 넘침·잘림': r'넘친|초과|잘린|잘려|벗어난|밖으로',
}
DESIGN_GATE = (r'디자인|버튼|크기|폭|간격|정렬|통일|색|글자|글꼴|레이아웃|여백|공간|꽉|1행|2행|한 ?줄|카드|팝업|'
               r'컴포넌트|이질감|촌스|세련|슬림|컴팩트|라운드|테두리|아이콘|로고|스크롤|넘친|초과|잘린|화면|배치|이쁘|가관|엉망')
SKIP = ('<command-', '<local-command', '<system-reminder', '<bash-', 'Caveat:', '[Request interrupted',
        'This session is being continued', '<task-notification', 'Stop hook feedback', '<cross-session')


def claude_dir(path):
    base = os.environ.get('AGENT_TRANSCRIPTS_DIR') or os.path.expanduser('~/.claude/projects')  # Claude Code 대화 기록 자리 — 다른 AI 는 이 변수로
    return os.path.join(base, re.sub(r'[^A-Za-z0-9]', '-', os.path.abspath(path)))


def read_sessions(dirs):
    rows, seen = [], set()
    for d in dirs:
        for f in glob.glob(os.path.join(d, '*.jsonl')):
            for line in open(f, encoding='utf-8', errors='ignore'):
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get('type') != 'user' or o.get('isMeta'):
                    continue
                c = o.get('message', {}).get('content')
                texts = [c] if isinstance(c, str) else [b.get('text', '') for b in (c or [])
                                                        if isinstance(b, dict) and b.get('type') == 'text']
                for t in texts:
                    t = re.sub(r'<system-reminder>.*?</system-reminder>', '', (t or '').strip(), flags=re.S).strip()
                    if len(t) < 4 or t.startswith(SKIP) or t[:200] in seen:
                        continue
                    seen.add(t[:200])
                    rows.append({'ts': (o.get('timestamp') or '')[:10], 'text': t[:1500], 'src': 'session'})
    return rows


def read_notes(notes_dir, names):
    rows = []
    if not notes_dir or not os.path.isdir(notes_dir):
        return rows
    pat = re.compile('|'.join(re.escape(n) for n in names if n), re.I)
    for f in glob.glob(os.path.join(notes_dir, '*.md')):
        if not pat.search(os.path.basename(f)):
            continue
        body = open(f, encoding='utf-8', errors='ignore').read()
        for m in re.finditer(r'\*\*질문\(요청\)\*\*\s*:\s*(.+)', body):
            rows.append({'ts': os.path.basename(f)[:10], 'text': m.group(1)[:800], 'src': 'note'})
    return rows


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--alias', nargs='*', default=[], help='옛 프로젝트 이름(폴더명) — 개명 전 대화도 읽는다')
    ap.add_argument('--notes', default=os.path.join(_notes_root(), '1.History'))
    ap.add_argument('--themes', help='주제 정규식 JSON {이름: 정규식} — 없으면 디자인 기본')
    ap.add_argument('--gate', help='대상 거르기 정규식 — 없으면 디자인 기본(--themes 를 주면 전부)')
    ap.add_argument('--json'); ap.add_argument('--md')
    a = ap.parse_args()

    root = os.path.abspath(a.project)
    name = os.path.basename(root)
    dirs = [claude_dir(root)] + [claude_dir(os.path.join(os.path.dirname(root), al)) for al in a.alias]
    rows = read_sessions(d for d in dirs if os.path.isdir(d)) + read_notes(a.notes, [name] + a.alias)
    if not rows:
        print(f'request_themes: 모름 — 읽을 대화·노트가 0건이다 (찾은 곳: {dirs} · {a.notes})')
        sys.exit(3)

    themes = json.load(open(a.themes)) if a.themes else DESIGN_THEMES
    gate = a.gate or (None if a.themes else DESIGN_GATE)
    pool = [r for r in rows if not gate or re.search(gate, r['text'])]
    first_session = min((r['ts'] for r in rows if r['src'] == 'session' and r['ts']), default='')
    out = []
    for k, p in themes.items():
        hit = [r for r in pool if re.search(p, r['text'])]
        days = sorted({r['ts'] for r in hit if r['ts']})
        out.append({'theme': k, 'n': len(hit), 'days': len(days), 'first': days[0] if days else '',
                    'last': days[-1] if days else '', 'recent': [r['text'][:160].replace('\n', ' ') for r in hit[-3:]]})
    out.sort(key=lambda x: (-x['days'], -x['n']))

    lines = [f'# 반복 요구 — {name}', '',
             f'- 읽은 것: 대화 {sum(r["src"]=="session" for r in rows)} · 노트 원문 {sum(r["src"]=="note" for r in rows)} '
             f'= {len(rows)} · 대상 {len(pool)}',
             f'- ⚠️ 대화 기록은 {first_session or "(없음)"} 부터 남아 있다 — 그 앞은 노트 원문만 센다(과소 집계)', '',
             '| 순위 | 주제 | 횟수 | 날수 | 기간 |', '|---|---|---|---|---|']
    for i, o in enumerate(out, 1):
        lines.append(f'| {i} | {o["theme"]} | {o["n"]} | {o["days"]} | {o["first"]}~{o["last"]} |')
    lines.append('')
    for o in out:
        if o['recent']:
            lines.append(f'### {o["theme"]}')
            lines += [f'- {t}' for t in o['recent']]
            lines.append('')
    text = '\n'.join(lines)
    print(text)
    if a.md:
        open(a.md, 'w').write(text)
    if a.json:
        json.dump(out, open(a.json, 'w'), ensure_ascii=False, indent=1)
    sys.exit(0)


if __name__ == '__main__':
    main()
