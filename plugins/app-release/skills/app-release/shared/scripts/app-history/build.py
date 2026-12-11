#!/usr/bin/env python3
"""연혁 원고(마크다운) → 표지·목차·쪽 번호가 붙은 A4 PDF — /app-history 스킬의 인쇄부.

사용:  python3 ~/.claude/scripts/app-history/build.py <원고.md>
       → 같은 자리에 <원고>.pdf (HTML 은 중간물이라 남기지 않는다)
       python3 ~/.claude/scripts/app-history/build.py --new <원고.md>   # 빈 원고(8장 뼈대)를 꺼낸다

원고 맨 위의 머리말(--- 사이 `키: 값`)이 표지가 된다. 쓰는 키:
  title(필수) · subtitle · docno · version(필수) · date(필수) · org · audience · basis(근거 자료) · summary
머리말이 없거나 필수 키가 비면 굽지 않는다.

마크다운은 연혁에 쓰는 것만 안다 — 제목(# ~ ###) · 표 · 목록(- , 1.) · 문단 · **굵게** · `코드` · 인용(>) · 구분선(---).
본문의 `## ` 이 목차 항목이 되고 쪽이 새로 시작한다. 표 바로 앞 `<!-- cols: 20,30,50 -->` 은 열 너비(%)다.

종료코드: 0 = PDF 완성 · 1 = 머리말 누락·인쇄 실패. 쪽 수는 표준출력에 찍는다.
"""
import html
import os
import re
import subprocess
import sys
import tempfile

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
NEED = ('title', 'version', 'date')

STYLE = """
@page { size: A4; margin: 18mm 16mm 18mm;
  @bottom-left { content: var(--foot); font: 8pt 'Apple SD Gothic Neo', sans-serif; color: #8a94a3; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 8pt 'Apple SD Gothic Neo', sans-serif; color: #8a94a3; } }
@page :first { @bottom-left { content: none; } @bottom-right { content: none; } }
* { box-sizing: border-box; }
body { font-family: 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif; color: #1b1f24; font-size: 10.5pt; line-height: 1.65; margin: 0; word-break: keep-all; overflow-wrap: anywhere; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.cover .bar { height: 8mm; background: #1f3a5f; margin-bottom: 26mm; }
.cover .org { letter-spacing: .25em; font-size: 9pt; color: #5b6573; }
.cover h1 { font-size: 30pt; margin: 6mm 0 3mm; color: #1f3a5f; }
.cover .sub { font-size: 13pt; color: #3d4652; margin-bottom: 14mm; }
.cover table { width: 100%; border-collapse: collapse; font-size: 9.5pt; }
.cover td { border-bottom: 1px solid #e3e7ec; padding: 2.2mm 3mm; vertical-align: top; }
.cover td:first-child { width: 28mm; color: #5b6573; background: #f5f7fa; }
.cover .summary { margin-top: 10mm; padding: 5mm 6mm; background: #f2f6fb; border-left: 3px solid #1f3a5f; font-size: 9.5pt; }
.toc { page-break-after: always; }
.toc h2 { border: none; }
.toc ol { padding-left: 6mm; } .toc li { margin: 2mm 0; }
h2 { font-size: 16pt; color: #1f3a5f; border-bottom: 2px solid #1f3a5f; padding-bottom: 2mm; margin: 9mm 0 5mm; page-break-after: avoid; }
h3 { font-size: 12pt; color: #1f3a5f; margin: 7mm 0 3mm; page-break-after: avoid; }
table { width: 100%; border-collapse: collapse; margin: 3mm 0 5mm; font-size: 9pt; page-break-inside: auto; }
th { background: #eef2f7; text-align: left; font-weight: 600; }
th, td { border-bottom: 1px solid #e3e7ec; padding: 1.8mm 2.4mm; vertical-align: top; }
tr { page-break-inside: avoid; }
code { font-family: Menlo, monospace; font-size: 8.5pt; background: #f2f4f7; padding: 0 1mm; border-radius: 2px; }
blockquote { margin: 3mm 0; padding: 2mm 5mm; border-left: 3px solid #c9d3df; color: #3d4652; background: #fafbfc; }
hr { border: none; border-top: 1px solid #e3e7ec; margin: 6mm 0; }
"""


