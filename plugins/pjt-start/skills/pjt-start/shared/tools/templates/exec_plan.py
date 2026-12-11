#!/usr/bin/env python3
"""실행계획(G0.5) 엔진 — 엑셀 '구현현황' 시트 ↔ EXECUTION_PLAN.yaml 동기화.

신규 프로젝트에 벤더링되는 자기완결 스크립트(외부 의존성: openpyxl만).
pyyaml에 의존하지 않도록, 본 스크립트가 emit하는 제한적 YAML만 직접 파싱한다.

소유권 모델(충돌 방지):
  · 계획 단계 = 엑셀이 주인.  init(yaml초안→시트) → 사람이 시트 검토·수정 → export(시트→yaml 확정)
  · 구현 단계 = yaml이 주인.  status/evidence는 yaml에서 갱신 → sync로 엑셀에 되반영(사용자 요청 시)

목표↔현황 강제(관계 SSoT):
  각 작업은 기여하는 S6.구현목표 완성기준ID를 'criteria_ref' 필드로 참조한다(예 M5,M7).
  export가 verify_coverage를 하드 게이트로 실행 — 고아 완성기준·고아 작업·없는 참조·단계
  불일치가 있으면 확정(yaml 생성)을 거부한다. → "목표 정의 → 그 목표 기준 계획 관리" 강제.

서브커맨드:
  init     <xlsx> <yaml>   yaml 초안을 '구현현황' 시트로 렌더(드롭다운 포함). 사람 검토용.
  export   <xlsx> <yaml>   '구현현황' 시트 → EXECUTION_PLAN.yaml 생성(확정 시, 엑셀=주인). 커버리지 게이트.
  sync     <xlsx> <yaml>   yaml의 진척(status/evidence)을 엑셀에 되반영 + DoD 검증 실행 + drift 경고.
                           (heavy / 사용자 요청 시 = /plan-sync 가 호출)
  check    <xlsx> <yaml>   읽기 전용. 진척 요약 + drift + 커버리지 경고(명령 미실행). hook 호출. 항상 exit 0.
  coverage <xlsx> <yaml>   읽기 전용. 완성기준별 기여 작업·진척 롤업 + 정합 판정(위반 시 exit 1).

검증방법(method): auto(검증명령 실행) | manual(사람 판정)
상태(status):     todo | doing | done | blocked
"""
import sys, os, re, subprocess

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.utils import get_column_letter
except ModuleNotFoundError:
    sys.stderr.write("[exec_plan] openpyxl 필요: pip install openpyxl\n")
    sys.exit(2)

SHEET = "S11.구현현황"   # 실행계획(G0.5)의 산출 시트 (S8~S10=스키마 → 구현현황은 S11)
# (yaml key, 엑셀 헤더, 구조필드 여부)  — 구조필드는 drift 비교 대상, 진척필드(status/evidence)는 되반영 대상
FIELDS = [
    ("id",           "단계ID",        True),
    ("phase",        "Phase",         True),   # 제품 단계(v1…) — S6 완성기준 단계와 정합
    ("work",         "업무항목",      True),
    ("input",        "입력산출물",    True),
    ("tech",         "기술노선",      True),
    ("dod",          "완성기준(DoD)", True),
    ("criteria_ref", "기여 완성기준", True),   # 이 작업이 기여하는 S6 완성기준 ID 목록(예 M5,M7) — 관계 SSoT
    ("method",       "검증방법",      True),
    ("verify",       "검증명령",      True),
    ("major",        "주요",          True),
    ("status",       "상태",          False),
    ("evidence",     "증빙",          False),
    ("req_id",       "요구사항ID",    True),
]
KEYS = [f[0] for f in FIELDS]
HEADERS = [f[1] for f in FIELDS]
STRUCT_KEYS = [f[0] for f in FIELDS if f[2] and f[0] not in ("major",)]  # major는 bool 별도 비교
STATUS_OPTS = ["todo", "doing", "done", "blocked"]
METHOD_OPTS = ["auto", "manual"]
MAJOR_OPTS = ["Y", "N"]
CENTER_KEYS = {"id", "phase", "criteria_ref", "method", "major", "status"}  # 중앙정렬 컬럼(나머지=wrap)
CRITERIA_SHEET = "S6.구현목표"  # 완성기준(목표)의 출처 — verify_coverage 입력

# ---------- 제한적 YAML I/O (본 스크립트가 쓴 것만 파싱) ----------

def _yesc(s):
    return str(s).replace("\\", "\\\\").replace('"', '\\"')

