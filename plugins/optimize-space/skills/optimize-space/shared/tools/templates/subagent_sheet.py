#!/usr/bin/env python3
"""서브에이전트 분배(SUBAGENTS.yaml) → 엑셀 'S12.Sub-Agent' 시트 렌더 (§4-3 하이브리드).

yaml = SSoT(확정 분배·진척 status), 엑셀 = 렌더 뷰 — exec_plan 소유권 모델과 동형.
서식 표준 준수: 네이비 헤더·테두리·세로 가운데·층별 색상 밴드·탭 순서(S11 뒤).
사용: python3 scripts/subagent_sheet.py [xlsx] [yaml]
"""
import sys

try:
    import yaml  # 프로젝트에 pyyaml 없으면 간이 파서로 대체 불가 → 안내
except ModuleNotFoundError:
    yaml = None
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

SHEET = "S12.Sub-Agent"
HEADERS = ["층", "축", "ID", "역할명", "담당(산출물 범위)", "입력(의존)", "출력(계약)",
           "담당 경로(배타)", "관련 S11", "검증", "상태"]
WIDTHS = [12, 8, 6, 18, 42, 34, 28, 34, 10, 34, 10]
NAVY = "1F3A5F"
LAYER_FILL = {"층1 토대": "EAF2FB", "층2 빌드": "EAF6EC", "층3 게이트": "FEF6E4"}
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
WRAP = Alignment(wrap_text=True, vertical="center")


def simple_yaml(path):
    """pyyaml 없을 때를 대비한 최소 파서는 두지 않는다 — 명확히 안내(추측 파싱 금지)."""
    raise SystemExit("pyyaml 필요: pip install pyyaml")


def main(xlsx, ypath):
    data = yaml.safe_load(open(ypath, encoding="utf-8")) if yaml else simple_yaml(ypath)
    wb = openpyxl.load_workbook(xlsx)
    if SHEET in wb.sheetnames:
        del wb[SHEET]
    # 탭 위치 = S11 바로 뒤(물리 순서 규약)
    idx = wb.sheetnames.index("S11.구현현황") + 1 if "S11.구현현황" in wb.sheetnames else len(wb.sheetnames)
    s = wb.create_sheet(SHEET, idx)
    s.sheet_view.showGridLines = False

    # 타이틀(라운드 표기)
    s.cell(1, 1, f"서브에이전트 분배 — 하이브리드(역량=토대·게이트 / 기능=빌드) · round: {data.get('round','')}")
    s.cell(1, 1).font = Font(name="맑은 고딕", size=11, bold=True, color=NAVY)
    hr = 3
    for j, (h, w) in enumerate(zip(HEADERS, WIDTHS), 1):
        c = s.cell(hr, j, h)
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.font = Font(name="맑은 고딕", size=10, bold=True, color="FFFFFF")
        c.alignment = CENTER
        c.border = BORDER
        s.column_dimensions[get_column_letter(j)].width = w
    s.freeze_panes = f"A{hr+1}"

    r = hr + 1
    for layer in data["layers"]:
        fill = PatternFill("solid", fgColor=LAYER_FILL.get(layer["layer"], "FFFFFF"))
        start = r
        for a in layer["agents"]:
            vals = [layer["layer"], layer["axis"], a["id"], a["name"], a["role"],
                    a.get("inputs", ""), a.get("outputs", ""), a.get("paths", ""),
                    a.get("s11", ""), a.get("verify", ""), a.get("status", "예정")]
            for j, v in enumerate(vals, 1):
                c = s.cell(r, j, v)
                c.border = BORDER
                c.font = Font(name="맑은 고딕", size=10, color="222222")
                c.alignment = CENTER if j in (1, 2, 3, 9, 11) else WRAP
                c.fill = fill
            s.row_dimensions[r].height = 42
            r += 1
        # 층 노트 행
        c = s.cell(r, 1, "└ " + layer.get("note", ""))
        s.merge_cells(start_row=r, start_column=1, end_row=r, end_column=len(HEADERS))
        c.font = Font(name="맑은 고딕", size=9, italic=True, color="666666")
        c.alignment = WRAP
        c.fill = fill
        r += 1
        if start < r - 1:  # 층 라벨 세로 병합
            s.merge_cells(start_row=start, start_column=1, end_row=r - 2, end_column=1)
    wb.save(xlsx)
    n = sum(len(l["agents"]) for l in data["layers"])
    print(f"[S12] '{SHEET}' 렌더 완료 — {len(data['layers'])}층 {n}에이전트 · round {data.get('round')} → {xlsx}")


if __name__ == "__main__":
    xlsx = sys.argv[1] if len(sys.argv) > 1 else "docs/pjt-start/MANUAL.xlsx"
    ypath = sys.argv[2] if len(sys.argv) > 2 else "docs/pjt-start/SUBAGENTS.yaml"
    main(xlsx, ypath)
