#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make-doc 견적서 검증기(옛 /app-estimate) — 통합문서를 LibreOffice 로 재계산하고, 수식 오류·검사 줄·파이썬 거울값과 대조한다.

사용법:
  python3 verify_estimate.py <estimate.xlsx> [<estimate.computed.json>]

종료코드(기계가 읽는 자리):
  0 = 통과 (시트 이름 일치 · 계약조건 어미 · 수식 오류 0 · 결제 합계 100% · 단계 매핑 OK · 거울값 일치)
  1 = 실패 (위 중 하나라도 어긋남 — 본문에 어디가 어긋났는지 인쇄)
  2 = 모름 (LibreOffice 를 쓸 수 없어 재계산하지 못함 — 통과로 치지 않는다)

재계산된 값은 원본 xlsx 에 다시 써 넣는다(캐시값 포함 → 미리보기 앱에서도 숫자가 보인다).
"""
import json, os, re, shutil, subprocess, sys, tempfile

def find_soffice():
    for c in ["soffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice", "/opt/homebrew/bin/soffice", "libreoffice"]:
        p = shutil.which(c) or (c if os.path.exists(c) else None)
        if p:
            # brew 래퍼가 깨진 경우(앱 없음)를 걸러낸다
            try:
                r = subprocess.run([p, "--version"], capture_output=True, text=True, timeout=60)
                if r.returncode == 0: return p
            except Exception: pass
    return None

def recalc(xlsx):
    so = find_soffice()
    if not so: return None
    work = tempfile.mkdtemp(prefix="app-estimate-")
    prof = os.path.join(work, "profile"); outd = os.path.join(work, "out"); os.makedirs(outd)
    r = subprocess.run([so, f"-env:UserInstallation=file://{prof}", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", outd, xlsx], capture_output=True, text=True, timeout=300)
    out = os.path.join(outd, os.path.basename(xlsx))
    if r.returncode != 0 or not os.path.exists(out): return None
    return out

def main():
    if len(sys.argv) < 2: print(__doc__); return 2
    xlsx = sys.argv[1]; cj = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(xlsx)[0] + ".computed.json"
    from openpyxl import load_workbook
    rec = recalc(xlsx)
    if rec is None:
        print(json.dumps({"status": "unknown", "reason": "LibreOffice unavailable — formulas not recalculated"}, ensure_ascii=False)); return 2
    wb = load_workbook(rec, data_only=True)
    errs = []
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and re.match(r"#(REF|NAME|VALUE|DIV|N/A|NUM|NULL)", c.value): errs.append(f"{ws.title}!{c.coordinate}={c.value}")
    problems = []
    if errs: problems.append({"formula_errors": errs[:50], "count": len(errs)})
    if os.path.exists(cj):
        C = json.load(open(cj, encoding="utf-8")); cells = C["cells"]
        # 시트 이름은 생성기와 같은 표(SHEET)로 확인한다 — 이름을 바꾸면 여기도 함께 따라간다
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from build_estimate import SHEET, sheet_name
        lang = C.get("meta", {}).get("lang", "ko")
        missing = [sheet_name(k, lang) for k in SHEET if sheet_name(k, lang) not in wb.sheetnames]
        if missing: problems.append({"missing_sheets": missing, "found": wb.sheetnames})
        # 계약조건 문장 어미 — 합니다체나 명사형만(평서체 "~한다/~했다" 금지, spec_format.md terms)
        if lang != "en":
            flat = [s for v in C.get("terms", {}).values() for s in v]
            plain = [s for s in flat if re.search(r"(?<!니)다\.?$", s.strip().split(" / ")[-1])]
            if plain: problems.append({"terms_plain_style": plain})
        def val(ref):
            sh, addr = ref.rsplit("!", 1); return wb[sh.strip("'").replace("''", "'")][addr.replace("$", "")].value
        checks = {"presented": C["summary"]["presented"], "engineB": C["summary"]["engineB"], "hours": C["summary"]["hours"]}
        if "engineB_cal" in cells and "engineB_cal" in C["summary"]: checks["engineB_cal"] = C["summary"]["engineB_cal"]
        for k, exp in checks.items():
            got = val(cells[k])
            if got is None or abs(float(got) - float(exp)) > max(1.0, abs(exp) * 1e-6): problems.append({"mismatch": k, "excel": got, "python": exp})
        chk = val(cells["check"]); pay = val(cells["paycheck"])
        if not (isinstance(chk, str) and chk.startswith("OK")): problems.append({"phase_mapping": chk})
        if pay is None or abs(float(pay) - 1.0) > 1e-9: problems.append({"payment_split_sum": pay})
    else:
        problems.append({"warning": f"computed.json not found: {cj} (mirror comparison skipped)"})
    # 재계산본(캐시값 포함)으로 원본을 바꿔 둔다 — 수식은 그대로 보존된다
    shutil.copyfile(rec, xlsx)
    status = "pass" if not problems else "fail"
    print(json.dumps({"status": status, "problems": problems, "recalculated_into": xlsx}, ensure_ascii=False, indent=1, default=str))
    return 0 if status == "pass" else 1

if __name__ == "__main__":
    sys.exit(main())