def dump_yaml(records, path):
    lines = [
        "# EXECUTION_PLAN.yaml — 실행계획 단일 출처(SSoT, 구현 단계).",
        "# 직접 편집보다 엑셀 '구현현황' 시트 + /plan-sync 사용을 권장.",
        "# method: auto(verify 명령 실행) | manual(사람 판정)   status: todo|doing|done|blocked",
    ]
    for rec in records:
        first = True
        for k in KEYS:
            v = rec.get(k, "")
            if k == "major":
                val = "true" if v in (True, "true", "Y", "y") else "false"
            else:
                val = '"%s"' % _yesc("" if v is None else v)
            prefix = "- " if first else "  "
            lines.append("%s%s: %s" % (prefix, k, val))
            first = False
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

def _yparse_val(raw):
    raw = raw.strip()
    if raw == "" :
        return ""
    if raw in ("true", "false"):
        return raw == "true"
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        body = raw[1:-1]
        out, i = [], 0
        while i < len(body):
            ch = body[i]
            if ch == "\\" and i + 1 < len(body):
                nxt = body[i + 1]
                out.append('"' if nxt == '"' else "\\" if nxt == "\\" else nxt)
                i += 2
            else:
                out.append(ch); i += 1
        return "".join(out)
    return raw

def load_yaml(path):
    records, cur = [], None
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.rstrip("\n")
            if not s.strip() or s.lstrip().startswith("#"):
                continue
            stripped = s.lstrip()
            is_item = stripped.startswith("- ")
            kv = stripped[2:] if is_item else stripped
            if ":" not in kv:
                continue
            key, _, val = kv.partition(":")
            key = key.strip()
            if is_item:
                cur = {}
                records.append(cur)
            if cur is None:
                cur = {}; records.append(cur)
            cur[key] = _yparse_val(val)
    return records

# ---------- 엑셀 시트 ----------

NAVY = "1F3A5F"; YELLOW = "FFF6CC"; GREY = "F2F2F2"
# 그룹(단계ID 접두, 예 G1-1→G1)별 연한 색 밴드 — 관련 작업을 시각 분리(첫 등장 순서로 배정)
GROUP_PALETTE = ["EAF2FB", "EAF6EC", "FEF6E4", "FBEAEA", "F2EAFB", "E6F5F7", "FBEFE4", "EDEDED"]
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
CENTER = Alignment(horizontal="center", vertical="center")
WRAP = Alignment(wrap_text=True, vertical="top")
H_FONT = Font(name="맑은 고딕", size=10, bold=True, color="FFFFFF")
B_FONT = Font(name="맑은 고딕", size=10, color="222222")

def _col(key):
    return KEYS.index(key) + 1

def group_of(rec_id):
    """단계ID 접두 = 그룹 (예 'G1-1' → 'G1'). 범용 'X-n' id에도 동작."""
    return str(rec_id or "").split("-", 1)[0]

def build_group_colors(records):
    """그룹 → 색. 첫 등장 순서로 팔레트를 배정(결정적·순서 보존)."""
    colors, n = {}, 0
    for r in records:
        g = group_of(r.get("id"))
        if g and g not in colors:
            colors[g] = GROUP_PALETTE[n % len(GROUP_PALETTE)]; n += 1
    return colors

def _rec_to_row(rec):
    out = []
    for k in KEYS:
        v = rec.get(k, "")
        if k == "major":
            out.append("Y" if v in (True, "true", "Y", "y") else "N")
        else:
            out.append("" if v is None else v)
    return out

