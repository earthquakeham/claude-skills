#!/usr/bin/env python3
"""산출물↔실물 추적성 스캐너 — `/pjt-check` 의 결정적 판정층.

설계서: ~/dotfiles/docs/claude/specs/2026-08-03-pjt-check-design.md

무엇을 보나 (기계가 판정 가능한 것만):
  축 A  스키마 — 표·컬럼은 이름이 곧 식별자라 별도 추적 ID 없이 검사된다.
        A0  MANUAL 자기정합: S8 표목록 ↔ S9 표목록, S8.컬럼수 ↔ S9 실제 개수
        A1  S8 표      ↔ 스키마 파일(CREATE TABLE)        · 양방향
        A2  S9 컬럼    ↔ 스키마 파일 컬럼                  · 양방향
        A3  스키마 파일 ↔ 실제 DB(introspection)           · live_db 설정 시에만
  축 B  기능·시나리오 — 코드 내 추적 ID가 있어야 성립한다. 없으면 '추적 불가'로 보고한다.
        B0  모드 판정(부트스트랩/부분/정상)
        B1  S5 기능 ↔ 코드 추적 ID
        B2  S4 시나리오 ↔ 테스트 (S4 「관련 테스트」 열의 코드 경로 — 2026-10-15 구현)

원칙:
  · 검사하지 못한 축은 '추적 불가'로 표기한다. 통과로 적지 않는다.
  · pyyaml에 의존하지 않는다(exec_plan.py 관례). 제한적 YAML만 직접 파싱한다.
  · 외부 의존은 openpyxl 하나뿐이며, 없으면 축 A를 건너뛰고 그 사실을 보고한다.

종료 코드: 0 = 문제 없음 / 1 = findings 있음 / 2 = 실행 불가(대상 아님)
"""
from __future__ import annotations

import os
import re
import sys
import json
import glob
import subprocess
from datetime import datetime

HOME = os.path.expanduser("~")
STATE = os.path.join(HOME, ".claude", "trace_scan_state.json")
TRACE_ID = re.compile(r"\[((?:FR|FN|UI|CALC|SC|EX|SF)-[A-Za-z0-9_-]+)\]")

SHEET_TABLE = "S8.스키마-테이블"
SHEET_COL = "S9.스키마-컬럼"

# S8·S9 의 열 배치는 **프로젝트마다 다르다**. 첫 칸 고정으로 읽으면 조용히 엉뚱한 값을
# 표 이름으로 읽는다 — 2026-08-20 App_Example 실측: S8 이 `도메인 | 테이블 | …` 이라
# 도메인 값 6개(identity·group·env…)가 「문서에만 있는 표」로, 실재하는 28표 전부가
# 「문서에 없는 표」로 잡혀 **오탐 4건이 긴급으로 떴다**(실제 드리프트는 3표 20컬럼).
# 같은 배치를 쓰는 App_Example 도 동일 오탐을 냈다. 그래서 **헤더에서 열을 찾는다.**
HDR_TABLE = ("테이블", "표", "table")
HDR_COLUMN = ("컬럼", "필드", "column")
HDR_NCOL = ("컬럼수", "컬럼 수", "칸수")


def _col_index(header, names, default):
    """헤더 행에서 `names` 중 하나와 일치하는 열의 0-based 인덱스. 없으면 default."""
    for i, cell in enumerate(header or ()):
        if cell is None:
            continue
        v = str(cell).strip().lower()
        # 헤더에 정렬 표식·괄호 주석이 붙는다("확정 ▼", "타입(실측)") — 접두로 본다.
        for n in names:
            if v == n or v.startswith(n):
                return i
    return default

def _header_row(rows, names, limit=10):
    """머리글이 있는 행 번호(0-based). `names` 중 하나가 든 첫 행 — 못 찾으면 0(종전 동작).

    ★ 2026-11-05 ExampleApp 실측: 양식이 1행에 제목, 3행에 머리글을 두는데 전 시트를 `rows[0]` 으로 읽어
      S4 에 「관련 테스트」를 넣어도 **「열이 없다」(검사 불능)** 로 떴고, S5 Phase 도 조용히 비어 있었다.
    """
    for i, r in enumerate(rows[:limit]):
        if _col_index(r, names, None) is not None:
            return i
    return 0


SHEET_SCEN = "S4.시나리오"
SHEET_IMPL = "S5.구현대상"

# 폐기된 기능의 이름 접두. 축 B 분모에서 제외한다.
#
# **왜 필요한가** — 폐기한 기능은 코드가 없는 것이 정상인데, 그걸 「미매핑」으로
# 세면 매 회 같은 finding 이 떠서 진짜 어긋남이 그 밑에 묻힌다(Web_Example 에서
# 2026-08-09·08-20 두 회 연속 같은 2건이 떴다). 검출이 반복되기만 하고 아무도
# 손대지 않는 finding 은 게이트를 무디게 만든다.
#
# 조용히 빼지는 않는다 — 몇 건을 뺐는지 note 로 남긴다. 분모가 줄어든 이유를
# 보고서에서 확인할 수 없으면 그것도 같은 종류의 눈속임이다.
_RETIRED_WORD = r"(폐기|중단|취소|보류|deprecated|removed)"
RETIRED_RE = re.compile(
    # ① 「(폐기) 무엇무엇」 — 괄호로 시작하는 관례
    rf"^\s*[\(\[（【]\s*{_RETIRED_WORD}\s*[\)\]）】]"
    # ② 「~~무엇무엇~~ — **폐기**」 — 취소선으로 시작하고 어딘가에 폐기어가 있는 관례.
    #    ⚠️ 취소선·괄호 «없이» 이름에 폐기어만 있는 것은 잡지 않는다 —
    #       「폐기물 관리」 같은 멀쩡한 기능이 조용히 분모에서 빠진다.
    #    (2026-09-01 App_Example 실측: 이 표기를 못 알아봐 폐기 2건이 매 회 미매핑으로 떴다.)
    rf"|^\s*~~.*{_RETIRED_WORD}",
    re.IGNORECASE,
)

findings: list[tuple[str, str, str]] = []   # (심각도, 문제, 개선안)
notes: list[str] = []                        # 미검사·전제 보고 (통과 아님)

SEV = {"차단": 0, "긴급": 1, "보통": 2, "낮음": 3}


def add(sev: str, msg: str, fix: str) -> None:
    findings.append((sev, msg, fix))


def note(msg: str) -> None:
    notes.append(msg)


# ────────────────────────── 설정 ──────────────────────────

