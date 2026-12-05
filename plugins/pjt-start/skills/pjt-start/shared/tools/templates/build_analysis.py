#!/usr/bin/env python3
"""MANUAL.xlsx — 분석 산출 시트 빌드·표준화·검증 일원화 (generic 템플릿).

흩어져 휘발하던 ad-hoc 엑셀 스크립트를 한 파일로 통합한다. pjt-start 2-1에서 프로젝트 `scripts/`로 벤더링.
  · 데이터 SSoT = 엑셀 시트 내용(분석 과정에서 채워짐). 이 스크립트는 *표준 스타일·구조·검증·안내 갱신*만.
  · generic 양식(안내·S1·S2 최초 생성)·안내 상태 갱신은 gen_analysis_xlsx.py 에 위임(호출).

기능:
  1) standardize() — 전 시트 공통: 세로 가운데 · 자동 너비(폭 100 초과만 줄바꿈) · 복수항목(1)2)3)) 줄바꿈
  2) style_outline() — 구현대상(S5): 레벨(대상/그룹/기능/시나리오) 색·아웃라인·들여쓰기 (그룹 인덱스로 색 순환 — 대상 무관)
  3) style_bands() — 시나리오(S4: 구분=케이스 음영)·구현목표(S6: 단계별 음영, 단계 자동 감지)
  4) verify() — 추적성(시나리오 관련기능 ↔ 구현대상 존재)·구현목표 첫 단계 커버리지 능동반증
  5) gen --update-status 호출 — 안내 상태 갱신

사용: python3 scripts/build_analysis.py [현재단계=1-2]
      python3 scripts/build_analysis.py --verify   # 읽기 전용 검증만(저장·안내 갱신 없음)
        종료코드 — 0 정합 · 1 어긋남 · **3 검사 못 한 것이 있음(통과 아님)**
프로젝트 특화가 필요하면(색 팔레트·검증 규칙) 아래 상수·함수만 보강한다.
"""
import sys, re, subprocess, os, glob
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

PATH  = "docs/pjt-start/MANUAL.xlsx"
# generic gen 도구 위치(벤더링 환경마다 다를 수 있어 자동 탐색 + 폴백)
_CANDS = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen_analysis_xlsx.py"),  # 함께 든 사본(스킬 안 shared/tools)
          os.path.expanduser("${CLAUDE_SKILL_DIR}/shared/tools/gen_analysis_xlsx.py")]
GEN = next((p for p in _CANDS if os.path.exists(p)), _CANDS[0])
# ⚠️ 플래그(`--verify`)는 단계가 아니다 — 2026-09-07 실측: `--verify` 가 단계명으로 읽혀
#    서식 저장·안내 재작성까지 돌았다. 「읽기 전용」이라 적힌 명령이 엑셀을 고쳤다.
_ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
STAGE = _ARGS[0] if _ARGS else "1-2"
VERIFY_ONLY = "--verify" in sys.argv
MAXW = 100
NAVY = "1F3A5F"
thin = Side(style="thin", color="C9C9C9"); BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
# 그룹 색 팔레트(8색 순환) — 대상 무관, 그룹 인덱스 기반
PALETTE = [("BDD7EE","DEEAF6"),("C6E0B4","E2EFDA"),("F8CBAD","FCE4D6"),("F4B6B6","FBE2E2"),
           ("D9C2E9","EAD9F5"),("B6DDD8","DBEEEB"),("FCE08A","FEF3C7"),("C7CEDB","E6EAF0")]
STAGE_TINTS = ["DCEBFB","E3F1DF","EFEFEF","FBF0E4","EAEAF5"]  # 단계별 음영 순환
SCEN_FILL = "F4F7FA"; CASE_FILL = "F2F4F7"
SHEET_IMPL = "S5.구현대상"; SHEET_SCEN = "S4.시나리오"; SHEET_GOAL = "S6.구현목표"
GAP_FILE = "docs/pjt-start/SCENARIO_GAP.txt"
COV_FILE = "docs/pjt-start/COVERAGE_GAP.txt"

# ── 검사 상태 규약 — PASS 0 · FAIL 1 · **SKIP 3** (2026-09-15) ──────────────
#  ★★ **SKIP 은 통과가 아니다.** 종전에는 시트·열이 없어 검사를 못 하면 «불일치 0건»을
#    돌려주었고, 종료코드만 보는 호출부(`/pjt-check` Step 0)는 그것을 **통과로 읽었다.**
#    ⚠️ 2026-09-15 실측 — 역방향·커버리지 둘 다 「검사하지 못했다」인데 exit 0 이었다.
#       그 사이에 금액 기능 둘(FN-D8-G6-F1·F2)이 **어느 여정에도 안 걸린 채** 지나갔다.
#    ★ 말로만 하는 경고는 파이프라인에서 사라진다 — **종료코드로 갈라야** 남는다.
SKIPS: list = []
# 마지막 검사가 본 공백 — `--seed-baselines` 가 이것으로 기준선을 «쓴다».
# ★ 사람이 화면 출력을 긁지 않게 한다 — 목록은 화면에서 잘리고, 잘린 줄 만큼 조용히 빠진다.
LAST: dict = {}



def expand_short(cell: str) -> str:
    """줄임 표기 「SC-D3·E2」의 E2 는 SC-E2 다 — 접두를 붙여 펼친다(2026-11-30 App_Example 실측: 거짓 여정 공백 3건)."""
    return " ".join(f"{m.group(1)}{t}" for m in re.finditer(r"\b([A-Z]+-)[\w.]+((?:\s*[·,]\s*[\w.]+(?![\w.-]))+)", cell)
                    for t in re.split(r"\s*[·,]\s*", m.group(2).strip(" ·,")) if t and "-" not in t)