def render_sheet(xlsx, records):
    """yaml 레코드를 '구현현황' 시트로 렌더(기존 시트 있으면 교체). init/sync 공용 기반."""
    wb = openpyxl.load_workbook(xlsx)
    if SHEET in wb.sheetnames:
        del wb[SHEET]
    s = wb.create_sheet(SHEET)
    s.sheet_view.showGridLines = False
    widths = [12, 8, 28, 22, 20, 30, 16, 12, 26, 7, 12, 24, 12]
    for j, (h, w) in enumerate(zip(HEADERS, widths), 1):
        c = s.cell(1, j, h)
        c.fill = PatternFill("solid", fgColor=NAVY); c.font = H_FONT
        c.alignment = CENTER; c.border = BORDER
        s.column_dimensions[get_column_letter(j)].width = w
    s.row_dimensions[1].height = 24
    s.freeze_panes = "A2"

    dv_status = DataValidation(type="list", formula1='"%s"' % ",".join(STATUS_OPTS),
                               allow_blank=False, showErrorMessage=True)
    dv_method = DataValidation(type="list", formula1='"%s"' % ",".join(METHOD_OPTS),
                               allow_blank=False, showErrorMessage=True)
    dv_major = DataValidation(type="list", formula1='"%s"' % ",".join(MAJOR_OPTS),
                              allow_blank=False, showErrorMessage=True)
    for dv in (dv_status, dv_method, dv_major):
        s.add_data_validation(dv)

    gcolors = build_group_colors(records)  # 그룹별 색 밴드
    row = 2
    for rec in records:
        fill = PatternFill("solid", fgColor=gcolors.get(group_of(rec.get("id")), "FFFFFF"))
        for j, val in enumerate(_rec_to_row(rec), 1):
            c = s.cell(row, j, val)
            c.border = BORDER; c.font = B_FONT
            c.alignment = CENTER if KEYS[j - 1] in CENTER_KEYS else WRAP
            c.fill = fill
        dv_status.add(s.cell(row, _col("status")))
        dv_method.add(s.cell(row, _col("method")))
        dv_major.add(s.cell(row, _col("major")))
        s.row_dimensions[row].height = 40
        row += 1
    return wb, s

def read_sheet(xlsx):
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    if SHEET not in wb.sheetnames:
        return []
    s = wb[SHEET]
    recs = []
    for r in range(2, s.max_row + 1):
        if not s.cell(r, 1).value:
            continue
        rec = {}
        for j, k in enumerate(KEYS, 1):
            v = s.cell(r, j).value
            if k == "major":
                rec[k] = str(v).strip().upper() == "Y"
            else:
                rec[k] = "" if v is None else str(v).strip()
        recs.append(rec)
    return recs

# ---------- drift / 검증 ----------

def find_drift(sheet_recs, yaml_recs):
    """구조필드 불일치(id 기준) 탐지. (msg list 반환)"""
    msgs = []
    sx = {r["id"]: r for r in sheet_recs if r.get("id")}
    yx = {r["id"]: r for r in yaml_recs if r.get("id")}
    for i in set(sx) - set(yx):
        msgs.append("엑셀에만 있음: %s" % i)
    for i in set(yx) - set(sx):
        msgs.append("yaml에만 있음: %s" % i)
    for i in set(sx) & set(yx):
        for k in STRUCT_KEYS:
            if str(sx[i].get(k, "")) != str(yx[i].get(k, "")):
                msgs.append("구조 불일치 %s.%s: 엑셀=%r yaml=%r"
                            % (i, k, sx[i].get(k, ""), yx[i].get(k, "")))
        if bool(sx[i].get("major")) != bool(yx[i].get("major")):
            msgs.append("구조 불일치 %s.major: 엑셀=%s yaml=%s"
                        % (i, sx[i].get("major"), yx[i].get("major")))
    return msgs

def run_verify(records):
    """done + method=auto 항목의 verify 명령 실행. (mismatch msg list)"""
    msgs = []
    for r in records:
        if r.get("status") == "done" and r.get("method") == "auto" and (r.get("verify") or "").strip():
            cmd = r["verify"]
            try:
                rc = subprocess.run(cmd, shell=True, timeout=600,
                                    capture_output=True, text=True).returncode
            except Exception as e:  # noqa: BLE001 — 원본 메시지 노출(가드레일)
                msgs.append("%s 검증 실행 실패: %s" % (r["id"], e))
                continue
            if rc != 0:
                msgs.append("%s done 표시인데 검증 실패(exit %d): %s" % (r["id"], rc, cmd))
    return msgs

# ---------- 목표(S6)↔현황 커버리지 강제 ----------

def parse_refs(rec):
    """criteria_ref 문자열 → 완성기준 ID 목록. 구분자 , · / 공백 허용."""
    raw = str(rec.get("criteria_ref", "") or "")
    return [t.strip() for t in re.split(r"[,·/\s]+", raw) if t.strip()]

def norm_phase(p):
    """단계 표기 정규화 — 'v1(MVP)'·'v1 (MVP)' → 'v1' (S6 라벨 ↔ 작업 phase 비교용)."""
    return re.split(r"[（(\s]", str(p or "").strip(), maxsplit=1)[0]