def parse_mini_yaml(text: str) -> dict:
    """TRACE.yaml 전용 제한적 파서.

    지원: `key: value`, `key:` 뒤 `  - item` 리스트, 2단 중첩(`  key: value`).
    pyyaml 없이 동작해야 하므로 이 이상은 지원하지 않는다 — 설정이 복잡해지면
    스키마를 넓히지 말고 설정 자체를 단순하게 유지한다.
    """
    out: dict = {}
    cur_key = None
    cur_map = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        if indent == 0:
            cur_map = None
            if s.endswith(":"):
                cur_key = s[:-1].strip()
                out[cur_key] = []
            elif ":" in s:
                k, v = s.split(":", 1)
                out[k.strip()] = v.strip().strip('"\'')
                cur_key = None
        elif s.startswith("- ") and cur_key:
            out[cur_key].append(s[2:].strip().strip('"\''))
        elif ":" in s and cur_key:
            if not isinstance(out.get(cur_key), dict):
                if not out.get(cur_key):
                    out[cur_key] = {}
                    cur_map = out[cur_key]
            cur_map = out[cur_key] if isinstance(out[cur_key], dict) else cur_map
            if isinstance(cur_map, dict):
                k, v = s.split(":", 1)
                cur_map[k.strip()] = v.strip().strip('"\'')
    return out


def load_config(root: str) -> dict:
    """TRACE.yaml 을 읽거나, 없으면 관례로 추론한다. 추론 결과는 반드시 보고한다."""
    path = os.path.join(root, "docs", "pjt-start", "TRACE.yaml")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cfg = parse_mini_yaml(f.read())
        cfg["_source"] = "TRACE.yaml"
        return cfg

    guess_schema = [
        "docs/pjt-start/SCHEMA.sql",
        "backend/migrations/*.sql",
        "migrations/*.sql",
        "supabase/migrations/*.sql",
    ]
    found = [p for p in guess_schema if glob.glob(os.path.join(root, p))]
    cfg = {
        "schema_files": found,
        "code_globs": ["backend/**/*.ts", "frontend/**/*.tsx", "src/**/*.py",
                       "app/src/main/**/*.kt", "**/*.swift"],
        "_source": "자동 추론",
    }
    return cfg


# ────────────────────────── 읽기 ──────────────────────────

def read_manual(root: str) -> dict | None:
    """MANUAL.xlsx 에서 S8·S9·S4·S5 를 읽는다. 없으면 None."""
    path = os.path.join(root, "docs", "pjt-start", "MANUAL.xlsx")
    if not os.path.exists(path):
        return None
    try:
        import openpyxl
    except ImportError:
        note("openpyxl 미설치 — 축 A 전체 미검사(추적 불가)")
        return None

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out: dict = {"sheets": wb.sheetnames, "tables": {}, "columns": {},
                 "funcs": set(), "scens": set(), "doc_ids": set()}

    if SHEET_TABLE in wb.sheetnames:
        ws = wb[SHEET_TABLE]
        rows = list(ws.iter_rows(min_row=1, values_only=True))
        h = _header_row(rows, HDR_TABLE)
        head = rows[h] if rows else ()
        i_tbl = _col_index(head, HDR_TABLE, 0)
        i_ncol = _col_index(head, HDR_NCOL, None)
        for row in rows[h + 1:]:
            if not row or len(row) <= i_tbl or not row[i_tbl]:
                continue
            name = str(row[i_tbl]).strip()
            ncol = None
            if i_ncol is not None and len(row) > i_ncol \
                    and str(row[i_ncol] or "").strip().isdigit():
                ncol = int(str(row[i_ncol]).strip())
            out["tables"][name] = ncol

    if SHEET_COL in wb.sheetnames:
        ws = wb[SHEET_COL]
        rows = list(ws.iter_rows(min_row=1, values_only=True))
        h = _header_row(rows, HDR_COLUMN)
        head = rows[h] if rows else ()
        i_tbl = _col_index(head, HDR_TABLE, 0)
        i_col = _col_index(head, HDR_COLUMN, 1)
        for row in rows[h + 1:]:
            if not row or len(row) <= max(i_tbl, i_col):
                continue
            if not row[i_tbl] or not row[i_col]:
                continue
            out["columns"].setdefault(str(row[i_tbl]).strip(), set()) \
                          .add(str(row[i_col]).strip())

    out["retired"] = set()
    out["phase_of"] = {}          # 기능ID → Phase 문자열(있을 때만)
    if SHEET_IMPL in wb.sheetnames:
        ws = wb[SHEET_IMPL]
        rows = list(ws.iter_rows(min_row=1, values_only=True))
        # Phase 열은 헤더 이름으로 찾는다 — 열 번호로 박으면 시트가 늘 때 어긋난다.
        i_ph = None
        h = _header_row(rows, ("id",))
        if rows and rows[h]:
            for i, c in enumerate(rows[h]):
                if c and "phase" in str(c).strip().lower():
                    i_ph = i
                    break
        for row in rows[h + 1:]:
            if row and row[0] and str(row[0]).strip() == "기능" and len(row) > 1 and row[1]:
                fid = str(row[1]).strip()
                name = str(row[2] or "").strip() if len(row) > 2 else ""
                if RETIRED_RE.match(name):
                    # 폐기 기능은 코드가 없는 것이 정상이다 — 분모에서 뺀다.
                    out["retired"].add(fid)
                    continue
                out["funcs"].add(fid)
                if i_ph is not None and len(row) > i_ph and row[i_ph]:
                    out["phase_of"][fid] = str(row[i_ph]).strip()

    # 문서(S4·S5)에 «어떤 칸에든» 적힌 추적 ID 꼴 — 유령 검사가 쓴다(2026-10-19 App_Example 실측).
    #   코드 태그에는 기능 번호(S5) 말고도 케이스(EX-·SC-)·화면(UI-) 번호가 달린다. 그것들을 S5 «기능» 행과만
    #   맞대면 문서에 멀쩡히 있는 케이스 번호가 전부 «유령»으로 잡힌다(47건 오탐 · 커밋 차단).
    _id_tok = re.compile(r"\b(?:FR|FN|UI|CALC|SC|EX|SF)-[A-Za-z0-9_-]+|\bD\d+-G\d+-F\d+\b")
    for _sheet in (SHEET_SCEN, "S5.구현대상"):
        if _sheet in wb.sheetnames:
            for _row in wb[_sheet].iter_rows(values_only=True):
                for _c in _row:
                    if _c:
                        out["doc_ids"].update(_id_tok.findall(str(_c)))
    out["scen_tests"] = None      # {시나리오ID: 「관련 테스트」 칸 원문} · 열이 없으면 None(B2 검사 불능)
    if SHEET_SCEN in wb.sheetnames:
        ws = wb[SHEET_SCEN]
        rows = list(ws.iter_rows(min_row=1, values_only=True))
        # 「테스트」만 쓴 머리말도 받는다(2026-11-09 Web_Example — 「테스트 [→frontend/ describe 접두]」 열이 있는데
        #  「관련 테스트」만 찾아 매 회차 「열이 없다·검사 불능」이었다). 이름은 소비자가 동의어로 받는다.
        h = _header_row(rows, ("id", "관련 테스트", "테스트"))
        head = rows[h] if rows else ()
        i_test = _col_index(head, ("관련 테스트", "테스트"), None)
        # ⚠️ ID 는 «첫 열»이라고 가정하지 않는다 [2026-10-22 App_Example 실측] — 첫 열이 「구분」(여정/케이스)인
        #    시트에서 row[0] 을 ID 로 읽어 **0건을 세고 「전부 적혀 있다」**고 통과했다. 머리말 「ID」로 찾는다.
        i_id = _col_index(head, ("id",), 0)
        if i_test is not None:
            out["scen_tests"] = {}
        for row in rows[h + 1:]:
            if row and row[0]:
                m = re.search(r"SC-[A-Za-z0-9-]+", " ".join(str(c) for c in row if c))
                if m:
                    out["scens"].add(m.group())
                sid = str(row[i_id] if len(row) > i_id and row[i_id] else "").strip()
                # SC-·J-(여정) 만이 아니라 S0·EX-A01 같은 프로젝트별 번호도 센다 — 영문 머리 + 번호면 시나리오 행이다
                if i_test is not None and re.match(r"^[A-Z]{1,3}(-[A-Za-z0-9]+|\d+)", sid):
                    out["scen_tests"][sid] = str(row[i_test] or "").strip() if len(row) > i_test else ""

    wb.close()
    return out