TEMPLATE = """---
title: <프로젝트 이름> Revision History
subtitle: <한 줄 — 지금 어디에 있고 다음은 무엇인가>
org: <조직 또는 프로젝트 한 줄 소개>
docno: <문서 번호 — 없으면 이 줄을 지운다>
version: 1.0
date: YYYY-MM-DD
audience: <읽는 사람 — 내부 기록 / 투자·심사 제출 / 고객 소개 등>
basis: <근거 자료 — git 이력 · 변경 이력 · 결정 기록 · 인터뷰 · 같은 이름의 엑셀>
summary: <3~5문장 — 시작, 방향을 바꾼 일, 지금 상태, 이번에 있었던 일, 다음>
---

<!-- 원고 정본 = 이 파일. PDF = python3 ~/.claude/scripts/app-history/build.py <이 파일>
     상세(날짜·판별 모든 기능)는 같은 이름의 엑셀이 맡는다 — 여기에는 흐름과 최신 이벤트만 쓴다.
     판 올리기: 복사해 날짜·판을 바꾼 새 파일로 만들고, 3장(최신 이벤트)을 새로 쓰고, 2·5·6장을 갱신한다. 옛 판은 덮어쓰지 않는다. -->

# <프로젝트 이름> Revision History

## 1. 지금 상태

(3~5문장. 이 문서를 처음 여는 사람이 이 장만 읽고 «어디까지 왔고 다음은 무엇인가»를 알 수 있어야 한다.)

| 지금 나가 있는 판 | 다음 판 | 다음 일정 |
|---|---|---|
| | | |

## 2. 전체 흐름

<!-- cols: 16,16,44,24 -->
| 시기 | 단계 | 핵심 사건 | 결과 |
|---|---|---|---|
| | (4~6단계 — 기획 · 현장 확인 · 첫 출시 · 정식 출시 · 지금) | | |

## 3. 최신 이벤트: <이름> (YYYY-MM-DD ~ MM-DD)

### 3.1 무엇이 있었나

### 3.2 나온 요청과 이슈

<!-- cols: 40,40,20 -->
| 요청·이슈 | 반영 | 상태 |
|---|---|---|
| | | |

### 3.3 다음 판에 담는 것

## 4. 남은 이슈와 다음 일정

<!-- cols: 35,30,35 -->
| 이슈 | 영향 | 다음 행동 |
|---|---|---|
| | | |

## 5. 지금까지의 판

<!-- cols: 14,14,72 -->
| 판 | 날짜 | 한 줄 |
|---|---|---|
| | | |

## 6. 개정 이력

| 판 | 날짜 | 바뀐 것 |
|---|---|---|
| 1.0 | YYYY-MM-DD | 최초 작성 |

날짜별·판별 상세 기능은 같은 이름의 엑셀(.xlsx)에 있다.
"""


def inline(s):
    codes = []
    s = re.sub(r'`([^`]+)`', lambda m: codes.append(m.group(1)) or f'\x00{len(codes) - 1}\x00', s)
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    return re.sub(r'\x00(\d+)\x00', lambda m: f'<code>{html.escape(codes[int(m.group(1))])}</code>', s)


