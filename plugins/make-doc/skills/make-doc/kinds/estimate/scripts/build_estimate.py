#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make-doc 견적서 생성기(옛 /app-estimate) — 스펙 JSON 하나로 견적 통합문서(.xlsx)·미리보기(.html)·계산값(.json)을 만든다.

사용법:
  python3 build_estimate.py <spec.json> <out_dir> [--base <파일 기본이름>]

산정 = Σ(WBS 작업 시간 × 역할 단가) + 실비 + 예비비(인건비의 %) — 세전
       + Reconcile(목표 가격이 있으면 대조 → 제시가 선택 B/T)

출력:
  <base>.xlsx   수식이 살아 있는 통합문서 (시트 이름은 SHEET 표 — ko: 표지·입력값·작업목록·실비·집계·가격조정·결제일정·계약조건·안내)
  <base>.html   같은 숫자로 만든 한 장짜리 미리보기 (다크모드·인쇄 대응)
  <base>.computed.json   파이썬이 독립 계산한 값 — verify_estimate.py 가 엑셀 재계산값과 대조한다

스펙 형식은 ../reference/spec_format.md, 예시는 ../templates/spec.example.json.
"""
import json, sys, os
from datetime import date, datetime, timedelta
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment

# ---------------------------------------------------------------- 라벨 (ko / en)
T = {
 "title": ("소프트웨어 개발 견적서", "SOFTWARE DEVELOPMENT ESTIMATE"),
 "prepared_for": ("수신", "Prepared for"), "prepared_by": ("공급자", "Prepared by"),
 "est_date": ("견적일", "Estimate date"), "valid_until": ("유효기간", "Valid until"),
 "pricing_model": ("계약 방식", "Pricing model"), "est_class": ("견적 정확도", "Estimate class"),
 "total_investment": ("총 견적 금액", "TOTAL INVESTMENT"), "range": ("추정 범위 (낮음 – 높음)", "ESTIMATE RANGE (LOW – HIGH)"),
 "total_hours": ("총 투입 시간", "TOTAL HOURS"), "duration": ("기간", "DURATION"),
 "where": ("비용 구성", "Where the money goes"), "phase": ("단계", "Phase"), "hours": ("시간", "Hours"),
 "labor": ("인건비", "Labor"), "direct": ("실비", "Direct Costs"), "contingency": ("예비비", "Contingency"),
 "phase_total": ("단계 합계", "Phase Total"), "total": ("합계", "TOTAL"), "pct_total": ("비중", "% of Total"),
 "cumulative": ("누적", "Cumulative"), "blended": ("혼합 단가", "Blended Rate"),
 "payment": ("결제 일정", "Payment schedule"), "milestone": ("마일스톤", "Milestone"), "pct": ("비율", "%"),
 "amount": ("금액", "Amount"), "expected": ("예정일", "Expected date"), "trigger": ("지급 조건", "Trigger / Acceptance"),
 "week": ("착수 후 주", "Week from Start"),
 "engineB": ("산정 금액 (시간×단가 + 실비 + 예비비)", "Calculated price (hours × rate + direct + contingency)"), "target": ("목표 가격", "Target price"),
 "presented": ("제시 가격", "Presented price"), "diff": ("차이", "Difference"),
 "accepted_by": ("수신자 서명", "Accepted by (Client)"), "submitted_by": ("공급자 서명", "Submitted by (Vendor)"),
 "name_title": ("성명 / 직함", "Name / Title"), "sig_date": ("서명 / 일자", "Signature / Date"),
 "role_code": ("역할코드", "Role Code"), "role": ("역할", "Role"), "rate": ("단가(/시간)", "Bill Rate (/hr)"),
 "bench_lo": ("벤치마크 하한", "Benchmark Low"), "bench_hi": ("벤치마크 상한", "Benchmark High"),
 "source": ("출처", "Source"), "notes": ("비고", "Notes"),
 "wbs_no": ("번호", "WBS #"), "task": ("작업", "Task"), "deliverable": ("완료 기준", "Deliverable / Done-when"),
 "cost": ("금액", "Cost"), "in_scope": ("포함(Y/N)", "In Scope (Y/N)"),
 "item": ("항목", "Item"), "qty": ("수량", "Qty"), "unit_cost": ("단가", "Unit Cost"),
 "engineB_cal": ("실적 보정 참고값 (과거 실적÷추정 × 인건비)", "Calibrated reference (past actual÷estimate × labor)"),
 "labor_in": ("인건비(포함분)", "Labor (in-scope)"), "subtotal": ("소계 (인건비+실비+예비비)", "Subtotal (labor+direct+contingency)"),
 "tax": ("부가세 — 별도·참고", "VAT / sales tax — excluded, for reference"), "after_tax": ("세후 합계", "Total incl. tax"), "optional": ("선택 항목(미포함)", "Optional (not included)"),
 "maint": ("연간 유지보수(선택)", "Optional annual maintenance"),
 "check_ok": ("OK — 모든 항목이 단계에 매핑됨", "OK — all items mapped"),
 "check_bad": ("확인 — 단계 이름 불일치", "CHECK — unmapped phase name"),
 "legend": ("파란 글씨·노란 배경 = 입력 · 검은 글씨 = 수식 · 초록 = 타 시트 참조", "Blue on yellow = inputs · black = formulas · green = links"),
}
# 시트 이름 — 고객이 받는 엑셀이라 언어를 따른다. 수식 참조·검증기(verify_estimate.py)도 이 표만 쓴다.
# 시트 이름에는 "/" 를 쓸 수 없어 lang=both 는 한국어 이름을 쓴다.
SHEET = {
 "cover": ("표지", "Cover"), "inputs": ("입력값", "Inputs"), "wbs": ("작업목록", "WBS"),
 "direct": ("실비", "DirectCosts"), "rollup": ("집계", "Rollup"), "reconcile": ("가격조정", "Reconcile"),
 "payments": ("결제일정", "Payments"), "terms": ("계약조건", "Terms"), "guide": ("안내", "Guide"),
}
def sheet_name(key, lang):
    ko, en = SHEET[key]
    return en if lang == "en" else ko

LANG = "ko"
def SN(key):
    """현재 언어의 시트 이름."""
    return sheet_name(key, LANG)
def SR(key):
    """수식 안의 시트 참조 접두(작은따옴표로 감싸 한글·공백에도 안전)."""
    return "'" + SN(key).replace("'", "''") + "'"
def L(key):
    ko, en = T[key]
    return ko if LANG == "ko" else en if LANG == "en" else f"{en} / {ko}"
def LS(v):
    """스펙 값이 {"ko":..,"en":..} 이면 언어에 맞게, 문자열이면 그대로."""
    if isinstance(v, dict):
        ko, en = v.get("ko", ""), v.get("en", "")
        return ko if LANG == "ko" else en if LANG == "en" else (f"{en} / {ko}" if ko and en else en or ko)
    return v if v is not None else ""

# ---------------------------------------------------------------- 스타일
FONT = "Arial"
f_base = Font(name=FONT, size=10); f_bold = Font(name=FONT, size=10, bold=True)
f_title = Font(name=FONT, size=18, bold=True, color="0B3A6E"); f_h2 = Font(name=FONT, size=12, bold=True, color="0B3A6E")
f_input = Font(name=FONT, size=10, color="0000FF"); f_link = Font(name=FONT, size=10, color="008000")
f_dark = Font(name=FONT, size=10, color="222222"); f_white = Font(name=FONT, size=10, bold=True, color="FFFFFF")
f_big = Font(name=FONT, size=20, bold=True, color="0B3A6E"); f_small = Font(name=FONT, size=8, color="666666", italic=True)
fill_head = PatternFill("solid", fgColor="0B3A6E"); fill_sub = PatternFill("solid", fgColor="DCE6F1")
fill_input = PatternFill("solid", fgColor="FFFF00"); fill_total = PatternFill("solid", fgColor="F2F2F2")
fill_card = PatternFill("solid", fgColor="EEF3FA")
thin = Side(style="thin", color="BFBFBF"); border = Border(left=thin, right=thin, top=thin, bottom=thin)
center = Alignment(horizontal="center", vertical="center", wrap_text=True)
left = Alignment(horizontal="left", vertical="center", wrap_text=True); right = Alignment(horizontal="right", vertical="center")
PCT = '0.0%;-0.0%;"-"'; HRS = '#,##0;(#,##0);"-"'; DATE = 'yyyy-mm-dd'; NUM1 = '#,##0.0'

def put(ws, ref, value, font=f_base, fill=None, fmt=None, align=None, bord=True):
    c = ws[ref]; c.value = value; c.font = font
    if fill: c.fill = fill
    if fmt: c.number_format = fmt
    if align: c.alignment = align
    if bord: c.border = border
    return c
def header_row(ws, row, cols, labels, widths=None):
    for col, label in zip(cols, labels):
        c = ws[f"{col}{row}"]; c.value = label; c.font = f_white; c.fill = fill_head; c.alignment = center; c.border = border
    if widths:
        for col, w in zip(cols, widths): ws.column_dimensions[col].width = w
def section(ws, ref, text):
    ws[ref].value = text; ws[ref].font = f_h2

# ---------------------------------------------------------------- 메인
def build(spec, out_dir, base):
    global LANG
    M = spec["meta"]; LANG = M.get("lang", "ko")
    def _with_contact(key):
        base = LS(M[key]); c = M.get(key + "_contact")
        return base + (" · " + LS(c) if c else "")
    VENDOR_TXT = _with_contact("vendor"); CLIENT_TXT = _with_contact("client")
    _PM = {"Fixed Price": ("총액 고정", "Fixed Price"), "Time & Materials": ("시간당 청구 (T&M)", "Time & Materials"), "Retainer": ("월정액 (Retainer)", "Retainer")}
    _pm = M.get("pricing_model", "Fixed Price"); _ko, _en = _PM.get(_pm, (_pm, _pm))
    PM_TXT = _ko if LANG == "ko" else _en if LANG == "en" else f"{_en} / {_ko}"
    CUR = M.get("currency", "KRW")
    MONEY = '₩#,##0;(₩#,##0);"-"' if CUR == "KRW" else '$#,##0;($#,##0);"-"'
    MONEY2 = '₩#,##0;(₩#,##0);"-"' if CUR == "KRW" else '$#,##0.00;($#,##0.00);"-"'
    OTHER = '$#,##0;($#,##0);"-"' if CUR == "KRW" else '₩#,##0;(₩#,##0);"-"'
    sym = "₩" if CUR == "KRW" else "$"
    osym = "$" if CUR == "KRW" else "₩"
    roles = spec["roles"]; phases = spec["phases"]; wbs = spec["wbs"]
    direct = spec.get("direct", []); pays = spec["payments"]; terms = spec.get("terms", {})
    phase_name = {p["id"]: LS(p["name"]) for p in phases}
    fx = float(M.get("fx_krw_per_usd", 1380))
    _INPUTS, _WBS, _DIRECT, _ROLLUP, _RECONCILE, _PAYMENTS = (SR(k) for k in ("inputs", "wbs", "direct", "rollup", "reconcile", "payments"))
    AUTHOR = LS(M.get("vendor")) or "작성자"  # 셀 메모 작성자 = 공급자
    wb = Workbook()

    # ============================================================ Inputs
    wsI = wb.active; wsI.title = SN("inputs"); wsI.sheet_view.showGridLines = False
    put(wsI, "A1", (SN("inputs") if LANG == "ko" else "INPUTS") + " — " + ("단가표·가정값" if LANG == "ko" else "Rate Card & Assumptions"), f_title, bord=False)
    put(wsI, "A2", L("legend"), f_small, bord=False)
    section(wsI, "A4", "A. " + ("프로젝트·가격 설정" if LANG == "ko" else "Project & Pricing Setup"))
    est_date = datetime.strptime(M["estimate_date"], "%Y-%m-%d").date()
    start_date = datetime.strptime(M["start_date"], "%Y-%m-%d").date()
    meta_rows = [
        ("Vendor", VENDOR_TXT, None), ("Client", CLIENT_TXT, None), ("Project", LS(M["project"]), None),
        ("Estimate Date", est_date, DATE), ("Valid For (days)", int(M.get("valid_days", 30)), None),
        ("Pricing Model", PM_TXT, None), ("Estimate Class (1–5)", int(M.get("est_class", 3)), None),
        ("Project Start Date", start_date, DATE), ("Base Currency", CUR, None),
        ("FX Rate (KRW per USD)", fx, '#,##0'), ("Contingency % (on labor)", float(M.get("contingency", 0.10)), PCT),
        ("Sales Tax / VAT %", float(M.get("tax", 0.0)), PCT), ("Annual Maintenance % of build labor", float(M.get("maintenance", 0.18)), PCT),
        ("Hours Calibration Factor (past actual ÷ estimate)", float(M.get("hours_calibration", 1.0)), '0.00'),
        ("Target Price (blank = none)", M.get("target_price"), MONEY),
        ("Presented Price Source (B/T)", M.get("present", "B"), None),
    ]
    META = {}
    for i, (k, v, fmt) in enumerate(meta_rows):
        r = 5 + i
        put(wsI, f"A{r}", k, f_bold, fill_sub)
        c = put(wsI, f"B{r}", v, f_input, fill_input)
        if fmt: c.number_format = fmt
        META[k] = f"{_INPUTS}!$B${r}"
    CALIB_REF = META["Hours Calibration Factor (past actual ÷ estimate)"]
    def _cell(ref): return wsI[ref.split("!")[1].replace("$", "")]
    def _addr(ref): return ref.split("!")[1].replace("$", "")
    _cell(CALIB_REF).comment = Comment(f"과거 프로젝트에서 실제 걸린 시간을 추정 시간으로 나눈 값입니다. 자료가 없으면 1.0 입니다. {SN('reconcile')} 시트의 '실적 보정 참고값'에만 쓰이고, {SN('wbs')} 시트의 작업 시간은 바꾸지 않습니다", AUTHOR)
    _cell(META["Pricing Model"]).comment = Comment("Fixed Price = 총액 고정 / Time & Materials = 실제 투입 시간만큼 청구 / Retainer = 월정액", AUTHOR)
    _cell(META["Estimate Class (1–5)"]).comment = Comment("견적 정확도 등급입니다. 5는 요구사항만 있는 초기 개략 견적, 1은 설계가 거의 끝난 확정 견적입니다. 아래 C 표의 범위로 가격 범위를 계산합니다", AUTHOR)
    _cell(META["FX Rate (KRW per USD)"]).comment = Comment("견적일 기준으로 가정한 환율입니다", AUTHOR)
    _cell(META["Target Price (blank = none)"]).comment = Comment(f"정해 둔 예산이 있으면 세전 금액으로 적습니다. {SN('reconcile')} 시트가 산정 금액과 비교해 단가·범위를 얼마나 바꿔야 맞는지 보여 줍니다", AUTHOR)
    _cell(META["Presented Price Source (B/T)"]).comment = Comment(f"B를 넣으면 작업 시간 × 단가로 산정한 금액을, T를 넣으면 목표 가격을 제시 가격으로 씁니다. {SN('cover')}·{SN('payments')} 시트가 이 값을 씁니다", AUTHOR)
    dv = DataValidation(type="list", formula1='"Fixed Price,Time & Materials,Retainer"'); wsI.add_data_validation(dv); dv.add(_addr(META["Pricing Model"]))
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5"); wsI.add_data_validation(dv); dv.add(_addr(META["Estimate Class (1–5)"]))
    dv = DataValidation(type="list", formula1='"B,T"'); wsI.add_data_validation(dv); dv.add(_addr(META["Presented Price Source (B/T)"]))
    wsI.column_dimensions["A"].width = 38; wsI.column_dimensions["B"].width = 44

    # --- B 단가표
    RB = 5 + len(meta_rows) + 3
    section(wsI, f"A{RB}", "B. " + ("역할별 단가표" if LANG == "ko" else "Rate Card") + f" ({sym}/hr)")
    header_row(wsI, RB + 1, list("ABCDEFG"), [L("role_code"), L("role"), L("rate"), L("bench_lo"), L("bench_hi"), L("source"), L("notes")], [38, 44, 16, 17, 17, 40, 36])
    RATE_FIRST = RB + 2
    for i, ro in enumerate(roles):
        r = RATE_FIRST + i
        put(wsI, f"A{r}", ro["code"], f_bold); put(wsI, f"B{r}", LS(ro["name"]))
        put(wsI, f"C{r}", ro["rate"], f_input, fill_input, MONEY2)
        put(wsI, f"D{r}", ro.get("bench_lo"), f_input, None, MONEY2); put(wsI, f"E{r}", ro.get("bench_hi"), f_input, None, MONEY2)
        put(wsI, f"F{r}", ro.get("source", ""), f_small); put(wsI, f"G{r}", LS(ro.get("note", "")), f_small)
    RATE_LAST = RATE_FIRST + len(roles) - 1
    RATE_CODES = f"{_INPUTS}!$A${RATE_FIRST}:$A${RATE_LAST}"; RATE_VALS = f"{_INPUTS}!$C${RATE_FIRST}:$C${RATE_LAST}"; RATE_NAMES = f"{_INPUTS}!$B${RATE_FIRST}:$B${RATE_LAST}"

    # --- C 추정 등급표
    RC = RATE_LAST + 3
    section(wsI, f"A{RC}", "C. " + ("추정 정확도 등급 (AACE 18R-97 준용)" if LANG == "ko" else "Estimate Accuracy Class (AACE 18R-97 style)"))
    header_row(wsI, RC + 1, list("ABCD"), ["Class", "Maturity", "Low side", "High side"])
    classes = [(5, "Concept (ROM) — 0–2% defined", -0.50, 1.00), (4, "Feasibility — 1–15%", -0.30, 0.50), (3, "Budgetary — 10–40%", -0.20, 0.30), (2, "Control — 30–75%", -0.15, 0.20), (1, "Definitive — 65–100%", -0.10, 0.15)]
    CLS_FIRST = RC + 2
    for i, (cl, nm, lo, hi) in enumerate(classes):
        r = CLS_FIRST + i
        put(wsI, f"A{r}", cl, f_bold, None, None, center); put(wsI, f"B{r}", nm); put(wsI, f"C{r}", lo, f_input, None, PCT); put(wsI, f"D{r}", hi, f_input, None, PCT)
    CLS_LAST = CLS_FIRST + 4

    # --- D 결제 비율
    RD = CLS_LAST + 3
    section(wsI, f"A{RD}", "D. " + ("결제 비율 (합계 100%)" if LANG == "ko" else "Payment Split (% of presented price)"))
    header_row(wsI, RD + 1, list("ABCD"), ["#", L("milestone"), L("trigger"), L("pct")])
    PAY_FIRST = RD + 2
    for i, p in enumerate(pays):
        r = PAY_FIRST + i
        put(wsI, f"A{r}", i + 1, f_bold, None, None, center); put(wsI, f"B{r}", LS(p["name"]), f_input); put(wsI, f"C{r}", LS(p["trigger"]), f_input); put(wsI, f"D{r}", float(p["pct"]), f_input, fill_input, PCT)
    PAY_LAST = PAY_FIRST + len(pays) - 1
    put(wsI, f"C{PAY_LAST+1}", "Check (must be 100%)", f_bold, fill_total); put(wsI, f"D{PAY_LAST+1}", f"=SUM(D{PAY_FIRST}:D{PAY_LAST})", f_bold, fill_total, PCT)
    PAYCHK = f"{_INPUTS}!$D${PAY_LAST+1}"

    wsI.freeze_panes = "A4"

    # ============================================================ WBS (엔진 B)
    wsW = wb.create_sheet(SN("wbs")); wsW.sheet_view.showGridLines = False
    put(wsW, "A1", (SN("wbs") + " — 단계 → 작업 → 역할 × 시간 × 단가" if LANG == "ko" else "WBS — Phase → Task → Role × Hours × Rate"), f_title, bord=False)
    put(wsW, "A2", L("legend") + ("  · 포함=N 이면 선택 항목으로 합계에서 제외" if LANG == "ko" else "  · In-Scope=N marks optional items excluded from totals"), f_small, bord=False)
    header_row(wsW, 4, list("ABCDEFGHIJ"), [L("wbs_no"), L("phase"), L("task"), L("deliverable"), L("role_code"), L("role"), L("hours"), L("rate"), L("cost"), L("in_scope")], [8, 30, 42, 46, 10, 34, 9, 13, 14, 10])
    dvYN = DataValidation(type="list", formula1='"Y,N"'); wsW.add_data_validation(dvYN)
    dvRole = DataValidation(type="list", formula1=f"={RATE_CODES}"); wsW.add_data_validation(dvRole)
    W_FIRST = 5; counters = {}
    for i, w in enumerate(wbs):
        r = W_FIRST + i; pid = w["phase"]; counters[pid] = counters.get(pid, 0) + 1
        put(wsW, f"A{r}", f"{pid}.{counters[pid]}", f_bold, None, None, center)
        put(wsW, f"B{r}", phase_name[pid], f_input); put(wsW, f"C{r}", LS(w["task"]), f_input); put(wsW, f"D{r}", LS(w.get("deliverable", "")), f_input)
        put(wsW, f"E{r}", w["role"], f_input, fill_input, None, center)
        put(wsW, f"F{r}", f'=IFERROR(INDEX({RATE_NAMES},MATCH(E{r},{RATE_CODES},0)),"?")', f_link)
        put(wsW, f"G{r}", w["hours"], f_input, fill_input, HRS, right)
        put(wsW, f"H{r}", f'=IFERROR(INDEX({RATE_VALS},MATCH(E{r},{RATE_CODES},0)),0)', f_link, None, MONEY2)
        put(wsW, f"I{r}", f"=G{r}*H{r}", f_base, None, MONEY); put(wsW, f"J{r}", "Y" if w.get("in_scope", True) else "N", f_input, fill_input, None, center)
        dvYN.add(f"J{r}"); dvRole.add(f"E{r}")
    W_LAST = W_FIRST + len(wbs) - 1; W_SPARE = W_LAST + 20
    for r in range(W_LAST + 1, W_SPARE + 1):
        put(wsW, f"F{r}", f'=IF(E{r}="","",IFERROR(INDEX({RATE_NAMES},MATCH(E{r},{RATE_CODES},0)),"?"))', f_link)
        put(wsW, f"H{r}", f'=IF(E{r}="","",IFERROR(INDEX({RATE_VALS},MATCH(E{r},{RATE_CODES},0)),0))', f_link, None, MONEY2)
        put(wsW, f"I{r}", f'=IF(G{r}="","",G{r}*H{r})', f_base, None, MONEY)
        for col in "ABCDEGJ": put(wsW, f"{col}{r}", None, f_input)
        dvYN.add(f"J{r}"); dvRole.add(f"E{r}")
    TR = W_SPARE + 1
    put(wsW, f"A{TR}", L("total") + " (in-scope)", f_bold, fill_total)
    for col in "BCDEFJ": put(wsW, f"{col}{TR}", None, f_bold, fill_total)
    put(wsW, f"G{TR}", f'=SUMIFS(G{W_FIRST}:G{W_SPARE},J{W_FIRST}:J{W_SPARE},"Y")', f_bold, fill_total, HRS)
    put(wsW, f"H{TR}", f'=IFERROR(I{TR}/G{TR},0)', f_bold, fill_total, MONEY2)
    put(wsW, f"I{TR}", f'=SUMIFS(I{W_FIRST}:I{W_SPARE},J{W_FIRST}:J{W_SPARE},"Y")', f_bold, fill_total, MONEY)
    put(wsW, f"A{TR+1}", L("optional"), f_bold, fill_total)
    for col in "BCDEFHJ": put(wsW, f"{col}{TR+1}", None, f_bold, fill_total)
    put(wsW, f"G{TR+1}", f'=SUMIFS(G{W_FIRST}:G{W_SPARE},J{W_FIRST}:J{W_SPARE},"N")', f_bold, fill_total, HRS)
    put(wsW, f"I{TR+1}", f'=SUMIFS(I{W_FIRST}:I{W_SPARE},J{W_FIRST}:J{W_SPARE},"N")', f_bold, fill_total, MONEY)
    wsW.freeze_panes = "C5"
    W_PH = f"{_WBS}!$B${W_FIRST}:$B${W_SPARE}"; W_ROLE = f"{_WBS}!$E${W_FIRST}:$E${W_SPARE}"; W_HRS = f"{_WBS}!$G${W_FIRST}:$G${W_SPARE}"; W_COST = f"{_WBS}!$I${W_FIRST}:$I${W_SPARE}"; W_INC = f"{_WBS}!$J${W_FIRST}:$J${W_SPARE}"

    # ============================================================ DirectCosts
    wsD = wb.create_sheet(SN("direct")); wsD.sheet_view.showGridLines = False
    put(wsD, "A1", (SN("direct") + " — 외부 비용 (사람 시간 아님)" if LANG == "ko" else "DIRECT COSTS — Pass-through items (no labor)"), f_title, bord=False)
    put(wsD, "A2", (f"단계 이름이 {SN('wbs')} 시트와 글자까지 같아야 집계됩니다" if LANG == "ko" else "Phase name must match the WBS phase text exactly"), f_small, bord=False)
    header_row(wsD, 4, list("ABCDEFGH"), ["#", L("phase"), L("item"), L("qty"), L("unit_cost"), L("amount"), L("in_scope"), L("notes")], [6, 30, 44, 7, 14, 14, 10, 40])
    dvYN2 = DataValidation(type="list", formula1='"Y,N"'); wsD.add_data_validation(dvYN2)
    D_FIRST = 5
    for i, d in enumerate(direct):
        r = D_FIRST + i
        put(wsD, f"A{r}", i + 1, f_bold, None, None, center); put(wsD, f"B{r}", phase_name[d["phase"]], f_input); put(wsD, f"C{r}", LS(d["item"]), f_input)
        put(wsD, f"D{r}", d["qty"], f_input, fill_input, HRS, right); put(wsD, f"E{r}", d["unit"], f_input, fill_input, MONEY)
        put(wsD, f"F{r}", f"=D{r}*E{r}", f_base, None, MONEY); put(wsD, f"G{r}", "Y" if d.get("in_scope", True) else "N", f_input, fill_input, None, center); put(wsD, f"H{r}", LS(d.get("note", "")), f_small)
        dvYN2.add(f"G{r}")
    D_LAST = D_FIRST + max(len(direct), 1) - 1; D_SPARE = D_LAST + 10
    for r in range(D_FIRST + len(direct), D_SPARE + 1):
        put(wsD, f"F{r}", f'=IF(D{r}="","",D{r}*E{r})', f_base, None, MONEY)
        for col in "ABCDEGH": put(wsD, f"{col}{r}", None, f_input)
        dvYN2.add(f"G{r}")
    DT = D_SPARE + 1
    put(wsD, f"A{DT}", L("total") + " (in-scope)", f_bold, fill_total)
    for col in "BCDEGH": put(wsD, f"{col}{DT}", None, f_bold, fill_total)
    put(wsD, f"F{DT}", f'=SUMIFS(F{D_FIRST}:F{D_SPARE},G{D_FIRST}:G{D_SPARE},"Y")', f_bold, fill_total, MONEY)
    wsD.freeze_panes = "C5"
    D_PH = f"{_DIRECT}!$B${D_FIRST}:$B${D_SPARE}"; D_AMT = f"{_DIRECT}!$F${D_FIRST}:$F${D_SPARE}"; D_INC = f"{_DIRECT}!$G${D_FIRST}:$G${D_SPARE}"
    DIRECT_TOTAL = f"{_DIRECT}!$F${DT}"


    # ============================================================ Rollup (엔진 B 집계)
    wsR = wb.create_sheet(SN("rollup")); wsR.sheet_view.showGridLines = False
    put(wsR, "A1", (SN("rollup") + " — 비용이 어디에 쓰이나" if LANG == "ko" else "ROLLUP — Where the money goes"), f_title, bord=False)
    section(wsR, "A4", "A. " + ("단계별 비용 (포함분)" if LANG == "ko" else "Cost by Phase (in-scope only)"))
    header_row(wsR, 5, list("ABCDEFGHI"), [L("phase"), L("hours"), L("labor"), L("direct"), L("contingency"), L("phase_total"), L("pct_total"), L("cumulative"), L("blended")], [36, 12, 16, 16, 16, 16, 10, 16, 14])
    main_phases = [p for p in phases if not p.get("optional")]
    R_FIRST = 6
    for i, p in enumerate(main_phases):
        r = R_FIRST + i
        put(wsR, f"A{r}", phase_name[p["id"]], f_input)
        put(wsR, f"B{r}", f'=SUMIFS({W_HRS},{W_PH},$A{r},{W_INC},"Y")', f_link, None, HRS)
        put(wsR, f"C{r}", f'=SUMIFS({W_COST},{W_PH},$A{r},{W_INC},"Y")', f_link, None, MONEY)
        put(wsR, f"D{r}", f'=SUMIFS({D_AMT},{D_PH},$A{r},{D_INC},"Y")', f_link, None, MONEY)
        put(wsR, f"E{r}", f'=C{r}*{META["Contingency % (on labor)"]}', f_base, None, MONEY)
        put(wsR, f"F{r}", f'=C{r}+D{r}+E{r}', f_bold, None, MONEY)
        put(wsR, f"G{r}", f'=IFERROR(F{r}/$F${R_FIRST+len(main_phases)},0)', f_base, None, PCT)
        put(wsR, f"H{r}", f'=SUM($F${R_FIRST}:F{r})', f_base, None, MONEY); put(wsR, f"I{r}", f'=IFERROR(C{r}/B{r},0)', f_base, None, MONEY2)
    R_LAST = R_FIRST + len(main_phases) - 1; RT = R_LAST + 1
    put(wsR, f"A{RT}", L("total"), f_bold, fill_total)
    for col, fmt in zip("BCDEFGI", [HRS, MONEY, MONEY, MONEY, MONEY, PCT, MONEY2]):
        fml = f"=IFERROR(C{RT}/B{RT},0)" if col == "I" else f"=SUM({col}{R_FIRST}:{col}{R_LAST})"
        put(wsR, f"{col}{RT}", fml, f_bold, fill_total, fmt)
    put(wsR, f"H{RT}", None, f_bold, fill_total)
    put(wsR, f"A{RT+1}", ("검사: 단계에 매핑되지 않은 WBS/실비" if LANG == "ko" else "Check: items not mapped to a phase above"), f_small, bord=False)
    put(wsR, f"C{RT+1}", f"={_WBS}!I{TR}-C{RT}", f_small, None, MONEY, bord=False); put(wsR, f"D{RT+1}", f"={DIRECT_TOTAL}-D{RT}", f_small, None, MONEY, bord=False)
    put(wsR, f"E{RT+1}", f'=IF(AND(ABS(C{RT+1})<0.5,ABS(D{RT+1})<0.5),"{L("check_ok")}","{L("check_bad")}")', f_bold, bord=False)
    CHECK = f"{_ROLLUP}!$E${RT+1}"
    RO = RT + 4
    section(wsR, f"A{RO}", "B. " + ("역할별 인건비" if LANG == "ko" else "Labor by Role"))
    header_row(wsR, RO + 1, list("ABCDE"), [L("role_code"), L("role"), L("hours"), L("cost"), L("pct")])
    RO_FIRST = RO + 2
    for i in range(len(roles)):
        r = RO_FIRST + i
        put(wsR, f"A{r}", f"={_INPUTS}!A{RATE_FIRST+i}", f_link, None, None, center); put(wsR, f"B{r}", f"={_INPUTS}!B{RATE_FIRST+i}", f_link)
        put(wsR, f"C{r}", f'=SUMIFS({W_HRS},{W_ROLE},$A{r},{W_INC},"Y")', f_link, None, HRS); put(wsR, f"D{r}", f'=SUMIFS({W_COST},{W_ROLE},$A{r},{W_INC},"Y")', f_link, None, MONEY)
        put(wsR, f"E{r}", f'=IFERROR(D{r}/$D${RO_FIRST+len(roles)},0)', f_base, None, PCT)
    RO_LAST = RO_FIRST + len(roles) - 1; ROT = RO_LAST + 1
    put(wsR, f"A{ROT}", L("total"), f_bold, fill_total); put(wsR, f"B{ROT}", None, f_bold, fill_total)
    put(wsR, f"C{ROT}", f"=SUM(C{RO_FIRST}:C{RO_LAST})", f_bold, fill_total, HRS); put(wsR, f"D{ROT}", f"=SUM(D{RO_FIRST}:D{RO_LAST})", f_bold, fill_total, MONEY); put(wsR, f"E{ROT}", f"=SUM(E{RO_FIRST}:E{RO_LAST})", f_bold, fill_total, PCT)
    SU = ROT + 3
    section(wsR, f"A{SU}", "C. " + ("요약" if LANG == "ko" else "Summary"))
    sum_rows = [
        (L("labor_in"), f"=C{RT}", MONEY), (L("direct"), f"=D{RT}", MONEY), (L("contingency"), f"=E{RT}", MONEY),
        (L("subtotal"), f"=SUM(B{SU+1}:B{SU+3})", MONEY), (L("tax"), f"=B{SU+4}*{META['Sales Tax / VAT %']}", MONEY),
        (L("engineB"), f"=B{SU+4}", MONEY),
        (L("optional"), f"={_WBS}!I{TR+1}+SUMIFS({D_AMT},{D_INC},\"N\")", MONEY),
        (L("maint"), f"=C{RT}*{META['Annual Maintenance % of build labor']}", MONEY),
        (L("total_hours"), f"=B{RT}", HRS), (L("blended"), f"=I{RT}", MONEY2),
    ]
    SUMROW = {}
    for i, (k, fml, fmt) in enumerate(sum_rows):
        r = SU + 1 + i; bold = (k == L("engineB"))
        put(wsR, f"A{r}", k, f_bold if bold else f_base, fill_total if bold else None); put(wsR, f"B{r}", fml, f_bold if bold else f_base, fill_total if bold else None, fmt)
        SUMROW[k] = f"{_ROLLUP}!$B${r}"
    B_PRICE = SUMROW[L("engineB")]; HOURS_REF = SUMROW[L("total_hours")]; BLEND_REF = SUMROW[L("blended")]
    OPT_REF = SUMROW[L("optional")]; MAINT_REF = SUMROW[L("maint")]; LABOR_REF = SUMROW[L("labor_in")]
    ch = BarChart(); ch.type = "bar"; ch.grouping = "stacked"; ch.overlap = 100; ch.title = L("where")
    ch.add_data(Reference(wsR, min_col=3, max_col=5, min_row=5, max_row=R_LAST), titles_from_data=True); ch.set_categories(Reference(wsR, min_col=1, min_row=R_FIRST, max_row=R_LAST))
    for s, colr in zip(ch.series, ["2A78D6", "EB6834", "1BAF7A"]): s.graphicalProperties.solidFill = colr; s.graphicalProperties.line.solidFill = "FFFFFF"
    ch.y_axis.majorGridlines = None; ch.x_axis.scaling.orientation = "maxMin"; ch.legend.position = "b"; ch.height = 9; ch.width = 20
    wsR.add_chart(ch, "K5")
    pie = PieChart(); pie.title = L("role"); pie.add_data(Reference(wsR, min_col=4, min_row=RO + 1, max_row=RO_LAST), titles_from_data=True); pie.set_categories(Reference(wsR, min_col=2, min_row=RO_FIRST, max_row=RO_LAST))
    pie.dataLabels = DataLabelList(); pie.dataLabels.showPercent = True; pie.height = 9; pie.width = 14; wsR.add_chart(pie, f"K{RO}")
    wsR.freeze_panes = "A6"

    # ============================================================ Reconcile
    wsX = wb.create_sheet(SN("reconcile")); wsX.sheet_view.showGridLines = False
    put(wsX, "A1", (SN("reconcile") + " — 산정 금액과 목표 가격 대조 → 제시 가격" if LANG == "ko" else "RECONCILE — Calculated price vs target → presented price"), f_title, bord=False)
    wsX.column_dimensions["A"].width = 46; wsX.column_dimensions["B"].width = 20; wsX.column_dimensions["C"].width = 60
    header_row(wsX, 3, list("ABC"), [L("item"), L("amount"), L("notes")])
    TGT = META["Target Price (blank = none)"]; SEL = META["Presented Price Source (B/T)"]; CONT = META["Contingency % (on labor)"]
    xrows = [
        (L("engineB"), f"={B_PRICE}", ("Σ(시간 × 단가) + 실비 + 예비비 — 세전" if LANG == "ko" else "Σ(hours × rate) + direct + contingency — pre-tax"), MONEY),
        (L("target"), f'=IF({TGT}="","",{TGT})', (f"{SN('inputs')} 시트에서 입력(세전). 없으면 빈칸" if LANG == "ko" else "From Inputs (pre-tax); blank if none"), MONEY),
        (("제시 가격 선택 (B/T)" if LANG == "ko" else "Presented source (B/T)"), f"={SEL}", ("B = 산정 금액 · T = 목표 가격" if LANG == "ko" else "B = calculated · T = target"), None),
        (L("presented"), '=IF(AND(B6="T",B5<>""),B5,B4)', (f"{SN('cover')}·{SN('payments')} 시트가 이 값을 씁니다" if LANG == "ko" else "Used by Cover and Payments"), MONEY),
        (("목표 대비 산정 금액 차이" if LANG == "ko" else "Calculated vs target"), '=IF(B5="","",B4/B5-1)', ("+ 이면 산정 금액이 목표보다 높습니다" if LANG == "ko" else "Positive = calculated above target"), PCT),
        (("목표를 맞추는 혼합 단가" if LANG == "ko" else "Blended rate that hits target"), f'=IF(B5="","",(B5-{DIRECT_TOTAL})/(1+{CONT})/{HOURS_REF})', ("단가를 바꿔 맞출 때의 값입니다. 작업 시간은 그대로 둡니다" if LANG == "ko" else "Rate lever — do not shave hours"), MONEY2),
        (("목표를 맞추는 시간 (현재 단가)" if LANG == "ko" else "Hours that hit target (current rates)"), f'=IF(B5="","",(B5-{DIRECT_TOTAL})/(1+{CONT})/{BLEND_REF})', (f"범위를 줄여 맞출 때의 값입니다. 뺄 작업은 {SN('wbs')} 시트에서 정합니다" if LANG == "ko" else "Scope lever — decide which WBS tasks to drop"), HRS),
        (L("engineB_cal"), f"=({LABOR_REF}+{SUMROW[L('contingency')]})*{CALIB_REF}+{DIRECT_TOTAL}", (f"과거 실적 보정 계수({SN('inputs')} 시트)를 곱한 참고값입니다. 작업 시간은 그대로입니다" if LANG == "ko" else "Reference value using the calibration factor in Inputs; WBS hours unchanged"), MONEY),
    ]
    for i, (k, fml, note, fmt) in enumerate(xrows):
        r = 4 + i; bold = (k == L("presented"))
        put(wsX, f"A{r}", k, f_bold if bold else f_base, fill_total if bold else fill_sub); put(wsX, f"B{r}", fml, f_bold if bold else f_base, fill_total if bold else None, fmt); put(wsX, f"C{r}", note, f_small)
    PRESENTED = f"{_RECONCILE}!$B$7"; CAL_CELL = f"{_RECONCILE}!$B$11"
    put(wsX, "A13", (f"목표 가격에 맞출 때는 작업 시간을 줄이지 않습니다. 단가를 바꾸거나 범위를 줄이고({SN('wbs')} 시트의 포함 칸을 N으로), 무엇을 바꿨는지 견적서에 적습니다." if LANG == "ko" else "Rule: never shave hours silently to hit a target. Change rate (transparent) or scope (WBS in-scope = N), and say so in the estimate."), f_small, bord=False)

    # ============================================================ Payments
    wsP = wb.create_sheet(SN("payments")); wsP.sheet_view.showGridLines = False
    put(wsP, "A1", L("payment").upper() + " — " + ("마일스톤 기준" if LANG == "ko" else "milestone-based"), f_title, bord=False)
    header_row(wsP, 4, list("ABCDEFG"), ["#", L("milestone"), L("trigger"), L("pct"), L("amount"), L("week"), L("expected")], [6, 30, 56, 11, 16, 14, 16])
    P_FIRST = 5
    for i, p in enumerate(pays):
        r = P_FIRST + i
        put(wsP, f"A{r}", f"={_INPUTS}!A{PAY_FIRST+i}", f_link, None, None, center); put(wsP, f"B{r}", f"={_INPUTS}!B{PAY_FIRST+i}", f_link); put(wsP, f"C{r}", f"={_INPUTS}!C{PAY_FIRST+i}", f_link)
        put(wsP, f"D{r}", f"={_INPUTS}!D{PAY_FIRST+i}", f_link, None, PCT); put(wsP, f"E{r}", f"=D{r}*{PRESENTED}", f_base, None, MONEY)
        put(wsP, f"F{r}", int(p.get("week", 0)), f_input, fill_input, HRS, right); put(wsP, f"G{r}", f"={META['Project Start Date']}+F{r}*7", f_base, None, DATE)
    P_LAST = P_FIRST + len(pays) - 1; PT = P_LAST + 1
    put(wsP, f"B{PT}", L("total"), f_bold, fill_total); put(wsP, f"D{PT}", f"=SUM(D{P_FIRST}:D{P_LAST})", f_bold, fill_total, PCT); put(wsP, f"E{PT}", f"=SUM(E{P_FIRST}:E{P_LAST})", f_bold, fill_total, MONEY)
    for col in "ACFG": put(wsP, f"{col}{PT}", None, f_bold, fill_total)
    for i, t in enumerate(terms.get("payment", [])): put(wsP, f"B{PT+2+i}", "• " + LS(t), f_base, bord=False)

    # ============================================================ Terms
    wsT = wb.create_sheet(SN("terms")); wsT.sheet_view.showGridLines = False
    put(wsT, "A1", ("가정 · 제외 · 조건" if LANG == "ko" else "ASSUMPTIONS, EXCLUSIONS & TERMS"), f_title, bord=False)
    wsT.column_dimensions["A"].width = 4; wsT.column_dimensions["B"].width = 120
    blocks = [("assumptions", ("A. 가정 — 이 가격의 전제", "A. Assumptions")), ("exclusions", ("B. 제외 — 별도 견적", "B. Exclusions")),
              ("change", ("C. 변경 관리", "C. Change control")), ("acceptance", ("D. 검수 기준", "D. Acceptance criteria")), ("warranty", ("E. 보증·지식재산·비밀유지", "E. Warranty, IP & confidentiality"))]
    r = 3
    for key, (ko, en) in blocks:
        section(wsT, f"A{r}", ko if LANG == "ko" else en if LANG == "en" else f"{en} / {ko}"); r += 1
        for it in terms.get(key, []):
            put(wsT, f"A{r}", "•", f_base, None, None, center, bord=False); put(wsT, f"B{r}", LS(it), f_input, None, None, left, bord=False); wsT.row_dimensions[r].height = 30; r += 1
        r += 1

    # ============================================================ Cover
    wsC = wb.create_sheet(SN("cover"), 0); wsC.sheet_view.showGridLines = False
    for col, w in zip("ABCDEFGH", [3, 36, 16, 16, 16, 16, 16, 3]): wsC.column_dimensions[col].width = w
    put(wsC, "B2", L("title"), f_title, bord=False); put(wsC, "B3", f"={META['Project']}", Font(name=FONT, size=12, color="333333"), bord=False)
    # 견적 정확도 — 입력값 C 표(등급별 하한·상한)를 그대로 보여 준다. 범위가 비대칭이라 ±N% 한 값으로 줄이지 않는다
    _CLS_M = f'MATCH({META["Estimate Class (1–5)"]},{_INPUTS}!$A${CLS_FIRST}:$A${CLS_LAST},0)'
    _CLS_RANGE = f'TEXT(INDEX({_INPUTS}!$C${CLS_FIRST}:$C${CLS_LAST},{_CLS_M}),"0%")&" ~ +"&TEXT(INDEX({_INPUTS}!$D${CLS_FIRST}:$D${CLS_LAST},{_CLS_M}),"0%")'
    _CLS_TXT = (f'={_CLS_RANGE}&" (등급 "&{META["Estimate Class (1–5)"]}&")"' if LANG != "en"
                else f'="Class "&{META["Estimate Class (1–5)"]}&" — "&INDEX({_INPUTS}!$B${CLS_FIRST}:$B${CLS_LAST},{_CLS_M})')
    labels = [(L("prepared_for"), f"={META['Client']}", None), (L("prepared_by"), f"={META['Vendor']}", None), (L("est_date"), f"={META['Estimate Date']}", DATE),
              (L("valid_until"), f"={META['Estimate Date']}+{META['Valid For (days)']}", DATE), (L("pricing_model"), f"={META['Pricing Model']}", None),
              (L("est_class"), _CLS_TXT, None)]
    for i, (k, v, fmt) in enumerate(labels):
        r = 5 + i; put(wsC, f"B{r}", k, f_bold, bord=False); c = put(wsC, f"C{r}", v, f_dark, bord=False, align=Alignment(horizontal="left")); wsC.merge_cells(f"C{r}:G{r}")
        if fmt: c.number_format = fmt
    LOW = f'{PRESENTED}*(1+INDEX({_INPUTS}!$C${CLS_FIRST}:$C${CLS_LAST},MATCH({META["Estimate Class (1–5)"]},{_INPUTS}!$A${CLS_FIRST}:$A${CLS_LAST},0)))'
    HIGH = f'{PRESENTED}*(1+INDEX({_INPUTS}!$D${CLS_FIRST}:$D${CLS_LAST},MATCH({META["Estimate Class (1–5)"]},{_INPUTS}!$A${CLS_FIRST}:$A${CLS_LAST},0)))'
    mfmt = '₩#,##0' if CUR == "KRW" else '$#,##0'
    cards = [(L("total_investment"), f"={PRESENTED}", MONEY, f_big), (L("range"), f'=TEXT({LOW},"{mfmt}")&" – "&TEXT({HIGH},"{mfmt}")', None, Font(name=FONT, size=12, bold=True, color="0B3A6E")),
             (L("total_hours"), f"={HOURS_REF}", HRS, f_big), (L("duration"), f'=TEXT({META["Project Start Date"]},"yyyy-mm-dd")&" ~ "&TEXT({_PAYMENTS}!G{P_LAST},"yyyy-mm-dd")&CHAR(10)&"≈ "&{_PAYMENTS}!F{P_LAST}&" wk"', None, Font(name=FONT, size=11, bold=True, color="0B3A6E"))]
    for (title, v, fmt, fnt), (c1, c2) in zip(cards, [("B", "C"), ("D", "D"), ("E", "E"), ("F", "G")]):
        wsC.merge_cells(f"{c1}12:{c2}12"); wsC.merge_cells(f"{c1}13:{c2}14")
        put(wsC, f"{c1}12", title, Font(name=FONT, size=8, bold=True, color="52514E"), fill_card, None, center, bord=False)
        put(wsC, f"{c1}13", v, fnt, fill_card, fmt, center, bord=False)
        for rr in (12, 13, 14):
            for col in range(ord(c1), ord(c2) + 1): wsC[f"{chr(col)}{rr}"].fill = fill_card
    wsC.row_dimensions[13].height = 26; wsC.row_dimensions[14].height = 26
    conv = f'{PRESENTED}/{META["FX Rate (KRW per USD)"]}' if CUR == "KRW" else f'{PRESENTED}*{META["FX Rate (KRW per USD)"]}'
    ofmt = '$#,##0' if CUR == "KRW" else '₩#,##0'
    put(wsC, "B15", f'="≈ "&TEXT({conv},"{ofmt}")&" @ "&TEXT({META["FX Rate (KRW per USD)"]},"#,##0")&" KRW/USD   ·   {L("blended")} "&TEXT({BLEND_REF},"{mfmt}")&"/hr"', f_small, bord=False)
    if float(M.get("tax", 0.0)) > 0:
        put(wsC, "B16", f'="{("부가세" if LANG == "ko" else "VAT" if LANG == "en" else "VAT / 부가세")} "&TEXT({META["Sales Tax / VAT %"]},"0%")&": "&TEXT({PRESENTED}*{META["Sales Tax / VAT %"]},"{mfmt}")&"   ·   {L("after_tax")}: "&TEXT({PRESENTED}*(1+{META["Sales Tax / VAT %"]}),"{mfmt}")', f_small, bord=False)
    section(wsC, "B17", L("where"))
    header_row(wsC, 18, list("BCDEFG"), [L("phase"), L("hours"), L("labor"), L("direct"), L("contingency"), L("phase_total")])
    for i in range(len(main_phases)):
        r = 19 + i; src = R_FIRST + i
        for col, scol, fmt, fnt in zip("BCDEFG", "ABCDEF", [None, HRS, MONEY, MONEY, MONEY, MONEY], [f_dark, f_dark, f_dark, f_dark, f_dark, f_bold]):
            put(wsC, f"{col}{r}", f"={_ROLLUP}!{scol}{src}", fnt, None, fmt)
    r = 19 + len(main_phases); C_TOT = r
    put(wsC, f"B{r}", L("total"), f_bold, fill_total)
    for col, scol, fmt in zip("CDEFG", "BCDEF", [HRS, MONEY, MONEY, MONEY, MONEY]): put(wsC, f"{col}{r}", f"={_ROLLUP}!{scol}{RT}", f_bold, fill_total, fmt)
    put(wsC, f"B{r+1}", f'="{L("optional")}: "&TEXT({OPT_REF},"{mfmt}")&"   ·   {L("maint")}: "&TEXT({MAINT_REF},"{mfmt}")', f_small, bord=False)
    ch2 = BarChart(); ch2.type = "bar"; ch2.grouping = "stacked"; ch2.overlap = 100; ch2.title = L("where")
    ch2.add_data(Reference(wsR, min_col=3, max_col=5, min_row=5, max_row=R_LAST), titles_from_data=True); ch2.set_categories(Reference(wsR, min_col=1, min_row=R_FIRST, max_row=R_LAST))
    for s, colr in zip(ch2.series, ["2A78D6", "EB6834", "1BAF7A"]): s.graphicalProperties.solidFill = colr; s.graphicalProperties.line.solidFill = "FFFFFF"
    ch2.y_axis.majorGridlines = None; ch2.x_axis.scaling.orientation = "maxMin"; ch2.legend.position = "b"; ch2.height = 7.5; ch2.width = 17.5
    wsC.add_chart(ch2, f"B{C_TOT+3}")
    PY = C_TOT + 20
    section(wsC, f"B{PY}", L("payment"))
    header_row(wsC, PY + 1, list("BCDEFG"), [L("milestone"), L("pct"), L("amount"), L("expected"), L("trigger"), ""]); wsC.merge_cells(f"F{PY+1}:G{PY+1}")
    for i in range(len(pays)):
        r = PY + 2 + i; src = P_FIRST + i
        put(wsC, f"B{r}", f"={_PAYMENTS}!B{src}", f_dark); put(wsC, f"C{r}", f"={_PAYMENTS}!D{src}", f_dark, None, PCT); put(wsC, f"D{r}", f"={_PAYMENTS}!E{src}", f_dark, None, MONEY)
        put(wsC, f"E{r}", f"={_PAYMENTS}!G{src}", f_dark, None, DATE); put(wsC, f"F{r}", f"={_PAYMENTS}!C{src}", f_small, None, None, left); wsC.merge_cells(f"F{r}:G{r}"); wsC.row_dimensions[r].height = 28
    r = PY + 2 + len(pays)
    put(wsC, f"B{r+1}", (f"가정·제외·변경·검수·보증은 {SN('terms')} 시트에 있습니다" if LANG == "ko" else "See Terms sheet for assumptions, exclusions, change control, acceptance and warranty."), f_small, bord=False)
    SG = r + 3
    put(wsC, f"B{SG}", L("accepted_by"), f_bold, bord=False); put(wsC, f"E{SG}", L("submitted_by"), f_bold, bord=False)
    put(wsC, f"B{SG+1}", L("name_title") + ": ____________________________", f_base, bord=False); put(wsC, f"E{SG+1}", L("name_title") + ": ____________________________", f_base, bord=False)
    put(wsC, f"B{SG+2}", L("sig_date") + ": _________________________", f_base, bord=False); put(wsC, f"E{SG+2}", L("sig_date") + ": _________________________", f_base, bord=False)
    wsC.print_area = f"A1:H{SG+3}"; wsC.page_setup.orientation = "portrait"; wsC.page_setup.fitToWidth = 1; wsC.page_setup.fitToHeight = 1; wsC.sheet_properties.pageSetUpPr.fitToPage = True

    # ============================================================ Guide
    wsG = wb.create_sheet(SN("guide")); wsG.sheet_view.showGridLines = False
    wsG.column_dimensions["A"].width = 22; wsG.column_dimensions["B"].width = 110
    put(wsG, "A1", "읽는 방법 — SW 개발비 견적서", f_title, bord=False)
    sI, sW, sD, sR, sX, sP, sT, sC = (SN(k) for k in ("inputs", "wbs", "direct", "rollup", "reconcile", "payments", "terms", "cover"))
    guide = [
        ("한눈에", f"작업마다 시간 × 역할 단가를 곱해 인건비를 내고, 실비와 예비비(인건비의 일정 비율)를 더한 것이 산정 금액입니다. 정해 둔 예산(목표 가격)이 있으면 {sX} 시트에서 둘을 비교해 제시 가격을 정합니다. {sC}는 제시 가격을 보여 주고, 부가세는 따로 한 줄로 적습니다."),
        ("색 규칙", "파란 글씨 = 입력 · 노란 배경 = 핵심 입력 · 검은 글씨 = 수식 · 초록 = 다른 시트에서 가져온 값"),
        (sI, "A 프로젝트·통화·환율·예비비·세금·실적 보정 계수·목표 가격·제시 가격 선택  B 역할별 단가표(시장 단가 열 = 단가 근거)  C 견적 정확도 등급  D 결제 비율"),
        (sW, "단계 → 작업 → 완료 기준 → 역할 → 시간 순서입니다. 단가와 금액은 자동으로 계산됩니다. 포함 칸이 N이면 선택 항목이라 합계에서 빠집니다. 아래에 빈 행 20줄이 있습니다"),
        (sD, f"사람 시간이 아닌 외부 비용입니다. 단계 이름이 {sW} 시트와 글자까지 같아야 합니다({sR} 시트 검사 줄이 OK인지 확인)"),
        (sR, "단계별·역할별 금액 합계와 차트, 요약입니다"),
        (sX, "산정 금액과 목표 가격을 비교합니다. 목표 가격이 있으면 그 금액에 맞추려면 단가가 얼마여야 하는지, 시간이 얼마여야 하는지를 참고로 계산합니다. 작업 시간은 줄이지 않습니다"),
        (f"{sP} · {sT}", f"결제 비율은 {sI} 시트에서, 금액은 제시 가격에서 나옵니다. {sT} 시트는 이 프로젝트에 맞춰 쓴 조건입니다"),
        ("확인할 곳", f"{sI} 시트 D 표의 결제 합계가 100%인지, {sR} 시트 검사 줄이 OK인지 두 곳만 보면 됩니다"),
    ]
    for i, (k, v) in enumerate(guide):
        r = 3 + i; put(wsG, f"A{r}", k, f_bold, fill_sub, None, Alignment(vertical="top", wrap_text=True)); put(wsG, f"B{r}", v, f_base, None, None, left); wsG.row_dimensions[r].height = 44

    os.makedirs(out_dir, exist_ok=True)
    xlsx_path = os.path.join(out_dir, base + ".xlsx"); wb.save(xlsx_path)

    # ============================================================ 파이썬 거울 계산 (검증·HTML 용)
    rates = {ro["code"]: float(ro["rate"]) for ro in roles}; rnames = {ro["code"]: LS(ro["name"]) for ro in roles}
    rows = [dict(phase=w["phase"], task=LS(w["task"]), deliv=LS(w.get("deliverable", "")), role=w["role"], roleName=rnames[w["role"]], hours=float(w["hours"]), rate=rates[w["role"]], cost=float(w["hours"]) * rates[w["role"]], inScope=bool(w.get("in_scope", True))) for w in wbs]
    drows = [dict(phase=d["phase"], item=LS(d["item"]), qty=float(d["qty"]), unit=float(d["unit"]), amount=float(d["qty"]) * float(d["unit"]), inScope=bool(d.get("in_scope", True)), note=LS(d.get("note", ""))) for d in direct]
    cont = float(M.get("contingency", 0.10)); tax = float(M.get("tax", 0.0))
    ph = []
    for p in main_phases:
        lab = sum(r["cost"] for r in rows if r["phase"] == p["id"] and r["inScope"]); hrs = sum(r["hours"] for r in rows if r["phase"] == p["id"] and r["inScope"])
        dc = sum(d["amount"] for d in drows if d["phase"] == p["id"] and d["inScope"])
        ph.append(dict(id=p["id"], name=phase_name[p["id"]], hours=hrs, labor=lab, direct=dc, cont=lab * cont, total=lab + dc + lab * cont))
    labor = sum(p["labor"] for p in ph); dsum = sum(d["amount"] for d in drows if d["inScope"]); csum = labor * cont; hours = sum(p["hours"] for p in ph)
    if abs(sum(p["direct"] for p in ph) - dsum) > 0.5 or abs(sum(r["cost"] for r in rows if r["inScope"]) - labor) > 0.5:
        raise SystemExit("spec error: WBS/direct item references a phase that is not in phases[] (or is optional)")
    B = labor + dsum + csum  # 세전. 세금은 Cover 에 별도 줄
    calib = float(M.get("hours_calibration", 1.0))
    B_cal = (labor + csum) * calib + dsum
    tgt = M.get("target_price"); sel = M.get("present", "B")
    presented = tgt if (sel == "T" and tgt) else B
    cls = {c[0]: (c[2], c[3]) for c in classes}[int(M.get("est_class", 3))]
    byrole = [dict(code=ro["code"], name=rnames[ro["code"]], rate=rates[ro["code"]], bench=[ro.get("bench_lo"), ro.get("bench_hi")], hours=sum(r["hours"] for r in rows if r["role"] == ro["code"] and r["inScope"]), cost=sum(r["cost"] for r in rows if r["role"] == ro["code"] and r["inScope"])) for ro in roles]
    payl = [dict(name=LS(p["name"]), trigger=LS(p["trigger"]), pct=float(p["pct"]), amount=float(p["pct"]) * presented, week=int(p.get("week", 0)), date=(start_date + timedelta(days=7 * int(p.get("week", 0)))).isoformat()) for p in pays]
    computed = dict(
        meta=dict(lang=LANG, currency=CUR, fx=fx, vendor=VENDOR_TXT, client=CLIENT_TXT, project=LS(M["project"]), estimate_date=M["estimate_date"], valid_until=(est_date + timedelta(days=int(M.get("valid_days", 30)))).isoformat(), pricing_model=PM_TXT, est_class=int(M.get("est_class", 3)), class_range=cls, start_date=M["start_date"], present=sel, target=tgt),
        summary=dict(labor=labor, direct=dsum, contingency=csum, tax=presented * tax, after_tax=presented * (1 + tax), engineB=B, engineB_cal=B_cal, calibration=calib, presented=presented, low=presented * (1 + cls[0]), high=presented * (1 + cls[1]), hours=hours, blended=(labor / hours if hours else 0), optional=sum(r["cost"] for r in rows if not r["inScope"]) + sum(d["amount"] for d in drows if not d["inScope"]), maintenance=labor * float(M.get("maintenance", 0.18)), other_currency=(presented / fx if CUR == "KRW" else presented * fx), contingency_pct=cont, tax_pct=tax),
        phases=ph, roles=byrole, wbs=rows, direct=drows, payments=payl, phase_names=phase_name, optional_phases=[p["id"] for p in phases if p.get("optional")],
        terms={k: [LS(x) for x in terms.get(k, [])] for k in ["assumptions", "exclusions", "change", "acceptance", "warranty", "payment"]},
        cells=dict(presented=PRESENTED, engineB=B_PRICE, hours=HOURS_REF, check=CHECK, paycheck=PAYCHK, engineB_cal=CAL_CELL),
    )
    with open(os.path.join(out_dir, base + ".computed.json"), "w", encoding="utf-8") as fh: json.dump(computed, fh, ensure_ascii=False, indent=1)
    write_html(computed, os.path.join(out_dir, base + ".html"))
    return xlsx_path


# ---------------------------------------------------------------- HTML 미리보기
def write_html(C, path):
    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview_template.html")
    with open(tpl_path, encoding="utf-8") as fh: tpl = fh.read()
    labels = {k: L(k) for k in T}
    out = tpl.replace("/*__DATA__*/", "const C=" + json.dumps(C, ensure_ascii=False) + ";\nconst LBL=" + json.dumps(labels, ensure_ascii=False) + ";")
    with open(path, "w", encoding="utf-8") as fh: fh.write(out)


if __name__ == "__main__":
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    spec_path, out_dir = sys.argv[1], sys.argv[2]
    base = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else os.path.splitext(os.path.basename(spec_path))[0]
    with open(spec_path, encoding="utf-8") as fh: spec = json.load(fh)
    p = build(spec, out_dir, base)
    print("saved", p)