if "--selftest" in sys.argv:
    for c, e in {"SC-D3·E2": "SC-E2", "SC-D4·E5·1·5 / SF-04": "SC-E5 SC-1 SC-5",
                 "J1,J3": "", "SC-a, SC-a2": "", "SC-0.5·1a": "SC-1a"}.items():
        assert expand_short(c) == e, (c, expand_short(c))
    print("build_analysis --selftest: 통과 — 줄임 표기 펼치기 5건")
    sys.exit(0)

def _baseline(path):
    """래칫 기준선 — 없으면 None(= 검사 불능). 빈 파일은 「공백 0 을 지킨다」는 뜻이라 set()."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return {ln.split("#")[0].strip() for ln in f} - {""}


# ── 종결 등재된 미검사 (2026-09-17) ───────────────────────────────────────────
#  ★ SKIP 은 통과가 아니다 — 그러나 **영원히 못 보는 검사를 매번 exit 3 으로 내면** 설계서를
#    건드리는 모든 커밋이 막히고, 그러면 훅을 끄거나 --no-verify 로 새게 된다(2026-09-17 실측:
#    Web_Example 는 S6 시트를 «만들지 않기로» 종결(2026-09-14)했는데 그 SKIP 이 매 커밋을 막았다).
#  ★ 그래서 **TRACE.yaml `unmeasured:` 에 종결 등재된 것만** 「등재 미검사」로 통과시키고,
#    등재 안 된 새 SKIP 은 그대로 exit 3 이다. 등재 = 사유·측정·결정이 적힌 자리이므로
#    「조용한 통과」가 아니라 「이름 붙은 미검사」다. 미검사의 정본은 TRACE.yaml 이다.
TRACE_FILE = os.environ.get("TRACE_FILE", "docs/pjt-start/TRACE.yaml")
REGISTERED: list = []

def _registered_tokens() -> list:
    """TRACE.yaml unmeasured[].what 에서 시트 토큰(S6.구현목표 …)과 원문을 뽑는다. pyyaml 비의존."""
    if not os.path.exists(TRACE_FILE):
        return []
    toks = []
    with open(TRACE_FILE, encoding="utf-8") as f:
        txt = f.read()
    m = re.search(r"^unmeasured:\n((?:[ \t]+.*\n?|\n)*)", txt, re.M)
    if not m:
        return []
    for w in re.findall(r"-\s*what:\s*[\"']?(.+?)[\"']?\s*$", m.group(1), re.M):
        toks.append(w.strip())
        toks += re.findall(r"S\d+\.[^\s()→,]+", w)
    return [t for t in toks if len(t) >= 3]

def _skip(msg: str) -> None:
    """검사 불능을 «기록하고» 알린다 — print 만 하면 호출부가 모른다."""
    if any(t in msg for t in _registered_tokens()):
        REGISTERED.append(msg)
        print(f"  ⚠ SKIP(등재 미검사 — {TRACE_FILE} unmeasured 종결) — {msg}")
        return
    SKIPS.append(msg)
    print(f"  ⚠ SKIP(통과 아님) — {msg}")

def _dw(s): return sum(2 if ord(c) > 0x2E80 else 1 for c in str(s))
def _lw(s): return max((_dw(ln) for ln in str(s).split("\n")), default=0)
def _gcol(idv):
    """그룹/기능 ID(예 D2-G3-F5) → 그룹 인덱스 기반 (헤더색, 기능색)."""
    m = re.search(r"-G(\d+)", str(idv))
    return PALETTE[(int(m.group(1)) - 1) % len(PALETTE)] if m else ("D9D9D9", "F2F2F2")

def break_items(t):
    if not isinstance(t, str) or not t.lstrip().startswith("1)"): return t
    pos = []; sf = t.find("1)") + 2; n = 2
    while True:
        i = t.find(f"{n})", sf)
        if i == -1: break
        pos.append(i); sf = i + len(f"{n})"); n += 1
    for i in sorted(pos, reverse=True):
        if i > 0 and t[i-1] != "\n": t = t[:i] + "\n" + t[i:]
    return t

def standardize(ws):
    # ※ 로 시작하는 전폭 주석 행 — 아래 너비 계산에서 뺀다
    note_rows = {r for r in range(1, ws.max_row + 1)
                 if isinstance(ws.cell(r, 1).value, str)
                 and ws.cell(r, 1).value.lstrip().startswith("※")}

    merged = set()
    for rng in ws.merged_cells.ranges:
        for r in range(rng.min_row, rng.max_row+1):
            for c in range(rng.min_col, rng.max_col+1): merged.add((r, c))
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str):
                nv = break_items(c.value)
                if nv != c.value: c.value = nv
    cm = {}
    for row in ws.iter_rows():
        for c in row:
            # ★ **전폭 주석(※)은 너비 계산에서 뺀다**(App_Example 에서 역류 · 2026-09-15).
            #   한 줄짜리 긴 주석이 A열에 있으면 그 열 하나가 통째로 부풀어 표가 읽히지 않는다.
            if c.row in note_rows or (c.row, c.column) in merged or c.value in (None, ""): continue
            L = get_column_letter(c.column); cm[L] = max(cm.get(L, 0), _lw(c.value))
    wrapcols = {L for L, w in cm.items() if w > MAXW}
    for L, w in cm.items():
        # ⚠️ **상한은 최종 폭에도 건다** — 종전에는 `w > MAXW` 일 때만 잘라, 여유(×1.15+2)를
        #    더한 뒤 MAXW 를 넘는 열이 남았다(App_Example 에서 역류 · 2026-09-15).
        ws.column_dimensions[L].width = min(w*1.15 + 2, MAXW)
    for row in ws.iter_rows():
        for c in row:
            a = c.alignment; L = get_column_letter(c.column)
            need = (isinstance(c.value, str) and "\n" in c.value) or (L in wrapcols)
            c.alignment = Alignment(horizontal=a.horizontal, vertical="center",
                                    wrap_text=need, indent=a.indent, text_rotation=a.text_rotation)

def style_outline(ws):
    ws.sheet_properties.outlinePr.summaryBelow = False
    WB = Font(name="맑은 고딕", size=10, bold=True, color="FFFFFF")
    GB = Font(name="맑은 고딕", size=10, bold=True, color="1F2A3A")
    BD = Font(name="맑은 고딕", size=10, color="222222")
    SC = Font(name="맑은 고딕", size=9, italic=True, color="555555")
    for r in range(2, ws.max_row+1):
        lvl = str(ws.cell(r, 1).value or "").strip(); idv = str(ws.cell(r, 2).value or "").strip()
        if lvl == "대상":      fill, font, out, ind = NAVY, WB, 0, 0
        elif lvl == "그룹":    fill, font, out, ind = _gcol(idv)[0], GB, 1, 1
        elif lvl == "기능":    fill, font, out, ind = _gcol(idv)[1], BD, 2, 2
        elif lvl == "시나리오": fill, font, out, ind = SCEN_FILL, SC, 3, 3
        else: continue
        for c in range(1, ws.max_column+1):
            cell = ws.cell(r, c); cell.fill = PatternFill("solid", fgColor=fill); cell.font = font
            a = cell.alignment
            cell.alignment = Alignment(horizontal=a.horizontal, vertical="center",
                                       wrap_text=a.wrap_text, indent=(ind if c == 3 else 0))
        ws.row_dimensions[r].outlineLevel = out

def style_bands(wb):
    if SHEET_SCEN in wb.sheetnames:
        s = wb[SHEET_SCEN]
        for r in range(2, s.max_row+1):
            if str(s.cell(r, 2).value or "").strip() == "케이스":
                for c in range(1, s.max_column+1):
                    s.cell(r, c).fill = PatternFill("solid", fgColor=CASE_FILL)
                    s.cell(r, c).font = Font(name="맑은 고딕", size=10, italic=True, color="333333")
    if SHEET_GOAL in wb.sheetnames:
        s = wb[SHEET_GOAL]
        order = []  # 등장 순서대로 단계 → 음영 인덱스
        for r in range(2, s.max_row+1):
            stg = str(s.cell(r, 1).value or "").strip()
            if not stg: continue
            if stg not in order: order.append(stg)
            tint = STAGE_TINTS[order.index(stg) % len(STAGE_TINTS)]
            for c in range(1, s.max_column+1):
                s.cell(r, c).fill = PatternFill("solid", fgColor=tint)

def _expand(txt):
    out = set()
    # ⚠️ `-G\d+` 는 **선택**이다 — 2단 ID(`D2-F1`)를 쓰는 프로젝트가 있다.
    #    G 를 필수로 두면 그런 곳에서 한 건도 안 뽑혀, 커버리지가 실제보다 훨씬 낮게 나온다
    #    (2026-09-14 실측: App_Example 14/25 · Web_Example 3/11 이 그 탓이었다).
    for tok in re.findall(r"[A-Z]\d+(?:-G\d+)?-F\d+(?:·F\d+)*", txt):
        parts = tok.split("·"); pref = parts[0].rsplit("-F", 1)[0]
        for p in parts: out.add(p if "-" in p else pref + "-" + p)
    # 범위 표기 (D1-G1-F1~F4) — 「부터 까지」를 편 수만큼 펼친다.
    for pre, a, b in re.findall(r"([A-Z]\d+(?:-G\d+)?)-F(\d+)\s*~\s*F?(\d+)", txt):
        for i in range(int(a), int(b) + 1):
            out.add(f"{pre}-F{i}")
    # 평면 ID (FN-001 · SC-001) — 계층 ID 를 안 쓰는 프로젝트의 표기.
    # ⚠️ 2026-09-14 Web_Example 실증으로 드러났다: 이 줄이 없으면 평면 ID 프로젝트에서
    #    **한 건도 뽑히지 않아** 유령 참조 비교가 빈 집합끼리 이뤄지고, 없는 FN-999 를
    #    넣어도 「✓ · exit 0」 이 나온다. 통과가 아니라 **아무것도 보지 않은 것**이다.
    out |= set(re.findall(r"(?:FN|SC)-\d+", txt))
    return out

def _header_row(ws, probe=6):
    """헤더 행 번호. 제목줄(병합 1칸)·빈 줄을 건너뛴다. 못 찾으면 None.

    ⚠️ 헤더를 1행으로 **가정**하면, 제목줄을 쓰는 엑셀에서 열을 못 찾고 그대로
       조용히 지나간다 — 2026-09-14 실측: 3개 프로젝트가 그 상태였고, 그 침묵이
       매 회차 「정합」의 근거로 쓰였다. 판정은 「비지 않은 칸이 2개 이상인 첫 행」.
    """
    for r in range(1, min(probe, ws.max_row) + 1):
        if sum(1 for c in range(1, ws.max_column + 1)
               if str(ws.cell(r, c).value or "").strip()) >= 2:
            return r
    return None


def _col(ws, hr, *keys):
    """헤더 행에서 keys 중 하나를 **부분일치**로 담은 첫 열. 없으면 None.

    부분일치인 이유: 헤더에 출처 태그가 붙는다(`기능 [←S5]` · `관련 기능 [→S5.구현대상]`).
    완전일치로 바꾸면 프로젝트마다 열을 못 찾는다.
    """
    if not hr:
        return None
    for c in range(1, ws.max_column + 1):
        h = str(ws.cell(hr, c).value or "")
        if any(k in h for k in keys):
            return c
    return None


def _expand_ctx(txt, known=None):
    """접두 생략·축약을 «왼쪽에서 본 접두»로 채워 읽는다(커버리지 전용).

    `D1-G1-F1~F4, G2-F1, G3-F2,F3` → D1-G1-F1..F4 · D1-G2-F1 · D1-G3-F2 · D1-G3-F3

    완성기준의 커버 칸은 사람이 손으로 적는 자리라 접두를 줄여 쓴다. 그것을 못 읽으면
    커버리지가 실제보다 훨씬 낮게 나오고(2026-09-14 실측: App_Example 4/18),
    그 숫자를 결함으로 세면 **오경보**가 된다.

    ⚠️ `known` 을 주면 **그 안에 실재하는 ID 만** 돌려준다. 승계는 «추측»이므로
       걸러내지 않으면 없는 ID 를 지어내 커버리지가 부풀고, 이번엔 반대로
       **거짓 안심**이 된다. 오경보보다 이쪽이 더 나쁘다 — 아무도 안 보게 되므로.
    ⚠️ S4↔S5 참조 검사에는 쓰지 않는다. 거기서는 «적힌 그대로»가 맞는지를 봐야 한다.
    """
    def _put(out, cur_d, cur_g, n, known):
        """한 칸을 채운다. 접두(D)가 안 보이면 **실재 목록에서 찾는다**.

        ⚠️ 접두를 «지어내지» 않는다 — `known` 에서 `-G?-F?` 로 끝나는 것을 찾아
           **유일할 때만** 받는다. 여럿이면 어느 대상인지 모르므로 버린다.
           완성기준 칸은 행마다 접두를 다시 적지 않아(첫 행에만 `D1-`), 행 단위로
           읽으면 승계가 끊긴다 — 그 빈자리를 추측이 아니라 **조회**로 메운다.
        """
        if cur_g is None:
            return
        if cur_d:
            out.add(f"{cur_d}-{cur_g}-F{n}"); return
        if known:
            cand = [k for k in known if k.endswith(f"-{cur_g}-F{n}")]
            if len(cand) == 1:
                out.add(cand[0])

    out, cur_d, cur_g, last_f = set(), None, None, None
    for m in re.finditer(r"D\d+|G\d+|~\s*F?\d+|F\d+", txt):
        tok = m.group()
        if tok.startswith("D"):
            cur_d, cur_g, last_f = tok, None, None
        elif tok.startswith("G"):
            cur_g, last_f = tok, None
        elif tok.startswith("~"):
            n = int(re.search(r"\d+", tok).group())
            if last_f is not None:
                for i in range(last_f + 1, n + 1):
                    _put(out, cur_d, cur_g, i, known)
                last_f = n
        else:
            n = int(tok[1:])
            _put(out, cur_d, cur_g, n, known)
            last_f = n
    return {x for x in out if x in known} if known is not None else out


def verify(wb) -> int:
    """엑셀 «내부» 정합. 반환값 = 어긋난 건수(0 이면 정합).

      ① S4 → S5  시나리오가 가리키는 기능이 실재하는가
      ② S5 → S4  기능이 가리키는 시나리오가 실재하는가
      ③ S6 → S5  이번 단계 완성기준이 그 단계 기능을 빠짐없이 덮는가

    ⚠️ **못 한 검사는 「못 했다」고 말한다.** 조용히 넘어가면 호출부는 「통과」로 읽는다.
       시트·헤더·열이 없는 것은 *정합*이 아니라 *미검사*다(§가드레일 「조용한 통과 금지」).
    ⚠️ 반환값을 주는 이유: print 만 하면 호출부가 결과를 몰라 게이트로 쓸 수 없다.
    """
    print("── 검증 ──")
    if SHEET_SCEN not in wb.sheetnames or SHEET_IMPL not in wb.sheetnames:
        _skip("시나리오/구현대상 시트가 없다")
        return 0
    s4, s5 = wb[SHEET_SCEN], wb[SHEET_IMPL]
    h4, h5 = _header_row(s4), _header_row(s5)
    if not h4 or not h5:
        _skip(f"헤더 행을 찾지 못했다(S4={h4} · S5={h5})")
        return 0

    # S5 기능 목록 — 「구분」·「레벨」이 '기능' 인 행의 ID.
    # ID 열 이름은 프로젝트마다 다르다(`ID` · `기능`) → 못 찾으면 구분열 바로 옆으로 본다.
    c_kind = _col(s5, h5, "구분", "레벨")
    c_fid = _col(s5, h5, "ID") or ((c_kind + 1) if c_kind else None)
    # ⚠️ 레벨 표기는 프로젝트마다 다르다 — 「대상/그룹/기능」(한글) 또는 「D/G/F」(약어).
    #    한쪽만 보면 다른 쪽에서 기능이 **0건**이 되고, 그러면 이어지는 검사가 전부
    #    빈 집합끼리의 비교가 된다(2026-09-14 실측: App_Example·App_Example).
    FUNC_LV = {"기능", "F"}
    funcs = set()
    if c_fid:
        for r in range(h5 + 1, s5.max_row + 1):
            if c_kind and str(s5.cell(r, c_kind).value or "").strip() not in FUNC_LV:
                continue
            v = str(s5.cell(r, c_fid).value or "").strip()
            if v and v != "None":
                funcs.add(v)
    n_bad = 0

    # ① S4 → S5
    c_rel = _col(s4, h4, "관련 기능", "기능")
    if c_rel and funcs:
        bad = {f for r in range(h4 + 1, s4.max_row + 1)
               for f in _expand(str(s4.cell(r, c_rel).value or "")) if f not in funcs}
        n_bad += len(bad)
        print(f"  시나리오 → 구현대상 존재: {'✓' if not bad else sorted(bad)}")
    elif not funcs:
        _skip("S5 에서 기능 목록을 만들지 못했다(구분/ID 열 없음)")
    else:
        _skip("S4 에 기능 참조 열이 없다 — 시나리오 → 구현대상 방향")

    # ② S5 → S4 (역참조)
    # ⚠️ 열 이름이 프로젝트마다 다르다 — App_Example 는 **「관련」**이다(`SC-J1,SC-J2`).
    #    「시나리오」만 찾다가 **열이 눈앞에 있는데도 「없다」고 건너뛰었다**(2026-09-15 실측).
    c_scn = _col(s5, h5, "시나리오", "관련")
    c_nm = _col(s5, h5, "이름")
    c_sid = _col(s4, h4, "ID")
    ids: set = set()
    if c_scn and c_sid:
        ids = {str(s4.cell(r, c_sid).value or "").strip() for r in range(h4 + 1, s4.max_row + 1)}
        ids.discard("")
        ghost = {x for r in range(h5 + 1, s5.max_row + 1)
                 for x in _expand(str(s5.cell(r, c_scn).value or "")) if x.startswith("SC-") and x not in ids}
        n_bad += len(ghost)
        print(f"  구현대상 → 시나리오 존재: {'✓' if not ghost else sorted(ghost)}")
    else:
        _skip("S5 시나리오 열 또는 S4 ID 열이 없다 — 유령 참조 방향")

    # ④ **여정 공백 — 어느 시나리오도 가리키지 않는 기능** (2026-09-15 신설)
    #
    #  ★★ **②와 방향이 같아 보이지만 보는 것이 다르다.** ②는 「적어 둔 SC- 가 실재하는가」
    #    (유령 참조)이고, 이것은 「**적어 두지 않은 기능이 있는가**」(여정 공백)다.
    #    ⚠️ 2026-09-15 실측 — ①②③ 셋이 다 통과인데 **금액 기능 둘이 어느 여정에도 없었다.**
    #       「가리키는 것이 실재하는가」만 보면, **아예 안 가리키는 것**은 영원히 안 걸린다.
    #  ★ **래칫이다**(`raw_value_guard` 와 같은 사상). 지금 있는 공백은 기준선으로 봐주고
    #    **새로 생기는 것만 막는다** — 한 번에 전부 막으면 작업이 서고, 그러면 꺼 버리게 된다.
    #  ⚠️ 기준선 파일이 없으면 **SKIP 이다**(통과 아님). 없는 것을 「공백 0」으로 읽으면
    #     이 검사가 있으나 마나가 된다.
    if c_scn and c_fid:
        gaps = set()
        for r in range(h5 + 1, s5.max_row + 1):
            if c_kind and str(s5.cell(r, c_kind).value or "").strip() not in FUNC_LV:
                continue
            fid = str(s5.cell(r, c_fid).value or "").strip()
            if not fid or fid == "None":
                continue
            # ⚠️ **여정 ID 표기는 프로젝트마다 다르다 — 소비자가 동의어를 받는다** [2026-09-18 App_Example 실측].
            #    그 저장소는 여정을 `S0`~`S16` 으로 적는데 이 검사는 `SC-` 만 찾고 있었다. 그래서
            #    **기능 119건 중 119건이 「공백」**으로 세어졌고, 기준선이 그것을 통째로 덮어
            #    **검사가 사실상 꺼져 있었다**(새 기능마다 손으로 기준선에 적어야만 통과 — 그러면 적게 된다).
            #    고친 뒤 실제 공백은 39건이었다(78건은 원래 연결돼 있었다).
            #    ★ 2026-09-15 App_Example 의 「없는 것은 계약이 아니라 소비자의 동의어 사전이었다」와 같은 결함이다.
            #    케이스(EX-·FR- 등)는 여정이 아니므로 세지 않는다.
            # ⚠️ 표기 정규식보다 **S4 에 실재하는 ID** 와 맞춘다 [2026-11-30 Web_Example 실측] —
            #    여정이 `J1`·`SC-a` 인데 S5 칸엔 자리표시 `→S4` 만 있었고, `\bS\d\b` 가 그것을 여정으로 읽어
            #    기능 23건 전부가 「연결됨」이 됐다(공백 0 기준선이 거짓). S4 ID 가 없을 때만 정규식으로 본다.
            cell = str(s5.cell(r, c_scn).value or "")
            cell += " " + expand_short(cell)
            #    케이스(EX-·FR-)는 여정이 아니라 빼고, 하위 단계 표기(`S6-01`)는 그 여정으로 받는다(2026-11-30 5개 프로젝트 대조).
            jids = [i for i in ids if not re.match(r"(EX|FR)-", i)]
            linked = (any(re.search(rf"(?<![\w-]){re.escape(i)}(?!\w|-[A-Za-z])", cell) for i in jids) if jids
                      else re.search(r"SC-[A-Z]?\d|\bS\d{1,2}\b", cell))
            if not linked:
                gaps.add(fid)
                LAST.setdefault("names", {})[fid] = str(s5.cell(r, c_nm).value or "").strip() if c_nm else ""
        LAST["gaps"] = gaps
        known = _baseline(GAP_FILE)
        if known is not None:
            fresh = sorted(gaps - known)
            healed = sorted(known - gaps)
            n_bad += len(fresh)
            print(f"  기능 → 여정 공백: {'✓ 새 공백 없음' if not fresh else fresh}"
                  f"  (기준선 {len(known)} · 지금 {len(gaps)})")
            if fresh:
                print(f"    ↑ 이 기능들이 **어느 여정에도 없다.** S4 에 그 일을 쓰거나,"
                      f" 당장 못 쓰면 {GAP_FILE} 에 사유와 함께 적는다.")
            if healed:
                print(f"    ★ {len(healed)}건이 메워졌다 — {GAP_FILE} 에서 지운다: {healed[:6]}")
        else:
            _skip(f"여정 공백 기준선이 없다({GAP_FILE}) — 지금 공백 {len(gaps)}건을 세어 만든다")
    else:
        _skip("S5 에 시나리오(관련) 열 또는 ID 열이 없다 — 여정 공백")

    # ③ S6 → S5 커버리지
    if SHEET_GOAL not in wb.sheetnames:
        _skip(f"{SHEET_GOAL} 시트가 없다 — 완성기준 커버리지")
        return n_bad
    s6 = wb[SHEET_GOAL]
    h6 = _header_row(s6)
    if not h6:
        _skip("S6 헤더 행을 찾지 못했다 — 완성기준 커버리지")
        return n_bad
    # ★★ **단계를 「첫 행」으로 잡지 않는다** (2026-09-15 교정).
    #  ⚠️ 실측 App_Example — S6 의 첫 행이 `v0`(화면 골격)인데 그 단계는 S5 에 대상 기능이
    #     **0 건**이라, 커버리지가 매번 「단계 열 없음」으로 건너뛰어졌다. 그 사이 v1~v5 의
    #     **기능 107 건이 한 번도 안 재졌다.**
    #  ★ 그래서 **S5 에 대상이 실재하는 첫 단계**를 고른다. 대상이 0 인 단계(골격)는 건너뛰되
    #    이름을 불러 준다 — 조용히 넘어가면 다시 같은 함정이다.
    #  ★ 나머지 단계도 **수치는 보여 준다**(결함으로는 세지 않는다). 한꺼번에 결함으로 세면
    #    exit 1 이 상시가 되어 도구가 무시된다 — 래칫과 같은 판단이다.
    _stages = []
    for r in range(h6 + 1, s6.max_row + 1):
        v = str(s6.cell(r, 1).value or "").strip()
        if v and v not in _stages:
            _stages.append(v)
    # ⚠️ keys 에 「완성기준」을 넣지 않는다 — `_col` 은 **첫 매칭**을 돌려주므로
    #    「완성기준(DoD)」 열이 「Phase」보다 왼쪽에 있으면 그쪽을 잡아, 단계 판정이
    #    통째로 어긋난다(2026-09-14 실측: Web_Example 커버리지 36/54 → 「단계 열 없음」 회귀).
    c_phase = _col(s5, h5, "Phase", "단계")
    # ⚠️ 단계 비교는 **정확 일치**가 먼저다. 부분 일치(`tok in 값`)로 보면
    #    `v1` 이 `v1.1` 까지 끌어와 **두 단계가 한 덩어리로 뭉개진다** —
    #    그 결과 뒷단계(v1.1) 기능이 앞단계(v1) 미커버로 잡혀 오경보가 난다
    #    (2026-09-14 실측: Web_Example 가 36/54 로 나왔으나 빠진 18건이 전부 v1.1 이었고,
    #     S6 에는 v1.1 단계 행이 따로 7개 있었다. 진짜 답은 36/36).
    #    다만 단계 표기가 서로 다른 프로젝트(`v1(MVP)` ↔ `v1`)가 있으므로,
    #    정확 일치로 하나도 못 잡을 때만 부분 일치로 물러서고 **그 사실을 말한다.**
    def _collect(exact, tok, first):
        got = set()
        for r in range(h5 + 1, s5.max_row + 1):
            if c_kind and str(s5.cell(r, c_kind).value or "").strip() not in FUNC_LV:
                continue
            ph = str(s5.cell(r, c_phase).value or "").strip()
            hit = (ph == tok or ph == first) if exact else (tok in ph)
            if hit:
                v = str(s5.cell(r, c_fid).value or "").strip()
                if v and v != "None":
                    got.add(v)
        return got

    if not (c_fid and c_phase):
        _skip("S5 에 ID 또는 Phase 열이 없다 — 완성기준 커버리지")
        return n_bad
    cov_col = _col(s6, h6, "관련 기능", "기능") or 6

    def _cover(stage):
        """한 단계의 (대상 기능, 덮인 기능, 커버 칸 원문, 부분일치로 물러섰나)."""
        m = re.match(r"[A-Za-z]+\d+", stage)
        tok = m.group() if m else stage
        tgt = _collect(True, tok, stage)
        loose = False
        if not tgt:
            tgt = _collect(False, tok, stage)
            loose = bool(tgt)
        cov, raw = set(), ""
        for r in range(h6 + 1, s6.max_row + 1):
            if str(s6.cell(r, 1).value or "").strip() != stage:
                continue
            t = str(s6.cell(r, cov_col).value or "")
            raw += " " + t
            cov |= _expand(t)
            # 접두 생략·축약분 — 실재하는 기능(tgt)과 교차한 것만 받는다.
            cov |= _expand_ctx(t, known=tgt)
            for grp in re.findall(r"[A-Z]\d+-G\d+(?![-\d])", t):
                cov |= {f for f in tgt if f.startswith(grp + "-")}
            for d in re.findall(r"([A-Z]\d+) 전체", t):
                cov |= {f for f in tgt if f.startswith(d + "-")}
        return tgt, cov, raw, loose

    # ★★ **모든 단계를 판정한다 — 기준선이 그 안전판이다**(2026-09-15).
    #  ⚠️ 종전에는 「첫 단계만」 세었다. 그 첫 단계가 골격(v0)이면 **아무것도 안 세어졌고**,
    #     v1~v5 의 누락이 전부 검사 밖이었다. 한 단계만 보는 설계 자체가 함정이었다.
    #  ★ 지금 있는 누락은 `COVERAGE_GAP.txt` 가 봐주고 **새로 생기는 것만 막는다**(래칫).
    cov_known = _baseline(COV_FILE)
    cov_miss_all = set()
    graded = False
    for stage in _stages:
        tgt, cov, raw_cov, loose = _cover(stage)
        if not tgt:
            print(f"  · '{stage}' 단계는 S5 에 대상 기능이 없다(골격·문서 단계) — 건너뜀")
            continue
        if loose:
            print(f"  · 단계 표기가 S5·S6 에서 달라 '{stage}' 를 부분 일치로 셌다 — 경계가 흐릴 수 있다")
        miss = tgt - cov
        # ⚠️ **읽지 못한 표기가 있으면 그 수치를 결함으로 세지 않는다.**
        #    커버 셀의 표기는 자유롭다(범위 `~` · 접두 생략 · 줄임표). 파서가 못 읽은 것을
        #    「안 덮였다」로 세면 틀린 숫자가 나오고, 오경보를 내는 가드는 결국 무시된다.
        # ⚠️ **시나리오 ID 를 기능 ID 로 오인하지 않는다**(2026-09-15 실측으로 교정).
        #    이 칸의 머리글이 「관련 기능·**시나리오**」라 `SC-J1` 이 함께 적힌다. 그런데
        #    `SC-C3` 에서 앞 `S` 를 뺀 `C3` 가 기능 표기처럼 보여 **「읽지 못한 표기」로 잡혔고**,
        #    그 탓에 **다섯 단계가 전부 「결함으로 세지 않는다」로 빠져** 판정이 통째로 없었다.
        _raw_fn = re.sub(r"SC-[A-Za-z]*\d+(?:[·,]\s*[A-Za-z]*\d+)*", " ", raw_cov)
        unread = [t_ for t_ in re.findall(r"[A-Z]\d+[-A-Z0-9~·,]*", _raw_fn) if not _expand(t_)]
        tail = "" if graded else "   ← 이번 판정 대상"
        if unread and miss:
            print(f"  구현목표 '{stage}' 커버리지: {len(tgt)-len(miss)}/{len(tgt)} "
                  f"— ⚠ 읽지 못한 표기 {len(unread)}건({', '.join(sorted(set(unread))[:3])}…)이 있어 "
                  f"**이 수치는 하한이다**. 결함으로 세지 않는다")
        else:
            cov_miss_all |= miss
            print(f"  구현목표 '{stage}' 커버리지: {len(tgt)-len(miss)}/{len(tgt)} "
                  f"{'✓ 누락0' if not miss else sorted(miss)[:8]}")
        graded = True

    LAST["cov_miss"] = cov_miss_all
    if c_nm:
        for r in range(h5 + 1, s5.max_row + 1):
            fid = str(s5.cell(r, c_fid).value or "").strip()
            if fid in cov_miss_all:
                LAST.setdefault("names", {})[fid] = str(s5.cell(r, c_nm).value or "").strip()
                LAST.setdefault("phase", {})[fid] = str(s5.cell(r, c_phase).value or "").strip()
    if cov_known is None:
        _skip(f"완성기준 커버리지 기준선이 없다({COV_FILE}) — 지금 누락 {len(cov_miss_all)}건을 세어 만든다")
    else:
        fresh_cov = sorted(cov_miss_all - cov_known)
        healed_cov = sorted(cov_known - cov_miss_all)
        n_bad += len(fresh_cov)
        print(f"  완성기준이 덮지 않는 기능: {'✓ 새 누락 없음' if not fresh_cov else fresh_cov[:8]}"
              f"  (기준선 {len(cov_known)} · 지금 {len(cov_miss_all)})")
        if healed_cov:
            print(f"    ★ {len(healed_cov)}건이 메워졌다 — {COV_FILE} 에서 지운다: {healed_cov[:6]}")

    # ⚠️ **어느 단계에도 안 속한 기능을 조용히 넘기지 않는다** — 만들어 놓고
    #    「다 됐다」를 누가 정하는지 없는 상태다.
    #    단계 이름은 _cover 와 같은 규칙으로 맞춘다 — S6 `v1(MVP)` 는 S5 `v1` 과 같은 단계다
    #    (2026-11-30 App_Example 실측: 글자 그대로 비교해 v1 기능 37건이 「단계 없음」 오탐).
    _toks = {(re.match(r"[A-Za-z]+\d+", s) or re.match(r".*", s)).group() for s in _stages}
    orphan = []
    for r in range(h5 + 1, s5.max_row + 1):
        if c_kind and str(s5.cell(r, c_kind).value or "").strip() not in FUNC_LV:
            continue
        ph = str(s5.cell(r, c_phase).value or "").strip()
        if ph and ph not in _stages and ph not in _toks:
            orphan.append(f"{s5.cell(r, c_fid).value}({ph})")
    if orphan:
        print(f"  · ⚠ S6 에 그 단계가 없는 기능 {len(orphan)}건 — 어느 완성기준에도 안 들어간다: "
              f"{', '.join(orphan[:4])}")
    return n_bad

def main():
    # ── 읽기 전용 검사 ──────────────────────────────────────────────────
    # `--verify` 는 **아무것도 저장하지 않는다.** `/pjt-check` 같은 점검 커맨드가
    # 부작용 없이 부를 수 있어야 하기 때문이다 — 점검이 파일을 바꾸면 그것은 점검이 아니다.
    # ⚠️ 2026-09-14 실측: 이 분기가 없어 `--verify` 가 STAGE 로 읽히고 그대로
    #    standardize→save 까지 가, **점검만 하려던 호출이 MANUAL.xlsx 를 고쳤다.**
    # ★★ **역링크를 기계가 채운다** (`--sync-links` · 2026-09-15).
    #  `/pjt-start` 3-③ — 「S4 는 `관련 기능`(N:M) · **S5 기능 행은 `관련` 컬럼에 시나리오ID 역링크**」.
    #  ⚠️ 그런데 **역링크는 손으로 적는다.** S4 쪽만 적고 S5 쪽을 빠뜨리면, 여정이 실제로 그 기능을
    #     지나가는데도 「여정 공백」으로 잡힌다(실측: SC-J10 이 D10-G4-F1·F2 를 가리키는데 공백이었다).
    #  ★ 같은 사실을 사람이 두 번 적게 하지 않는다 — **한쪽에서 뒤집어 채운다.**
    #  ⚠️ **이미 SC- 가 적힌 칸은 건드리지 않는다.** 사람이 손으로 추린 것을 기계가 덮으면
    #     「의미 있는 케이스만」이라는 원칙(3-③)이 무너진다.
    if "--sync-links" in sys.argv[1:]:
        if not os.path.exists(PATH):
            print(f"엑셀 없음: {PATH}"); sys.exit(2)
        wb = openpyxl.load_workbook(PATH)
        s4, s5 = wb[SHEET_SCEN], wb[SHEET_IMPL]
        h4, h5 = _header_row(s4), _header_row(s5)
        c_rel4 = _col(s4, h4, "관련 기능", "기능")
        c_sid = _col(s4, h4, "ID")
        c_fid = _col(s5, h5, "ID")
        c_scn = _col(s5, h5, "시나리오", "관련")
        if not all([h4, h5, c_rel4, c_sid, c_fid, c_scn]):
            print("열을 찾지 못해 잇지 못했다"); sys.exit(3)
        back: dict = {}
        for r in range(h4 + 1, s4.max_row + 1):
            sid = str(s4.cell(r, c_sid).value or "").strip()
            if not sid:
                continue
            for f in _expand(str(s4.cell(r, c_rel4).value or "")):
                back.setdefault(f, []).append(sid)
        filled = []
        for r in range(h5 + 1, s5.max_row + 1):
            fid = str(s5.cell(r, c_fid).value or "").strip()
            cur = str(s5.cell(r, c_scn).value or "")
            if fid in back and not re.search(r"SC-[A-Za-z]?\d", cur):
                s5.cell(r, c_scn, ",".join(sorted(set(back[fid]))))
                filled.append(fid)
        wb.save(PATH)
        print(f"역링크 {len(filled)}건을 채웠다: {', '.join(filled) if filled else '(없음)'}")
        sys.exit(0)

    # ★ 기준선 «쓰기» — 검사와 자리를 나눈다. `--verify` 는 끝까지 읽기 전용이다.
    if "--seed-baselines" in sys.argv[1:]:
        if not os.path.exists(PATH):
            print(f"엑셀 없음: {PATH}"); sys.exit(2)
        verify(openpyxl.load_workbook(PATH, data_only=True))
        nm, ph = LAST.get("names", {}), LAST.get("phase", {})
        for path, key, title in ((GAP_FILE, "gaps", "여정 공백"), (COV_FILE, "cov_miss", "커버리지 공백")):
            items = sorted(LAST.get(key) or [])
            head = ""
            if os.path.exists(path):  # 머리말(주석)은 지키고 목록만 갈아 끼운다
                with open(path, encoding="utf-8") as f:
                    head = "".join(ln for ln in f if ln.lstrip().startswith("#"))
            body = "\n".join(f"{i:<14}# {ph.get(i,'')} {nm.get(i,'')}".rstrip() for i in items)
            with open(path, "w", encoding="utf-8") as f:
                f.write(head + body + "\n")
            print(f"{title} 기준선 {len(items)}건 → {path}")
        sys.exit(0)

    if any(a in ("--verify", "--verify-only") for a in sys.argv[1:]):
        if not os.path.exists(PATH):
            print(f"엑셀 없음: {PATH}"); sys.exit(2)
        n = verify(openpyxl.load_workbook(PATH, data_only=True))
        # ★ 어긋남(1)이 먼저고, 없더라도 **검사 못 한 것이 있으면 3** — 통과(0)가 아니다.
        sys.exit(1 if n else (3 if SKIPS else 0))

    if not os.path.exists(PATH):
        print(f"엑셀 없음: {PATH} (먼저 gen으로 생성)"); return
    if VERIFY_ONLY:
        # ★ 읽기 전용 — 저장도, 안내 재작성도 하지 않는다. /pjt-check Step 0 이 부르는 자리다.
        #   어긋나면 exit 1 (검사가 조용히 통과하지 않게).
        n = verify(openpyxl.load_workbook(PATH))
        sys.exit(1 if n else (3 if SKIPS else 0))
    wb = openpyxl.load_workbook(PATH)
    for ws in wb.worksheets: standardize(ws)
    if SHEET_IMPL in wb.sheetnames: style_outline(wb[SHEET_IMPL])
    style_bands(wb)
    wb.save(PATH)
    verify(openpyxl.load_workbook(PATH))
    if os.path.exists(GEN):
        subprocess.run([sys.executable, GEN, "--update-status", PATH, STAGE])
    print(f"build_analysis 완료 (단계 {STAGE})")

if __name__ == "__main__":
    main()