def convert(md):
    out, i, lines, toc, cols = [], 0, md.split('\n'), [], None
    while i < len(lines):
        l = lines[i]
        cm = re.match(r'\s*<!--\s*cols:\s*([\d,\s]+)-->', l)
        if cm:  # 다음 표의 열 너비(%) — <!-- cols: 16,16,44,24 -->
            cols = [int(x) for x in cm.group(1).split(',') if x.strip()]
            i += 1
            continue
        if not l.strip() or l.strip().startswith('<!--'):
            while l.strip().startswith('<!--') and '-->' not in l and i + 1 < len(lines):
                i += 1
                l = lines[i]
            i += 1
            continue
        m = re.match(r'(#{1,3}) (.*)', l)
        if m:
            n = len(m.group(1))
            if n == 1:  # 문서 제목은 표지가 맡는다
                i += 1
                continue
            if n == 2:
                toc.append(m.group(2))
            out.append(f'<h{n}>{inline(m.group(2))}</h{n}>')
            i += 1
        elif l.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-{2,}:?', c) for c in cells):
                    rows.append(cells)
                i += 1
            cg = ''.join(f'<col style="width:{w}%">' for w in cols) if cols and len(cols) == len(rows[0]) else ''
            cols = None
            t = f'<table style="table-layout:{"fixed" if cg else "auto"}"><colgroup>{cg}</colgroup><thead><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in rows[0]) + '</tr></thead><tbody>'
            t += ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rows[1:])
            out.append(t + '</tbody></table>')
        elif re.match(r'\s*(- |\d+\. )', l):
            tag = 'ol' if re.match(r'\s*\d+\. ', l) else 'ul'
            items = []
            while i < len(lines) and re.match(r'\s*(- |\d+\. )', lines[i]):
                items.append(re.sub(r'\s*(- |\d+\. )', '', lines[i], count=1))
                i += 1
            out.append(f'<{tag}>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + f'</{tag}>')
        elif l.startswith('>'):
            q = []
            while i < len(lines) and lines[i].startswith('>'):
                q.append(lines[i].lstrip('> '))
                i += 1
            out.append('<blockquote>' + '<br>'.join(inline(x) for x in q) + '</blockquote>')
        elif re.fullmatch(r'-{3,}', l.strip()):
            out.append('<hr>')
            i += 1
        else:
            p = []
            while i < len(lines) and lines[i].strip() and not re.match(r'(#|\||>|\s*- |\s*\d+\. |-{3,}$)', lines[i]):
                p.append(lines[i])
                i += 1
            out.append('<p>' + inline(' '.join(p)) + '</p>')
    return '\n'.join(out), toc


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--new':
        if os.path.exists(sys.argv[2]):
            print(f'이미 있다(덮어쓰지 않는다): {sys.argv[2]}', file=sys.stderr)
            return 1
        open(sys.argv[2], 'w', encoding='utf-8').write(TEMPLATE)
        print(f'빈 원고: {sys.argv[2]}')
        return 0
    if len(sys.argv) < 2 or not sys.argv[1].endswith('.md'):
        print(__doc__)
        return 1
    src = os.path.abspath(sys.argv[1])
    text = open(src, encoding='utf-8').read()
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    meta = dict(re.findall(r'^(\w+):\s*(.+)$', m.group(1), re.M)) if m else {}
    miss = [k for k in NEED if not meta.get(k)]
    if miss:
        print(f'머리말 누락: {miss} — 원고 맨 위 --- 사이에 적는다', file=sys.stderr)
        return 1
    body, toc = convert(text[m.end():])
    rows = [('문서 번호', meta.get('docno')), ('판', meta['version']), ('작성일', meta['date']),
            ('읽는 사람', meta.get('audience')), ('근거 자료', meta.get('basis'))]
    cover = (f'<section class="cover"><div class="bar"></div><div class="org">{inline(meta.get("org", ""))}</div>'
             f'<h1>{inline(meta["title"])}</h1><div class="sub">{inline(meta.get("subtitle", ""))}</div><table>'
             + ''.join(f'<tr><td>{k}</td><td>{inline(v)}</td></tr>' for k, v in rows if v) + '</table>'
             + (f'<div class="summary">{inline(meta["summary"])}</div>' if meta.get('summary') else '') + '</section>')
    tocs = '<section class="toc"><h2>차례</h2><ol>' + ''.join(f'<li>{inline(re.sub(r"^\d+\.\s*", "", t))}</li>' for t in toc) + '</ol></section>'
    foot = html.escape(f'{meta["title"]} · v{meta["version"]}').replace('"', '')
    doc = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{html.escape(meta["title"])}</title>'
           f'<style>:root{{--foot:"{foot}"}}{STYLE}</style></head><body>{cover}{tocs}'
           + body.replace('<h2>', '<h2>', 1) + '</body></html>')
    # 차례 다음의 첫 장은 쪽을 또 넘기지 않게
    doc = doc.replace('</section><h2>', '</section><h2 style="page-break-before:auto">', 1)
    base = src[:-3]
    with tempfile.TemporaryDirectory() as td:  # HTML 은 중간물 — 남기지 않는다(산출물은 PDF·엑셀 두 개)
        hp = os.path.join(td, 'doc.html')
        open(hp, 'w', encoding='utf-8').write(doc)
        r = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', f'--user-data-dir={td}/c',
                            f'--print-to-pdf={base}.pdf', 'file://' + hp], capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not os.path.exists(base + '.pdf'):
        print(f'PDF 인쇄 실패: {r.stderr[-400:]}', file=sys.stderr)
        return 1
    pages = len(re.findall(rb'/Type\s*/Page[^s]', open(base + '.pdf', 'rb').read()))
    print(f'PDF: {base}.pdf · {pages}쪽')
    return 0


if __name__ == '__main__':
    sys.exit(main())