# ⚠️ 스키마 이름을 붙들어 둔다(2026-11-09 Web_Example) — public 밖 스키마(mail·planner…)의 표는
#    `schema.table` 로 구분한다. 버리면 mail.connector 와 planner.connector 가 한 표로 합쳐져
#    컬럼이 섞이고, 한쪽이 빠져도 아무도 모른다. public(또는 스키마 없음)은 종전처럼 이름만 쓴다.
SCHEMA_PREFIX = r"((?:[\"`]?\w+[\"`]?\.)?)"


def _qual(schema: str, name: str) -> str:
    s = (schema or "").rstrip(".").strip('"`').lower()
    return f"{s}.{name}" if s and s != "public" else name


# `CREATE TABLE x AS SELECT …`(CTAS) — 괄호 컬럼 목록이 없어 CREATE_RE 가 못 본다. 존재만 등록한다
#   (컬럼은 SELECT 결과라 정적으로 모른다 → 컬럼 비교는 건너뛰고 note 로 남는다).
#   2026-11-30 Web_Example 실측: 롤백 사본 news_backup_20260721 이 실DB 에 있는데 스캐너 눈에 안 띄었다.
CTAS_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?" + SCHEMA_PREFIX + r"[\"`]?(\w+)[\"`]?\s+AS\b", re.I)
CREATE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?" + SCHEMA_PREFIX + r"[\"`]?(\w+)[\"`]?\s*\(",
    re.I)
# ⚠️ ALTER 는 **문장 단위**로 읽는다. 절 하나만 보는 정규식은 두 가지를 놓친다(2026-08-09 MyCompany 실측):
#   ① 다중 절 — `ALTER TABLE t ADD COLUMN a, ADD COLUMN b;` 에서 뒤 절은 앞에 `ALTER TABLE`이
#      없어 통째로 누락됐다. news 4컬럼·profiles 1컬럼이 「문서에만 있는 컬럼」으로 오탐.
#   ② 표 개명 — `ALTER TABLE t RENAME TO new` 는 RENAME 과 TO 사이에 식별자가 없다.
#      컬럼 개명용 정규식(`RENAME [COLUMN] old TO new`)이 매치하지 못해 옛 이름이 남고
#      새 이름은 등록되지 않아 **양쪽에서 동시에 오탐**이 났다(차단+긴급 동시 발생).
ALTER_STMT = re.compile(
    r"ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?" + SCHEMA_PREFIX + r"[\"`]?(\w+)[\"`]?"
    r"(.*?)(?=;|\Z)", re.I | re.S)
CLAUSE_ADD = re.compile(r"ADD\s+COLUMN\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`]?(\w+)[\"`]?", re.I)
CLAUSE_DROP = re.compile(r"DROP\s+COLUMN\s+(?:IF\s+EXISTS\s+)?[\"`]?(\w+)[\"`]?", re.I)
# 표 개명 — RENAME 바로 뒤에 TO 가 온다(컬럼 개명과 배타적으로 갈린다).
CLAUSE_RENAME_TABLE = re.compile(r"RENAME\s+TO\s+[\"`]?(\w+)[\"`]?", re.I)
# 컬럼 개명 — RENAME [COLUMN] old TO new. 위와 겹치지 않는다(RENAME 뒤에 식별자가 있다).
CLAUSE_RENAME_COL = re.compile(
    r"RENAME\s+(?:COLUMN\s+)?[\"`]?(\w+)[\"`]?\s+TO\s+[\"`]?(\w+)[\"`]?", re.I)
DROP_TABLE = re.compile(
    r"DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?" + SCHEMA_PREFIX + r"[\"`]?(\w+)[\"`]?", re.I)

# ⚠️ 뷰는 `CREATE TABLE` 이 아니다 — 괄호로 열리는 컬럼 목록이 없고 `AS SELECT` 로 이어진다.
#    그래서 CREATE_RE 가 통째로 못 본다. 그 결과 S8·실DB 에 실재하는 뷰가 매 회차
#    「문서에만 있는 표」로 **긴급** 오보를 냈다(2026-09-03 Web_Example 실측:
#    posts_with_counts 가 하루 3회 연속 오탐. 실DB·SCHEMA.sql 양쪽에 실재했다).
#    → 표로 **등록만** 하고 `created` 에는 넣지 않는다. LIKE 상속과 같은 취급이라
#      컬럼 비교는 건너뛰고(그 사실은 note 로 남는다) 표 존재 오탐만 사라진다.
CREATE_VIEW_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:TEMP\w*\s+)?(?:MATERIALIZED\s+)?VIEW\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?[\"`]?(?:\w+\.)?[\"`]?(\w+)[\"`]?", re.I)
def _view_columns(after: str) -> set:
    """CREATE VIEW 머리 뒤의 본문에서 SELECT 목록의 결과 컬럼명을 읽는다.

    형태: `[(c1, c2)] [WITH (...)] AS SELECT a.x, y AS z, (subquery) AS n FROM ...;`
    · 괄호 컬럼 목록이 있으면 그것이 정본이다.
    · 없으면 SELECT ~ 최상위 FROM 사이를 최상위 쉼표로 갈라, `AS alias` 가 있으면 alias,
      없으면 마지막 점(.) 뒤 식별자를 쓴다. `*` 가 하나라도 있으면 빈 집합(파싱 포기).
    """
    stmt = after.split(";", 1)[0]
    head = re.match(r"\s*\(([^)]*)\)", stmt)
    if head:
        return {c.strip().strip('"`') for c in head.group(1).split(",") if c.strip()}
    m = re.search(r"\bAS\s+SELECT\b", stmt, re.I)
    if not m:
        return set()
    body = stmt[m.end():]
    # 최상위 FROM 을 찾는다 — 괄호 깊이 0 에서 처음 나오는 FROM
    depth, i, end = 0, 0, None
    while i < len(body):
        ch = body[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and body[i:i + 4].upper() == "FROM" and (i == 0 or not body[i - 1].isalnum()) \
                and not body[i + 4:i + 5].isalnum():
            end = i
            break
        i += 1
    if end is None:
        return set()
    cols = set()
    for seg in _split_top_level(body[:end]):
        t = seg.strip()
        if not t:
            continue
        if "*" in t and not re.search(r"\bAS\s+\w+\s*$", t, re.I):
            return set()
        a = re.search(r"\bAS\s+[\"`]?(\w+)[\"`]?\s*$", t, re.I)
        if a:
            cols.add(a.group(1))
            continue
        w = re.findall(r"[\"`]?(\w+)[\"`]?", t)
        if w:
            cols.add(w[-1])
    return cols


DROP_VIEW = re.compile(
    r"DROP\s+(?:MATERIALIZED\s+)?VIEW\s+(?:IF\s+EXISTS\s+)?[\"`]?(?:\w+\.)?[\"`]?(\w+)[\"`]?", re.I)

# 컬럼 자리에 올 수 없는 표 수준 제약·구문 키워드
# 표 본문에서 **컬럼이 아닌** 제약·인덱스 절을 가르는 낱말.
# ⚠️ 접두 일치로 보면 안 된다 — 이 낱말로 **시작하는 컬럼 이름**이 통째로 사라진다.
#    2026-08-06 App_Example 에서 `excluded_at`·`excluded_reason` 이 EXCLUDE 제약으로 오인돼
#    「문서에만 있는 컬럼」 오탐이 났다. 같은 함정에 걸릴 이름이 흔하다 —
#    check_list · unique_id · index_no · using_ai · primary_contact · like_count.
#    그래서 **낱말 경계**를 요구한다(뒤에 공백·괄호·쉼표가 오거나 거기서 끝나야 제약이다).
NOT_COLUMN = ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "CHECK", "INDEX",
              "LIKE", "EXCLUDE", "PARTITION", "INHERITS", "USING")
