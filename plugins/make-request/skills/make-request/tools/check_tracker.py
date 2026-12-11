#!/usr/bin/env python3
"""추적 대장 검사. 종료코드 0 통과 · 1 실패 · 3 모름(재계산 전이라 값을 볼 수 없음).
  check_tracker.py <파일.xlsx> [--forbid 낱말,낱말] [--allow-hangul]
잘림과 낭비되는 줄바꿈은 미리보기로 못 잡는 경우가 있어 칸 폭으로 직접 계산한다.
파일 이름이 _Jpn·_Eng·_Chn 이면 한글이 남은 칸을 번역 누락으로 본다."""
import sys, os, re, math, argparse, warnings, zipfile
import xml.etree.ElementTree as ET
warnings.filterwarnings('ignore')
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter as CL
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textfit import dw, line_count, is_orphan, need_h, line_h
ERR = ('#REF!', '#DIV/0!', '#VALUE!', '#N/A', '#NAME?', '#NUM!', '#NULL!')
def widths(ws):
    out = {}
    for d in ws.column_dimensions.values():
        if d.width:
            for i in range(d.min or 1, (d.max or d.min or 1) + 1):
                if i < 200: out[i] = d.width
    return out
def uncalculated(path):
    # 결과가 빈 글자인 수식도 openpyxl 은 None 으로 읽는다. 재계산된 빈 글자는 t="str" 이고,
    # openpyxl 이 막 쓴 수식은 값이 비어 있으면서 t 가 str 이 아니다.
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    n = 0
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.startswith('xl/worksheets/') and name.endswith('.xml'):
                for c in ET.fromstring(z.read(name)).iter(ns + 'c'):
                    if c.find(ns + 'f') is None: continue
                    v = c.find(ns + 'v')
                    if (v is None or not v.text) and c.get('t') != 'str': n += 1
    return n
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('file'); ap.add_argument('--forbid', default=''); ap.add_argument('--allow-hangul', action='store_true')
    a = ap.parse_args()
    fx = load_workbook(a.file); val = load_workbook(a.file, data_only=True)
    forbid = [w for w in a.forbid.split(',') if w]
    bad, unknown = [], uncalculated(a.file)
    no_hangul = not a.allow_hangul and re.search(r'_(Jpn|Eng|Chn)\.xlsx$', a.file)
    for ws in fx:
        v = val[ws.title]; W = widths(ws)
        merged = {}
        rowneed = {}
        covered = set()
        for m in ws.merged_cells.ranges:
            merged[(m.min_row, m.min_col)] = m
            for r in range(m.min_row, m.max_row + 1):
                for c in range(m.min_col, m.max_col + 1):
                    covered.add((r, c))
        for row in ws.iter_rows():
            for c in row:
                if c.value is None or (c.row, c.column) in covered and (c.row, c.column) not in merged: continue
                x = v.cell(c.row, c.column).value
                if isinstance(x, str) and x in ERR:
                    bad.append(f'{ws.title}!{c.coordinate} 수식 오류 {x}'); continue
                if not isinstance(x, str): continue
                for w in forbid:
                    if w in x: bad.append(f'{ws.title}!{c.coordinate} 금지어 「{w}」: {x[:40]}')
                if no_hangul and re.search('[\uac00-\ud7a3]', x): bad.append(f'{ws.title}!{c.coordinate} 번역 누락: {x[:40]}')
                size = c.font.size or 11
                m = merged.get((c.row, c.column))
                c1, c2 = (m.min_col, m.max_col) if m else (c.column, c.column)
                have = sum(W.get(i, 8.43) for i in range(c1, c2 + 1))
                need = dw(x, size)
                wrap = bool(c.alignment and c.alignment.wrap_text)
                if c.alignment.shrink_to_fit:
                    if need > have * 1.4: bad.append(f'{ws.title}!{c.coordinate} 글자 축소가 과함(필요 {need:.0f} > 폭 {have:.0f}): {x[:30]}')
                elif wrap:
                    lines = line_count(x, have, size)
                    h = ws.row_dimensions[c.row].height or 15
                    if m: h = sum(ws.row_dimensions[r].height or 15 for r in range(m.min_row, m.max_row + 1))
                    if lines * size * 1.3 > h + 1:
                        bad.append(f'{ws.title}!{c.coordinate} 줄 높이 부족({lines}줄/{h:.0f}): {x[:30]}')
                    if is_orphan(x, have, size):
                        bad.append(f'{ws.title}!{c.coordinate} 낭비되는 줄바꿈({lines}줄, 마지막 줄이 몇 글자뿐): {x[:40]}')
                    if not m: rowneed[c.row] = max(rowneed.get(c.row, 0), need_h(lines, size))
                else:
                    if c.alignment.horizontal not in (None, 'general', 'left'):
                        pass
                    else:
                        j = c2 + 1   # 왼쪽 정렬 글자는 빈 칸으로 넘친다. 병합 칸이나 값이 있으면 거기서 잘린다.
                        while (c.row, j) not in covered and ws.cell(c.row, j).value is None and j < c1 + 40:
                            have += W.get(j, 8.43); j += 1
                    if need > have + 0.5:
                        bad.append(f'{ws.title}!{c.coordinate} 글자 잘림(필요 {need:.0f} > 폭 {have:.0f}): {x[:30]}')
        for r, n in rowneed.items():
            h = ws.row_dimensions[r].height or 15
            if h > max(n, 18) + line_h(9) + 2: bad.append(f'{ws.title} {r}행 빈 줄 낭비(높이 {h:.0f}, 필요 {n:.0f})')
    for b in bad[:60]: print('실패', b)
    if len(bad) > 60: print(f'… 외 {len(bad) - 60}건')
    if bad: print(f'[실패] {len(bad)}건'); sys.exit(1)
    if unknown: print(f'[모름] 재계산되지 않은 수식 {unknown}개 — 재계산 뒤 다시 돌린다'); sys.exit(3)
    print('[통과] 잘림·낭비 줄바꿈·수식 오류·금지어 없음'); sys.exit(0)
main()
