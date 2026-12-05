#!/usr/bin/env python3
"""연혁 «상세 원장» 엑셀을 만든다 — /app-history 스킬의 엑셀부. PDF(흐름)와 같은 이름의 .xlsx 가 된다.

사용:  python3 ~/.claude/scripts/app-history/ledger.py <출력.xlsx> --auto <재료.json> --curated <정리.json> [--base <지난 판.xlsx>] [--notes <판>=<출시 노트 파일>]

  --auto     collect.py --json 산출(기능 커밋 · 변경 이력 항목 · 결정)  → 자동 시트 3개
  --curated  사람이 정리한 것(아래 형식)                                  → 정리 시트 4개
  --base     지난 판 엑셀. 그 판의 정리 시트(이벤트 · 배포 이력 · 의견과 반영 · 개정 이력)를 읽어 이어 붙인다
             (판 올리기 — 지난 판에 적은 것을 다시 쓰지 않는다. 같은 줄은 한 번만 · 같은 줄을 다시 적으면 새 것이 이긴다)
             한 벌에 쌓을 때는 지난 판 파일을 새 판 이름으로 git mv 한 뒤 --base 와 출력에 같은 경로를 준다
             손으로 적은 기능 줄(판별 기능)도 이어 받는다 — 판을 올릴 때 지난 판의 기능이 사라지지 않게
  --notes    그 판의 스토어 출시 노트(<ja-JP>…</ja-JP> 묶음 · 줄 머리 ・ - • *). 「판별 기능」의 그 판 줄 수가
             출시 노트 항목 수보다 적으면 종료코드 2 — 기능을 기억으로 몇 줄만 적은 것을 잡는다(2026-11-24 1.19 실측: 3줄 < 5항목)
             주지 않으면 이 대조는 «모름»으로 적고 통과시키지 않은 채 넘어간다(종료코드에는 영향 없음)

정리 형식(JSON — 없는 키는 빈 목록):
  {"meta": {"title": "...", "version": "1.1", "date": "YYYY-MM-DD"},
   "events":    [{"start","end","kind","title","result","basis"}],             # 이벤트(기획·현장·결정·배포·스토어 …)
   "releases":  [{"date","version","build","channel","status"}],              # 배포 이력(판 순서의 정본)
   "feedback":  [{"date","source","nature","opinion","reflection","status"}], # 의견과 반영
   "features":  [{"date","version","platform","kind","feature","decision","commit","basis","cause"}],  # 손으로 더하는 기능 줄
   "revisions": [{"version","date","change"}]}                                # 이 문서의 개정 이력

시트: 안내 · 이벤트 · 배포 이력 · 판별 기능 · 날짜별 변경(전체) · 의견과 반영 · 결정
종료코드: 0 = 완성 · 2 = 이벤트나 배포 이력이 비었다, 또는 --notes 대조에서 기능 줄이 모자란다(원장으로 내보내지 말 것) · 1 = 입력 오류.
필요: openpyxl.
"""
import json
import os
import sys
import unicodedata

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print('openpyxl 이 없다 — pip install openpyxl', file=sys.stderr)
    sys.exit(1)

FONT = '맑은 고딕'
HEAD = PatternFill('solid', fgColor='1F3A5F')
BAND = PatternFill('solid', fgColor='F7F9FC')
LINE = Side(style='thin', color='DDE3EA')
CURATED = {  # 시트 이름 → (정리 키, 열 제목, 키 순서)
    '이벤트': ('events', ['시작', '끝', '구분', '사건', '결과·후속', '근거'], ['start', 'end', 'kind', 'title', 'result', 'basis']),
    '배포 이력': ('releases', ['날짜', '판', '빌드', '경로', '상태'], ['date', 'version', 'build', 'channel', 'status']),
    '의견과 반영': ('feedback', ['날짜', '자리', '성격', '의견', '반영', '상태'], ['date', 'source', 'nature', 'opinion', 'reflection', 'status']),
}
# 열의 성격 — 긴 글은 줄바꿈하고 폭을 고정, 짧은 값은 한 줄로 두고 내용에 맞춰 폭을 잰다(낱말 중간에서 끊기지 않게)
LONG = {'사건': 46, '결과·후속': 40, '의견': 44, '반영': 46, '내용': 70, '기능': 60, '경로': 40, '상태': 34, '바뀐 것': 70}
CENTER = {'시작', '끝', '날짜', '판', '번호', '구분', '플랫폼', '그 뒤 첫 앱 판'}
TAG = {'구분', '성격'}  # 칸 색으로 종류를 가른다
# 낱말 → (바탕, 글자) — 연한 바탕 + 진한 글자. 앞에서부터 처음 맞는 것
PALETTE = [(('거절', '실패'), ('FDECEA', 'B3261E')), (('대기', '보류', '예정', '미배포', '다음 판'), ('FEF4E0', '9A5B00')),
           (('현장', '실승선', '실측', '인터뷰'), ('E7F5EC', '1E7B3C')), (('스토어', '출시'), ('F1EAFB', '6B3FA0')),
           (('배포', '게시', '반영', '해소', '추가'), ('E8F0FE', '1A56C4')), (('의견', '결정', '수정'), ('FFF6DB', '8A6400')),
           (('보완', '변경', '개선'), ('E6F6F6', '0F6F6F')), (('기획', '설계', '개발', '정리', '확장', '특허', '장치', '제거'), ('F1F3F5', '3C4650'))]