NOT_COLUMN_RE = re.compile(r"^(?:%s)\b" % "|".join(NOT_COLUMN), re.I)


def _strip_sql_comments(text: str) -> str:
    """`/* */` 와 `--` 주석 제거. 주석 속 낱말이 컬럼으로 잡히는 것을 막는다."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"--[^\n]*", " ", text)
    return text


def _split_top_level(body: str) -> list:
    """최상위 쉼표로만 자른다.

    쪼개면 안 되는 쉼표가 두 종류다 — 괄호 안(`numeric(10,2)`)과 **문자열 리터럴
    안**(`DEFAULT 'a,b'`). 후자를 빠뜨려 `b`가 컬럼으로 잡힌 적이 있다(2026-08-04).
    """
    parts, depth, cur, quote = [], 0, [], None
    for ch in body:
        if quote:                      # 문자열 안 — 닫는 따옴표만 본다
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
            cur.append(ch)
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def read_schema_files(root: str, patterns: list) -> dict:
    """스키마 파일에서 표 → 컬럼 집합을 뽑는다.

    마이그레이션은 CREATE 이후 ALTER 로 자라므로 **파일명 정렬 순으로 CREATE·ALTER를
    순차 적용**한다. CREATE 만 보면 나중에 추가된 컬럼이 전부 '문서에만 있음'으로
    잘못 잡힌다(2026-08-04 Web_Example 실전 투입에서 확인된 오탐).
    """
    tables: dict = {}
    created: set = set()      # CREATE TABLE 본문을 실제로 읽은 표
    files: list[str] = []
    for pat in patterns or []:
        files.extend(sorted(glob.glob(os.path.join(root, pat), recursive=True)))

    for fp in files:
        try:
            raw = open(fp, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        text = _strip_sql_comments(raw)

        for m in CREATE_RE.finditer(text):
            name = _qual(m.group(1), m.group(2))
            depth, i, start = 1, m.end(), m.end()
            while i < len(text) and depth:
                if text[i] == "(":
                    depth += 1
                elif text[i] == ")":
                    depth -= 1
                    if not depth:
                        break
                i += 1
            body = text[start:i]
            # `CREATE TABLE x (LIKE y INCLUDING ALL)` 은 컬럼을 상속만 하므로
            # 정적 파싱으로 알 수 없다. 표는 등록하되 '정의 읽음'으로 치지 않는다.
            if re.match(r"\s*LIKE\s", body, re.I):
                tables.setdefault(name, set())
                continue
            cols = set()
            for seg in _split_top_level(body):
                t = seg.strip()
                if not t or NOT_COLUMN_RE.match(t):
                    continue
                w = re.match(r"[\"`]?(\w+)[\"`]?", t)
                if w:
                    cols.add(w.group(1))
            tables.setdefault(name, set()).update(cols)
            created.add(name)

        # 뷰 — 존재를 등록하고, SELECT 목록이 `*` 없이 열거돼 있으면 컬럼까지 읽는다.
        #   ★ 2026-09-07 Web_Example: 뷰를 「존재만 등록」하던 동안 S9 의 뷰 컬럼(16)이
        #     실물(22)보다 6칸 뒤처져 있었는데 매 회 「컬럼 비교 건너뜀」으로만 남아 아무도
        #     못 봤다. pg_dump·마이그레이션의 뷰는 대개 컬럼을 열거하므로 읽을 수 있다.
        #   `SELECT *` 나 파싱 실패면 종전대로 존재만 등록한다(그 사실은 note 로 남는다).
        for m in CTAS_RE.finditer(text):
            tables.setdefault(_qual(m.group(1), m.group(2)), set())

        for m in CREATE_VIEW_RE.finditer(text):
            name = m.group(1)
            tables.setdefault(name, set())
            cols = _view_columns(text[m.end():])
            if cols:
                tables[name].update(cols)
                created.add(name)

        # ALTER 는 문장 단위로 — 한 문장 안의 절을 **전부** 적용한다(다중 ADD COLUMN 누락 방지).
        for sch, t, body in ALTER_STMT.findall(text):
            t = _qual(sch, t)
            for c in CLAUSE_ADD.findall(body):
                tables.setdefault(t, set()).add(c)
            for c in CLAUSE_DROP.findall(body):
                tables.get(t, set()).discard(c)
            for old, new in CLAUSE_RENAME_COL.findall(body):
                if t in tables:
                    tables[t].discard(old)
                    tables[t].add(new)
            # 표 개명은 키 자체를 옮긴다 — 옛 이름을 남기면 「파일에만 있는 표」로 오탐한다.
            for new in CLAUSE_RENAME_TABLE.findall(body):
                new = _qual(sch, new)
                if t in tables:
                    tables[new] = tables.pop(t) | tables.get(new, set())
                    if t in created:
                        created.discard(t)
                        created.add(new)
        for sch, t in DROP_TABLE.findall(text):
            t = _qual(sch, t)
            tables.pop(t, None)
            created.discard(t)
        for v in DROP_VIEW.findall(text):
            tables.pop(v, None)

    return {"tables": tables, "files": files, "created": created}


def read_live_db(root: str, cfg: dict) -> dict | None:
    """실제 DB introspection. 설정이 없거나 실패하면 None(미검사로 보고)."""
    live = cfg.get("live_db")
    if not isinstance(live, dict) or not live.get("introspect"):
        return None
    try:
        r = subprocess.run(live["introspect"], shell=True, cwd=root,
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        note("실제 DB 조회 실패 — A3 미검사(추적 불가)")
        return None
    if r.returncode:
        note(f"실제 DB 조회 실패(exit {r.returncode}) — A3 미검사(추적 불가)")
        return None
    names = {m.lower() for m in re.findall(r"^\s*\|?\s*(?:public\s*\|\s*)?(\w+(?:\.\w+)?)", r.stdout, re.M)}  # schema.table 도 받는다(_qual 과 같은 규칙)
    # ⚠️ **표가 하나도 없는 DB 는 정상적인 조회 결과가 아니다.**
    #    파이프라인(`a | b | c`)은 앞이 죽어도 마지막 명령의 종료코드를 쓴다 —
    #    조회 도구가 없거나 로그인이 풀려도 **exit 0 · 빈 출력**이 되고,
    #    그것을 그대로 믿으면 「스키마 파일에 있으나 실제 DB에 없는 표 N건」이 **차단**으로 뜬다.
    #    2026-08-06 두 번 겪었다(TRACE.yaml 접기 스칼라 / CI 에 supabase 부재).
    #    빈 결과는 조회 실패로 본다 — 통과로도, 위반으로도 적지 않고 「미검사」로 남긴다.
    if not names:
        note("실제 DB 조회 결과가 비었다 — 조회 실패로 본다. A3 미검사(추적 불가)")
        return None
    # reverse: strict — 「실제 DB에만 있는 표」를 finding 으로 올린다. 기본은 note 다 — 조회 출력이
    #   프로젝트마다 달라(psql 머리글·Firestore 색인) 잡음이 표 이름으로 읽힐 수 있다. 출력이 표 이름뿐인 프로젝트만 켠다.
    return {"tables": names, "reverse_strict": str(live.get("reverse", "")).strip() == "strict"}


def scan_trace_ids(root: str, globs: list) -> dict:
    """코드에서 [FN-XX] 형태의 추적 ID를 수집한다."""
    ids: dict = {}
    for pat in globs or []:
        for fp in glob.glob(os.path.join(root, pat), recursive=True):
            if any(seg in fp for seg in ("node_modules", "/build/", "/.git/", "/dist/")):
                continue
            try:
                text = open(fp, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for m in TRACE_ID.finditer(text):
                ids.setdefault(m.group(1), set()).add(os.path.relpath(fp, root))
    return ids


# ────────────────────────── 검사 ──────────────────────────

def check_axis_a(manual: dict, schema: dict, live: dict | None) -> None:
    # ⚠️ 문서를 못 읽었으면(openpyxl 부재) **문서 대조를 아예 하지 않는다.**
    #    빈 문서와 비교하면 「스키마에만 있고 문서에 없는 표 N건」이라는 긴급 오탐이 쏟아진다 —
    #    실제로는 못 읽었을 뿐인데 문서가 비었다고 단정하는 셈이다(2026-08-06 CI 에서 실측).
    #    다만 A3(스키마 ↔ 실제 DB)는 문서와 무관하므로 계속 본다.
    doc_ok = not manual.get("unreadable")
    s8, s9 = manual["tables"], manual["columns"]

    # A0 — MANUAL 자기정합 (DB 없이 즉시 작동. 2026-08-03 Web_Example 실패 지점)
    only8, only9 = (set(s8) - set(s9), set(s9) - set(s8)) if doc_ok else (set(), set())
    if only8:
        add("보통", f"S8에만 있는 표 {len(only8)}건: {sorted(only8)[:6]}",
            "S9.스키마-컬럼에 해당 표의 컬럼을 추가하거나 S8에서 제거")
    if only9:
        add("보통", f"S9에만 있는 표 {len(only9)}건: {sorted(only9)[:6]}",
            "S8.스키마-테이블에 해당 표를 등재")
    mismatch = [(t, n, len(s9.get(t, ()))) for t, n in s8.items()
                if n is not None and t in s9 and n != len(s9[t])]
    if mismatch:
        add("긴급",
            "S8 '컬럼수' ↔ S9 실제 개수 불일치 "
            + ", ".join(f"{t}(표기 {n} vs 실제 {a})" for t, n, a in mismatch[:6]),
            "실측으로 재측정해 양쪽을 맞출 것 — 표 신설 후 시트 미갱신이 전형적 원인")

    # A1·A2 — 스키마 파일 대조
    st = schema["tables"]
    if not st:
        note("스키마 파일을 찾지 못함 — A1·A2 미검사(추적 불가). TRACE.yaml 의 schema_files 확인")
        return
    # ⚠️ 문서를 못 읽었으면 여기서 멈춘다 — 빈 문서와 비교하면 「스키마에만 있는 표 N건」이
    #    긴급으로 쏟아진다. 못 읽은 것과 비어 있는 것은 다르다.
    if not doc_ok:
        return
    doc_only = set(s8) - set(st)
    code_only = set(st) - set(s8)
    if doc_only:
        add("긴급", f"문서에만 있는 표 {len(doc_only)}건: {sorted(doc_only)[:6]}",
            "스키마 파일에 미반영이거나 문서가 앞서 있음 — 어느 쪽이 정본인지 판단 필요")
    if code_only:
        add("긴급", f"스키마에만 있고 문서에 없는 표 {len(code_only)}건: {sorted(code_only)[:6]}",
            "S8·S9에 실측값으로 추가 (역방향 미반영)")
    # CREATE 본문을 못 읽은 표는 컬럼을 비교하지 않는다. ALTER로 추가된 것만 보이므로
    # 원래 컬럼이 전부 '문서에만 있음'으로 잘못 잡힌다(2026-08-04 Web_Example 실전에서 확인).
    known = schema.get("created", set(st))
    partial = sorted((set(s9) & set(st)) - known)
    if partial:
        note(f"CREATE 정의를 찾지 못해 컬럼 비교를 건너뛴 표 {len(partial)}건: {partial[:6]} "
             "— 초기 스키마가 마이그레이션 밖에 있거나 LIKE 상속. "
             "live_db introspection을 설정하면 닫힌다")
    for t in sorted((set(s9) & set(st)) & known):
        miss = st[t] - s9[t]
        extra = s9[t] - st[t]
        if miss:
            add("보통", f"[{t}] 스키마에만 있는 컬럼: {sorted(miss)[:8]}", "S9에 추가")
        if extra:
            add("보통", f"[{t}] 문서에만 있는 컬럼: {sorted(extra)[:8]}", "스키마 반영 여부 확인")

    # A3 — 실제 DB
    if live is None:
        note("live_db 미설정 또는 조회 실패 — A3(스키마↔실제 DB) 미검사(추적 불가)")
    else:
        # 역방향 — 마이그레이션 밖에서(콘솔·SQL 편집기) 만든 표. 2026-11-30 신설: 종전에는 한쪽만 봐서 영영 안 걸렸다.
        extra = sorted(live["tables"] - {k.lower() for k in st} - {k.lower().split(".")[-1] for k in st})
        if extra:
            if live.get("reverse_strict"):
                add("보통", f"실제 DB에만 있는 표 {len(extra)}건: {extra[:6]}",
                    "마이그레이션 밖에서 만든 표 — 마이그레이션으로 옮기거나 지울 것")
            else:
                note(f"실제 DB에만 있는 표 후보 {len(extra)}건(조회 출력 잡음일 수 있어 판정 안 함 · "
                     f"TRACE.yaml live_db.reverse: strict 로 켠다): {extra[:6]}")
        gap = set(st) - live["tables"]
        if gap:
            add("차단", f"스키마 파일에 있으나 실제 DB에 없는 표: {sorted(gap)[:6]}",
                "미적용 마이그레이션 — 배포 전 반드시 해소")


def read_plan_done(root: str) -> set:
    """실행계획 원장에서 **끝났다고 선언된** 기능 ID 를 뽑는다.

    ★ 왜 이걸 보나 — `axis_b_pending`(미구현 목록)의 **해제 감지를 사람 손에 걸면 안 되기
      때문**이다. 종전 해제 조건은 「코드에 ID 가 생기면」 하나뿐이었는데, 그 ID 는 사람이
      손으로 단다. 그런데 목록에 오른 기능은 **분모에서 빠져 있어 ID 가 없어도 검사가
      빨개지지 않는다** — 달 이유가 사라진다. 그래서 목록에 오르는 순간 해제 신호가
      영원히 발생하지 않는다. **면제가 자기 해제 조건을 죽인다.**

      원장의 `status: done` 은 **면제와 무관하게** 갱신된다(사람이 그 기능을 끝내면서
      원장을 닫는다). 면제의 영향을 받지 않는 신호라야 면제를 풀 수 있다.

    ★★ 실측 2026-08-27 App_Example — `D5-G3-F5`(서명 무효화)·`D9-G2-F4`(동시 편집 충돌)가
      **2026-08-23 에 구현·e2e 검증까지 끝났는데** 넉 달 가까이 「아직 안 만든 것」으로 남았다.
      그동안 추적성 검사는 매번 「미구현이라 뺐다」로 **통과**했다. 원장은 그 내내
      `status: done` 이었다 — **볼 수 있는 신호를 안 보고 있었다.**

    ⚠️ 원장이 없는 프로젝트는 조용히 건너뛴다(빈 집합). 이 검사는 **있으면 더 보는 것**이지
       없다고 결함이 아니다.
    """
    path = os.path.join(root, "docs", "pjt-start", "EXECUTION_PLAN.yaml")
    if not os.path.exists(path):
        return set()
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return set()
    out = set()
    # pyyaml 에 의존하지 않는다(이 도구의 관례) — 작업 블록을 갈라 줄 단위로 읽는다.
    for block in re.split(r"\n(?=- id:)", text):
        if not block.lstrip().startswith("- id:"):
            continue
        st = re.search(r'status:\s*"?(\w+)', block)
        if not st or st.group(1) != "done":
            continue
        rq = re.search(r'req_id:\s*"([^"]*)"', block)
        if rq:
            out |= set(re.findall(r"D\d+-G\d+-F\d+", rq.group(1)))
    return out


def read_phase_lock(root: str) -> str | None:
    """지금 «잠긴» 제품 Phase 를 STATE.yaml 에서 읽는다. 없으면 None.

    ★ 왜 필요한가 (2026-09-01 App_Example 실측 · 사용자 결정) —
      잠금 밖 Phase(v2·v3) 기능은 **코드가 없는 것이 정상**이다. 그런데 축 B 는 그것을
      매 회 「미매핑」으로 세어 왔다. 실측: 미매핑 20건 중 **13건이 v2·v3**, 2건이 폐기·보류,
      진짜 finding 은 **1건**이었다. 20건을 한 줄로 뭉뚱그려 알리니 그 1건이 묻힌다.
      같은 날 같은 저장소에서 eslint 가 생성 코드 5991건을 쏟아내 진짜 오류를 묻은 것과
      **똑같은 구조**다 — 「초록불이 꺼진 것이 아니라 읽을 수 없게 된 것」.

    ⚠️ `axis_b_pending`(손 목록)과 «겹치되 다르다». 저것은 사람이 적고 잊히지만,
       이것은 S5 의 Phase 열과 STATE 의 잠금에서 **저절로 따라온다** — 새 v2 기능이
       생겨도 목록에 손댈 일이 없다. 손 목록은 그대로 두어 v1 안의 계획된 미구현을 덮는다.

    ⚠️ 못 읽으면 **아무것도 빼지 않는다**(None 반환). 잠금을 모른 채 빼면 진짜 미구현이
       조용히 사라진다 — 이 도구가 가장 하지 말아야 할 일이다.
    """
    f = os.path.join(root, "docs", "pjt-start", "STATE.yaml")
    if not os.path.exists(f):
        return None
    try:
        txt = open(f, encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r'^phase_lock:\s*"?\s*(v[0-9.]+)', txt, re.M)
    return m.group(1) if m else None


def read_rigor_level(root: str, unit: str) -> str | None:
    """RIGOR.yaml 의 `units.<unit>.level` 을 읽는다(없으면 None → standard 로 간주)."""
    path = os.path.join(root, "docs", "pjt-start", "RIGOR.yaml")
    if not os.path.exists(path):
        return None
    txt = open(path, encoding="utf-8").read()
    m = re.search(rf"^\s*{re.escape(unit)}:\s*\n\s*level:\s*(\w+)", txt, re.M)
    return m.group(1) if m else None


def check_axis_b2(manual: dict, root: str) -> None:
    """축 B2 — S4 시나리오 ↔ 테스트 (「관련 테스트」 열 · /pjt-start 3-③ 양식).

    ★ 2026-10-15 신설. 머리말에 B2 가 적혀 있었지만 **코드가 없었다** — 매핑을 적어도 읽는 도구가
      없어 /pjt-check 2-5 가 매 회차 「미검사」였다(Web_Example 소급 점검에서 드러남).
    본다: ⓐ 적어 둔 경로가 실재하는가(없으면 finding — 지웠거나 옮긴 테스트)
          ⓑ 빈칸 = 테스트 없는 시나리오 — rigor testing=full 이면 finding, 아니면 미검사 note
          ⓒ 열 자체가 없으면 검사 불능 note(/pjt-start 3-③ 규격 결손)
    「(테스트 없음 — …)」처럼 괄호로 사유를 적은 칸은 **빈칸이 아니다**(지키는 장치가 다르다는 기록).
    """
    st = manual.get("scen_tests")
    if st is not None and not st:
        note("S4 에 「관련 테스트」 열은 있으나 시나리오 행을 **0건** 읽었다 — B2 **검사 불능**(통과 아님). "
             "ID 열 머리말·번호 형식을 확인한다")
        return
    if st is None:
        note("S4 에 「관련 테스트」 열이 없다 — B2(시나리오↔테스트) **검사 불능**(통과 아님). "
             "/pjt-start 3-③ 양식으로 열을 더한다")
        return
    level = read_rigor_level(root, "testing") or "standard"
    blanks, missing = [], []
    for sid, raw in st.items():
        if not raw:
            blanks.append(sid); continue
        if raw.startswith("("):
            continue                      # 사유가 적힌 칸 — 테스트 대신 다른 장치가 지킨다
        for p in re.split(r"\s*[·,]\s*", raw):
            p = p.strip().strip("`")
            if p and not os.path.exists(os.path.join(root, p)):
                missing.append(f"{sid}:{p}")
    if missing:
        add("보통", f"S4 「관련 테스트」가 가리키는 파일이 없다 {len(missing)}건: {missing[:4]}",
            "테스트를 옮겼거나 지웠다 — 경로를 고치거나 칸을 비운다(비우면 미검사로 센다)")
    if blanks:
        if level == "full":
            add("보통", f"테스트 없는 시나리오 {len(blanks)}/{len(st)}건(rigor testing=full): {blanks[:8]}",
                "시나리오마다 대응 테스트를 쓰거나, 다른 장치가 지키면 그 사실을 괄호로 적을 것")
        else:
            note(f"B2 — 테스트 없는 시나리오 {len(blanks)}/{len(st)}건(rigor testing={level} 라 finding 아님 · "
                 f"**미검사**): {blanks[:8]}")
    else:
        note(f"B2 — S4 시나리오 {len(st)}건 전부 테스트 또는 대체 장치가 적혀 있다")


def check_axis_b(manual: dict, ids: dict, pending: set | None = None,
                 plan_done: set | None = None, lock: str | None = None) -> str:
    """축 B — S5 기능 ↔ 코드 추적 ID.

    ★ 분모에서 빠지는 것이 **두 종류**다. 뜻이 달라 한 통에 담으면 안 된다.
        폐기(retired) — 만들다 **버린** 것. S5 기능 **이름**이 「(폐기)」로 시작한다.
        미구현(pending) — **아직 안 만든** 것. `TRACE.yaml` 의 `axis_b_pending` 목록이다.
      둘 다 「코드에 없는 것이 정상」이지만, 폐기는 **다시 안 만들고** 미구현은 **만들 예정**이다.
      섞어 두면 계획된 미구현이 「버린 것」으로 보이거나, 버린 것이 「할 일」로 남는다.

    ⚠️ **`axis_b_pending` 을 2026-08-20 개정에서 한 번 잃었다.** 폐기 인식을 넣으면서
       미구현 처리를 함께 걷어냈고, 그 결과 App_Example 에서 **계획된 미구현 19건이
       매 회 finding 으로** 떴다(2026-08-21 실측). 검출이 반복되기만 하는 finding 은
       게이트를 무디게 만든다 — 진짜 어긋남이 그 밑에 묻힌다.

    ★ 조용히 빼지 않는다 — 종류별로 몇 건을 왜 뺐는지 note 로 남긴다.
    """
    funcs = manual["funcs"]
    retired = manual.get("retired") or set()
    pending = pending or set()
    plan_done = plan_done or set()

    if retired:
        note(f"S5 폐기 기능 {len(retired)}건을 축 B 분모에서 제외: "
             f"{sorted(retired)[:6]} — 만들다 버린 것이라 코드가 없는 것이 정상이다")

    # ★ 잠금 밖 Phase 는 **코드가 없는 것이 정상**이라 분모에서 뺀다(read_phase_lock 참조).
    #   조용히 빼지 않는다 — 몇 건을 왜 뺐는지 note 로 남긴다(폐기·미구현과 같은 규율).
    if lock:
        phase_of = manual.get("phase_of") or {}
        # ★ 잠금 «이후» 단계만 뺀다 — `p != lock` 은 **이전 단계까지** 빼 버린다.
        #   2026-10-15 Web_Example 실측: 잠금을 v1 → v1.1 로 올리자 v1 기능 35건이 「착수 전」으로
        #   빠졌다. 이미 만든 단계는 분모에 남아야 한다(그래야 회귀로 태그가 사라진 것이 잡힌다).
        def _pv(x: str) -> tuple:
            return tuple(int(n) if n.isdigit() else 0 for n in re.findall(r"\d+", x))
        outside = {f for f in funcs
                   if (p := phase_of.get(f, "").strip()) and p not in ("", "-", "—")
                   and _pv(p) > _pv(lock)}
        if outside:
            by_phase: dict[str, int] = {}
            for f in outside:
                by_phase[phase_of[f]] = by_phase.get(phase_of[f], 0) + 1
            note(f"제품 Phase 잠금은 **{lock}** 이다 — 잠금 밖 기능 {len(outside)}건을 축 B "
                 f"분모에서 제외("
                 + " · ".join(f"{k} {v}건" for k, v in sorted(by_phase.items()))
                 + f"): {sorted(outside)[:6]} … 착수 전이라 코드가 없는 것이 정상이다. "
                   "통과가 아니라 **미검사**다 — 그 Phase 를 열면 자동으로 검사 대상이 된다")
            funcs = funcs - outside
    elif manual.get("phase_of"):
        note("STATE.yaml 에서 `phase_lock` 을 읽지 못했다 — 잠금 밖 Phase 를 «빼지 않고» 전부 센다. "
             "잠금을 모른 채 빼면 진짜 미구현이 조용히 사라지므로, 모를 때는 다 세는 쪽이 안전하다")

    if pending:
        # ⚠️ 여기 적혀 있는데 코드에 ID 가 있으면 **목록이 낡은 것**이다. 그대로 두면
        #    구현이 끝난 기능이 영영 미검사로 남아 진짜 미매핑을 가려준다.
        done = sorted(f for f in pending if any(f in k or k in f for k in ids))
        if done:
            add("보통",
                f"axis_b_pending 에 적혀 있는데 코드에 ID 가 있다: {done[:6]}",
                "구현이 끝난 것이다 — TRACE.yaml 의 axis_b_pending 에서 그 줄을 지울 것")
        # ⚠️ **ID 만 보면 못 잡는다.** ID 는 사람이 손으로 다는데, 목록에 오른 기능은
        #    분모에서 빠져 있어 안 달아도 검사가 빨개지지 않는다 — 달 이유가 사라진다.
        #    그래서 **면제와 무관하게 갱신되는 신호**(원장 status: done)를 함께 본다.
        #    2026-08-27 실측: 이 교차가 없어서 끝난 기능 2건이 넉 달간 목록에 갇혀 있었고
        #    그동안 검사는 매번 통과했다.
        claimed = sorted(f for f in (pending & plan_done) if f not in done)
        if claimed:
            add("보통",
                f"axis_b_pending 에 있는데 **원장은 done 이다**: {claimed[:6]}",
                "구현이 끝났는데 코드에 추적 ID 가 없어 목록에 갇혀 있다 — "
                "그 파일 머리에 [FN-<ID>] 를 달고 axis_b_pending 에서 그 줄을 지울 것")
        note(f"S5 기능 {len(pending)}건은 **미구현**이라 매핑 대상에서 뺐다"
             f"(TRACE.yaml axis_b_pending): {sorted(pending)[:6]} … 통과가 아니라 미검사다")
        funcs = funcs - pending
    if not ids:
        note("코드 내 추적 ID 0건 — 축 B 전체 추적 불가(통과 아님). "
             "`R_Implementation_Build` «추적성» 규약대로 요구사항 ID docstring 부여가 선행 과제")
        return "부트스트랩"

    # ★ 반대 방향 — **코드에만 있는 ID(유령)**. 위 검사는 S5 → 코드만 본다. 그래서 S5 에
    #   행을 안 만들고 코드에 [FN-…] 만 단 기능은 분모에 없어 **한 번도 안 걸렸다.**
    #   2026-10-15 Web_Example 실측: 앱 검색 기능(D3-G1-F7)이 코드 태그만 있고 S5·S4·S6 에 없는데
    #   n_ids 53→54 만 찍히고 「문제 없음」이었다. 전체 S5(폐기·잠금 밖 포함)와 대조한다.
    all_funcs = manual["funcs"] | retired
    doc_ids = manual.get("doc_ids") or set()
    # ⚠️ 문서(S4·S5) 어느 칸에든 적힌 번호는 유령이 아니다 — 케이스·화면 번호가 «기능 행이 아니라서» 잡히던 오탐(2026-10-19).
    ghosts = sorted(k for k in ids
                    if not any(f in k or k in f for f in all_funcs)
                    and k not in doc_ids and not any(d in k for d in doc_ids if len(d) >= 5))
    if ghosts:
        add("보통",
            f"코드에만 있는 추적 ID {len(ghosts)}건(S5 에 행이 없다): {ghosts[:6]}",
            "S5.구현대상에 기능 행을 추가하고 S4 여정·S6 완성기준을 잇거나, 잘못 단 태그면 지울 것")

    mapped = {f for f in funcs if any(f in k or k in f for k in ids)}
    unmapped = funcs - mapped
    if funcs and unmapped:
        add("보통",
            f"S5 기능 {len(unmapped)}/{len(funcs)}건이 코드 추적 ID와 미매핑: {sorted(unmapped)[:6]}",
            "해당 기능 구현부에 [FN-XX] docstring 부여 또는 미구현이면 S6 Phase 확인")
        return "부분"
    return "정상"


# ────────────────────────── 보고 ──────────────────────────

def load_state() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(root: str, snap: dict) -> None:
    st = load_state()
    st[root] = snap
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def report(root: str, snap: dict, prev: dict, out_path: str) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"# 추적성 스캔 보고 — {now}", "",
             f"- 대상: `{root}`",
             f"- 설정: {snap['config_source']} · 모드: **{snap['mode']}**",
             f"- 스냅샷: 표 {snap['n_tables']} · 컬럼 {snap['n_columns']} · 추적ID {snap['n_ids']}",
             ""]
    if prev:
        diffs = [f"{k}: {prev[k]} → {snap[k]}" for k in ("n_tables", "n_columns", "n_ids")
                 if prev.get(k) != snap.get(k)]
        lines += ["## 전회 대비 변경", ""] + ([f"- {d}" for d in diffs] or ["- 없음"]) + [""]
    if notes:
        lines += ["## 미검사 (통과 아님)", ""] + [f"- {n}" for n in notes] + [""]
    if findings:
        lines += [f"⚠️ **{len(findings)}건 발견** (심각도순)", "",
                  "| 심각도 | 문제 | 개선안 |", "| :--- | :--- | :--- |"]
        for sev, msg, fix in sorted(findings, key=lambda x: SEV.get(x[0], 9)):
            lines.append(f"| {sev} | {msg} | {fix} |")
    else:
        lines.append("✅ **검사한 범위에서 문제 없음**"
                     + (" — 단 위 '미검사' 항목이 남아 있다." if notes else ""))
    lines.append("")

    body = "\n".join(lines)
    old = ""
    if os.path.exists(out_path):
        old = open(out_path, encoding="utf-8").read()
        parts = re.split(r"(?m)^# 추적성 스캔 보고", old)
        old = "".join("# 추적성 스캔 보고" + p for p in parts[1:3])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(body + "\n" + old)


def main() -> int:
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    manual_path = os.path.join(root, "docs", "pjt-start", "MANUAL.xlsx")

    # ⚠️ **「파일 없음」과 「openpyxl 없음」을 갈라야 한다.**
    #    예전에는 read_manual 이 둘 다 None 을 돌려주고 호출부가 뭉뚱그려
    #    「MANUAL.xlsx 없음」이라고 적었다. 2026-08-06 CI 에서 openpyxl 이 없어 실패했는데
    #    로그는 「파일 없음」이라 해서, 있는 파일을 찾아 헤맸다. **틀린 이유를 대는 오류가 더 나쁘다.**
    #    설계 의도도 이쪽이다 — 이 파일 머리말이 「openpyxl 이 없으면 축 A 를 건너뛰고
    #    그 사실을 보고한다」고 적어 두었다. 그런데 실제로는 exit 2 로 죽었다.
    if not os.path.exists(manual_path):
        print(f"[trace_scan] 대상 아님 — {manual_path} 없음 "
              "(/pjt-start 산출물이 있는 프로젝트에서 실행할 것)")
        return 2

    cfg = load_config(root)
    manual = read_manual(root)
    if manual is None:
        # 파일은 있는데 못 읽었다 = openpyxl 부재. 축 A 는 미검사로 남기고 나머지를 본다.
        manual = {"unreadable": True, "sheets": [], "tables": {}, "columns": {},
                  "funcs": set(), "scens": set()}

    schema = read_schema_files(root, cfg.get("schema_files") or [])
    live = read_live_db(root, cfg)
    check_axis_a(manual, schema, live)

    ids = scan_trace_ids(root, cfg.get("code_globs") or [])
    pend = cfg.get("axis_b_pending")
    mode = check_axis_b(manual, ids, set(pend) if isinstance(pend, list) else None,
                        read_plan_done(root), read_phase_lock(root))
    if not manual.get("unreadable"):
        check_axis_b2(manual, root)

    snap = {"n_tables": len(manual["tables"]),
            "n_columns": sum(len(v) for v in manual["columns"].values()),
            "n_ids": len(ids), "mode": mode,
            "config_source": cfg.get("_source", "?"),
            "at": datetime.now().isoformat(timespec="seconds")}
    prev = load_state().get(root, {})

    out = os.path.join(root, "docs", "pjt-start", "trace_scan_report.md")
    report(root, snap, prev, out)
    save_state(root, snap)

    head = f"[trace_scan] {datetime.now():%Y-%m-%d %H:%M} — "
    if findings:
        print(head + f"{len(findings)}건 발견 → {out}")
        for sev, msg, _ in sorted(findings, key=lambda x: SEV.get(x[0], 9))[:5]:
            print(f"  [{sev}] {msg}")
    else:
        print(head + "문제 없음 ✓" + (f" (미검사 {len(notes)}건)" if notes else ""))
    for n in notes:
        print(f"  · 미검사: {n}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