def read_criteria(xlsx):
    """S6.구현목표 → {완성기준ID: {"phase":…, "judge":…}}. 단계는 빈칸 이어받기."""
    if not xlsx or not os.path.exists(xlsx):
        return {}
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    if CRITERIA_SHEET not in wb.sheetnames:
        return {}
    s = wb[CRITERIA_SHEET]
    hdr = {str(s.cell(1, c).value).strip(): c
           for c in range(1, s.max_column + 1) if s.cell(1, c).value}
    def col(*names):
        for n in names:
            for h, c in hdr.items():
                if h.startswith(n):
                    return c
        return None
    # 머리글이 「Phase」인 S6 도 있다 — 「단계」만 찾으면 모든 완성기준의 단계가 빈칸이 된다(2026-11-30 Web_Example 실측).
    c_ph, c_id, c_jd = col("단계", "Phase"), col("완성기준ID", "완성기준"), col("판정")
    if not c_id:
        return {}
    out, cur_ph = {}, ""
    for r in range(2, s.max_row + 1):
        ph = s.cell(r, c_ph).value if c_ph else None
        cur_ph = str(ph).strip() if ph not in (None, "") else cur_ph
        cid = s.cell(r, c_id).value
        if not cid:
            continue
        out[str(cid).strip()] = {
            "phase": norm_phase(cur_ph),        # 정규화(v1(MVP)→v1) — 작업 phase와 직접 비교
            "phase_label": cur_ph,              # 원본 라벨(표시용)
            "judge": str(s.cell(r, c_jd).value).strip() if c_jd and s.cell(r, c_jd).value else "",
        }
    return out

def verify_coverage(sheet_recs, criteria):
    """목표↔현황 양방향 정합 검증. 문제 msg 목록 반환(빈 목록 = 건전).

    현황이 실제 인스턴스화한 단계(task_phases)에 대해서만 판정한다(§4-1 '현재 Phase 범위만').
    """
    msgs = []
    if not criteria:
        msgs.append("완성기준(S6.구현목표)을 읽지 못함 — 커버리지 검증 불가.")
        return msgs
    task_phases = {norm_phase(r.get("phase")) for r in sheet_recs if r.get("phase", "").strip()}
    covered = {}  # cid -> [task id]
    for r in sheet_recs:
        rid, rph = r.get("id", "?"), norm_phase(r.get("phase"))
        refs = parse_refs(r)
        if not refs:
            msgs.append("고아 작업(기여 완성기준 없음): %s" % rid)
            continue
        if not rph:
            msgs.append("Phase 미지정 작업: %s" % rid)
        for ref in refs:
            covered.setdefault(ref, []).append(rid)
            if ref not in criteria:
                msgs.append("없는 완성기준 참조: %s → %s" % (rid, ref))
            elif rph and criteria[ref]["phase"] != rph:
                msgs.append("단계 불일치: %s(%s) → %s(%s)"
                            % (rid, rph, ref, criteria[ref]["phase"]))
    for cid, meta in criteria.items():
        if meta["phase"] in task_phases and cid not in covered:
            msgs.append("고아 완성기준(덮는 작업 없음): %s [%s]" % (cid, meta["phase"]))
    return msgs

def coverage_rollup(sheet_recs, criteria):
    """완성기준별 [기여 작업 · done/total] 집계 라인 목록(현황 단계에 속한 완성기준만)."""
    task_phases = {norm_phase(r.get("phase")) for r in sheet_recs if r.get("phase", "").strip()}
    by_crit = {}  # cid -> [(task id, status)]
    for r in sheet_recs:
        for ref in parse_refs(r):
            by_crit.setdefault(ref, []).append((r.get("id", "?"), r.get("status", "todo")))
    lines = []
    for cid, meta in criteria.items():
        if meta["phase"] not in task_phases:
            continue
        tasks = by_crit.get(cid, [])
        done = sum(1 for _, st in tasks if st == "done")
        ids = ",".join(t for t, _ in tasks) if tasks else "—(고아)"
        lines.append("%s [%s] %d/%d done · %s" % (cid, meta["phase"], done, len(tasks), ids))
    return lines

def summary(records):
    n = len(records)
    by = {k: 0 for k in STATUS_OPTS}
    for r in records:
        by[r.get("status", "todo")] = by.get(r.get("status", "todo"), 0) + 1
    return "구현현황 %d/%d done · doing %d · blocked %d · todo %d" % (
        by.get("done", 0), n, by.get("doing", 0), by.get("blocked", 0), by.get("todo", 0))

# ---------- 서브커맨드 ----------

def cmd_init(xlsx, yml):
    recs = load_yaml(yml) if os.path.exists(yml) else []
    wb, _ = render_sheet(xlsx, recs)
    wb.save(xlsx)
    print("[init] '%s' 시트 렌더 완료 (%d행) → %s" % (SHEET, len(recs), xlsx))
    print("       엑셀에서 검토·수정 후 'export'로 yaml 확정하세요.")