def dwidth(text):
    """화면 폭(한글·전각 = 2칸)."""
    return sum(2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in str(text))


def ewidth(text):
    """엑셀 열 폭 단위로 어림한 글자 폭 — 한글 한 자는 «0» 약 1.4개(맥 엑셀 화면에서 잰 근사 · 2026-10-24)."""
    return sum(1.4 if unicodedata.east_asian_width(ch) in 'WF' else 0.9 for ch in str(text))


def tone(text):
    t = str(text)
    for words, colors in PALETTE:
        if any(w in t for w in words):
            return colors
    return None


def sheet(wb, name, cols, rows):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws.append(cols)
    for r in rows:
        ws.append(['' if v is None else v for v in r])
    widths = {}
    for i, col in enumerate(cols, 1):
        if col in LONG:
            widths[i] = LONG[col]
        else:  # 한 줄에 다 들어가게 — 머리글과 가장 긴 값 중 큰 것 + 여백, 상한 34
            longest = max([ewidth(col) + 3] + [ewidth(r[i - 1]) for r in rows if r[i - 1] not in (None, '')])
            widths[i] = min(max(round(longest + 3), 8), 34)
        ws.column_dimensions[get_column_letter(i)].width = widths[i]
    ws.row_dimensions[1].height = 26
    for c in ws[1]:
        c.font = Font(name=FONT, bold=True, color='FFFFFF', size=10)
        c.fill = HEAD
        c.alignment = Alignment(horizontal='center', vertical='center')
    for n, row in enumerate(ws.iter_rows(min_row=2), 2):
        lines = 1
        for i, c in enumerate(row, 1):
            col = cols[i - 1]
            wrap = col in LONG or ewidth(c.value or '') > widths[i] - 2
            c.font = Font(name=FONT, size=10, color='1F2933')
            c.alignment = Alignment(horizontal='center' if col in CENTER else 'left', vertical='center', wrap_text=wrap, indent=0 if col in CENTER else 1)
            c.border = Border(bottom=LINE)
            if n % 2 == 1:
                c.fill = BAND
            t = tone(c.value) if c.value and (col in TAG or col == '상태') else None
            if t and col in TAG:      # 종류 칸 — 연한 바탕 + 진한 글자
                c.fill = PatternFill('solid', fgColor=t[0])
                c.font = Font(name=FONT, size=10, bold=True, color=t[1])
            elif t:                   # 상태 칸 — 글자색만(바탕까지 칠하면 표가 어지럽다)
                c.font = Font(name=FONT, size=10, bold=True, color=t[1])
            if wrap:  # 줄 수 어림 — 칸 폭(글자 칸) 안에 몇 줄로 들어가나
                lines = max(lines, int(-(-ewidth(c.value or '') // max(widths[i] - 2.5, 1))))
        ws.row_dimensions[n].height = 20 if lines == 1 else 15 * lines + 6
    ws.freeze_panes = 'A2'
    if rows:
        ws.auto_filter.ref = ws.dimensions
    return ws


def read_base(path):
    """지난 판의 정리 시트를 정리 형식으로 되돌린다."""
    out = {k: [] for k, _, _ in CURATED.values()}
    out['revisions'] = []
    wb = load_workbook(path, read_only=True)
    for name, (key, _, keys) in CURATED.items():
        if name in wb.sheetnames:
            for r in list(wb[name].iter_rows(values_only=True))[1:]:
                out[key].append({k: ('' if v is None else str(v)) for k, v in zip(keys, r)})
    if '안내' in wb.sheetnames:
        rows = list(wb['안내'].iter_rows(values_only=True))
        at = next((i for i, r in enumerate(rows) if r and r[0] == '개정 이력'), None)
        if at is not None:
            for r in rows[at + 2:]:
                if r and r[0]:
                    out['revisions'].append({'version': str(r[0]), 'date': str(r[1] or ''), 'change': str(r[2] or '')})
    if '판별 기능' in wb.sheetnames:
        fk = ['date', 'version', 'platform', 'kind', 'feature', 'decision', 'commit', 'basis']
        out['features'] = [{k: ('' if v is None else str(v)) for k, v in zip(fk, r)}
                           for r in list(wb['판별 기능'].iter_rows(values_only=True))[1:]]
    wb.close()  # 출력이 같은 파일일 수 있다(한 벌에 쌓기) — 읽은 뒤 바로 놓는다
    return out


# 같은 줄을 가리는 칸 — 이 칸이 같으면 같은 줄로 보고 «이번에 적은 것»(curated)이 지난 판을 덮는다.
# 문구를 고쳐 다시 적어도 줄이 둘이 되지 않는다.
KEY = {'events': ('start', 'title'), 'releases': ('date', 'version', 'build'),
       'feedback': ('date', 'source', 'opinion'), 'revisions': ('version',), 'features': ('version', 'feature')}


def note_items(path):
    """출시 노트의 항목 수 — 언어 묶음이 여럿이면 첫 묶음만 센다(같은 내용의 번역이다)."""
    text = open(path, encoding='utf-8').read()
    block = text.split('</', 1)[0]
    return sum(1 for ln in block.splitlines() if ln.strip()[:1] in ('・', '-', '•', '*'))


def merge(kind, old, new):
    key = lambda r: tuple(str(r.get(k, '')) for k in KEY[kind])
    out = {key(r): r for r in old}
    for r in new:
        out[key(r)] = r
    return list(out.values())


def main():
    if len(sys.argv) < 2 or not sys.argv[1].endswith('.xlsx'):
        print(__doc__)
        return 1
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    out, auto_p, cur_p, base_p = sys.argv[1], arg('--auto'), arg('--curated'), arg('--base')
    if not auto_p or not cur_p:
        print('--auto 와 --curated 가 필요하다', file=sys.stderr)
        return 1
    auto, cur = json.load(open(auto_p, encoding='utf-8')), json.load(open(cur_p, encoding='utf-8'))
    meta = cur.get('meta', {})
    if not all(meta.get(k) for k in ('title', 'version', 'date')):
        print('meta 에 title·version·date 가 필요하다', file=sys.stderr)
        return 1
    if base_p:
        base = read_base(base_p)
        for k in ('events', 'releases', 'feedback', 'revisions', 'features'):
            cur[k] = merge(k, base.get(k, []), cur.get(k, []))
    for k in ('events', 'releases', 'feedback', 'features', 'revisions'):
        cur.setdefault(k, [])
    cur['events'].sort(key=lambda r: (r.get('start', ''), r.get('end', '')))
    cur['releases'].sort(key=lambda r: (not r.get('date', '')[:4].isdigit(), r.get('date', '')))  # (대기) 같은 미정 줄은 맨 뒤
    cur['feedback'].sort(key=lambda r: r.get('date', ''))

    # 날짜 → 그 뒤 첫 배포 판(추정) — 커밋이 어느 판에 실렸는지 가늠하는 열
    rel = [(r['date'][:10], r['version']) for r in cur['releases'] if r.get('date', '')[:4].isdigit()]
    first_after = lambda d: next((v for rd, v in rel if rd >= d), '(다음 판)')

    wb = Workbook()
    wb.remove(wb.active)
    guide = wb.create_sheet('안내')
    guide.append([meta['title']])
    guide['A1'].font = Font(bold=True, size=16, color='1F3A5F')
    for k, v in (('판', meta['version']), ('작성일', meta['date']), ('같은 이름의 PDF', '전체 흐름과 최신 이벤트 — 이 엑셀은 빠짐없는 상세')):
        guide.append([k, v])
    guide.append([])
    guide.append(['시트', '담은 것', '어디서 왔나'])
    for r in (('이벤트', '기획·현장·결정·배포·스토어 사건(시간순)', '정리'),
              ('배포 이력', '판·빌드·경로·상태', '정리 — 배포 이력의 정본에서 옮김'),
              ('판별 기능', '배포한 판마다 추가·보완·수정·제거된 기능 한 줄씩', '변경 이력 파일 + 정리'),
              ('날짜별 변경(전체)', '기능 커밋 전부(추가·수정·보완) · 그 뒤 첫 앱 판(추정)', 'git'),
              ('의견과 반영', '현장·내부 의견과 어디에 반영됐나', '정리'),
              ('결정', '날짜 붙은 결정 전부', '결정 기록')):
        guide.append(list(r))
    guide.append([])
    guide.append(['개정 이력'])
    guide.append(['판', '날짜', '바뀐 것'])
    for r in cur['revisions']:
        guide.append([r.get('version'), r.get('date'), r.get('change')])
    guide.sheet_view.showGridLines = False
    heads = {r for r in range(1, guide.max_row + 1) if guide.cell(r, 1).value in ('시트', '판') and guide.cell(r, 2).value in ('담은 것', '날짜')}
    for row in guide.iter_rows():
        for c in row:
            c.font = Font(name=FONT, size=10, color='1F2933')
            c.alignment = Alignment(vertical='center', wrap_text=True, indent=1)
            if c.row in heads and c.column <= 3:
                c.font, c.fill = Font(name=FONT, size=10, bold=True, color='FFFFFF'), HEAD
            elif c.row > 1 and c.value not in (None, '') and c.column <= 3:
                c.border = Border(bottom=LINE)
    guide['A1'].font = Font(name=FONT, bold=True, size=16, color='1F3A5F')
    guide['A1'].alignment = Alignment(vertical='center', wrap_text=False)  # 제목은 옆 칸으로 흘려 한 줄로
    guide.row_dimensions[1].height = 30
    for r in range(1, guide.max_row + 1):
        if guide.cell(r, 1).value == '개정 이력':
            guide.cell(r, 1).font = Font(name=FONT, bold=True, size=12, color='1F3A5F')
        if guide.cell(r, 1).value in ('판', '작성일', '같은 이름의 PDF') and r < 5:
            guide.cell(r, 1).font = Font(name=FONT, bold=True, size=10, color='52606D')
    guide.column_dimensions['A'].width, guide.column_dimensions['B'].width, guide.column_dimensions['C'].width = 20, 64, 44

    for name, (key, cols, keys) in CURATED.items():
        sheet(wb, name, cols, [[r.get(k, '') for k in keys] for r in cur[key]])

    feats = [[i['date'], i['version'], '앱', i['kind'], i['text'], ', '.join(i['decisions']), ', '.join(i['commits']), i.get('file', '')]
             for i in auto.get('changelog', [])]
    seen = {(r[1], r[4]) for r in feats}  # 지난 판에서 이어 받은 줄 가운데 변경 이력에서 다시 나온 것은 한 번만
    feats += [[f.get('date'), f.get('version'), f.get('platform'), f.get('kind'), f.get('feature'), f.get('decision', ''), f.get('commit', ''), ' · '.join(x for x in (f.get('basis'), f.get('cause')) if x)]
              for f in cur['features'] if (f.get('version'), f.get('feature')) not in seen]
    feats.sort(key=lambda r: (r[0] or '9999', r[1] or ''))
    sheet(wb, '판별 기능', ['날짜', '판', '플랫폼', '구분', '내용', '결정', '커밋', '출처'], feats)

    sheet(wb, '날짜별 변경(전체)', ['날짜', '구분', '범위', '내용', '결정', '커밋', '그 뒤 첫 앱 판'],
          [[c['date'], c['kind'], c['scope'], c['text'], ', '.join(c['decisions']), c['hash'], first_after(c['date'])]
           for c in auto.get('commits', [])])
    sheet(wb, '결정', ['날짜', '번호', '내용'],
          [[d['date'], d['id'], d['text']] for d in sorted(auto.get('decisions', []), key=lambda d: (d['date'], d['id']))])

    wb.save(out)
    counts = {ws.title: ws.max_row - 1 for ws in wb.worksheets if ws.title != '안내'}
    print(f'엑셀: {out} · ' + ' · '.join(f'{k} {v}' for k, v in counts.items()))
    short = False
    notes = arg('--notes')
    if notes and '=' in notes:
        ver, path = notes.split('=', 1)
        need, have = note_items(path), sum(1 for r in feats if str(r[1]) == ver)
        short = have < need or need == 0
        print(f'출시 노트 대조({ver}): 기능 {have}줄 / 노트 {need}항목 — ' + ('실패' if short else '통과'), file=sys.stderr if short else sys.stdout)
    else:
        print('출시 노트 대조: 모름(--notes <판>=<파일> 없음)')
    return 2 if not cur['events'] or not cur['releases'] or short else 0


if __name__ == '__main__':
    sys.exit(main())