def cmd_export(xlsx, yml):
    recs = read_sheet(xlsx)
    if not recs:
        sys.stderr.write("[export] '%s' 시트가 비었습니다. init 먼저.\n" % SHEET); sys.exit(1)
    # ── 강제 게이트: 목표(S6)↔현황 관계가 깨진 계획은 확정 불가 ──
    cov = verify_coverage(recs, read_criteria(xlsx))
    if cov:
        sys.stderr.write("❌ [export] 목표↔현황 커버리지 위반 — 확정(yaml 생성) 중단:\n")
        for m in cov:
            sys.stderr.write("   - " + m + "\n")
        sys.stderr.write("   → S6 완성기준/S11 기여 완성기준을 맞춘 뒤 다시 export 하세요.\n")
        sys.exit(1)
    dump_yaml(recs, yml)
    print("[export] %s ← '%s' 시트 %d행 (엑셀=주인 확정본) · 목표 커버리지 ✓" % (yml, SHEET, len(recs)))

def cmd_sync(xlsx, yml):
    yrecs = load_yaml(yml)
    srecs = read_sheet(xlsx)
    drift = find_drift(srecs, yrecs)
    if drift:
        print("⚠ [sync] 구조 drift 감지(엑셀≠yaml):")
        for m in drift:
            print("   - " + m)
        print("   → 구조 변경은 재승인(export) 대상입니다. 진척만 되반영합니다.")
    # 진척 되반영: yaml(주인)의 status/evidence를 엑셀에 기록
    wb, _ = render_sheet(xlsx, yrecs)
    try:
        wb.save(xlsx)
    except PermissionError:
        sys.stderr.write("⚠ [sync] 엑셀이 열려있어 저장 실패. 닫고 다시 /plan-sync 하세요.\n")
        sys.exit(1)
    vmsgs = run_verify(yrecs)
    print("[sync] 엑셀 되반영 완료. " + summary(yrecs))
    if vmsgs:
        print("⚠ DoD 검증 경고:")
        for m in vmsgs:
            print("   - " + m)

def cmd_check(xlsx, yml):
    if not os.path.exists(yml):
        print("[check] EXECUTION_PLAN.yaml 없음 — 실행계획 미수립(G0.5 이전).")
        return
    yrecs = load_yaml(yml)
    print(summary(yrecs))
    if os.path.exists(xlsx):
        drift = find_drift(read_sheet(xlsx), yrecs)
        if drift:
            print("⚠ 엑셀↔yaml drift %d건. /plan-sync 권장." % len(drift))
        cov = verify_coverage(yrecs, read_criteria(xlsx))
        if cov:
            print("⚠ 목표↔현황 커버리지 위반 %d건(export 차단 대상):" % len(cov))
            for m in cov[:5]:
                print("   - " + m)
        else:
            print("목표 커버리지 ✓ (S6 완성기준 전부 현황 작업이 덮음)")

def cmd_coverage(xlsx, yml):
    """읽기전용: 목표(S6)↔현황 커버리지 상세 롤업 + 정합 판정. 위반 시 exit 1."""
    recs = read_sheet(xlsx) if os.path.exists(xlsx) else load_yaml(yml)
    crit = read_criteria(xlsx)
    print("── 목표별 커버리지(완성기준 → 기여 작업 · 진척) ──")
    for line in coverage_rollup(recs, crit):
        print("  " + line)
    cov = verify_coverage(recs, crit)
    if cov:
        print("\n❌ 관계 위반 %d건:" % len(cov))
        for m in cov:
            print("   - " + m)
        sys.exit(1)
    print("\n✓ 목표↔현황 양방향 정합(고아 완성기준·고아 작업·댕글링·단계불일치 0)")

def main():
    if len(sys.argv) < 4:
        sys.stderr.write(__doc__ + "\n사용: exec_plan.py {init|export|sync|check|coverage} <xlsx> <yaml>\n")
        sys.exit(2)
    sub, xlsx, yml = sys.argv[1], sys.argv[2], sys.argv[3]
    table = {"init": cmd_init, "export": cmd_export, "sync": cmd_sync,
             "check": cmd_check, "coverage": cmd_coverage}
    if sub not in table:
        sys.stderr.write("알 수 없는 서브커맨드: %s\n" % sub); sys.exit(2)
    if sub == "check":
        try:
            cmd_check(xlsx, yml)
        except Exception as e:  # hook은 항상 비차단(경고형)
            sys.stderr.write("[check] 경고: %s\n" % e)
        sys.exit(0)
    table[sub](xlsx, yml)

if __name__ == "__main__":
    main()
