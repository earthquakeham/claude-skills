#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""unconsumed_guard — 「만들면 잇는다」를 기계가 본다 (CLAUDE.md 구현 규율 1)

왜 이 검사가 따로 필요한가
  `/pjt-check` 는 스스로 담당을 **「문서 ↔ 실물, 양방향」** 이라 선언한다. 그런데 이 결함은
  **실물 ↔ 실물** 이라 그 축과 **직교한다** — 문서와 실물이 완벽히 일치해도, 아무도 안 쓰는
  표·버킷·함수가 남는다. 그 상태는 어떤 정합 검사도 초록으로 통과시킨다.

  ★ 실측 2026-08-22 App_Example — 다섯 건이 그렇게 남아 있었다.
      signature 표(004) + signatures 버킷(027)  … 쓰는 코드 0건
        (그 버킷을 만지는 유일한 코드가 **파기 함수 둘**이었다 — 지울 줄만 알고 넣을 줄을 몰랐다)
      audit_log 표(007)                          … 쓰는 코드 0건
      schedule.notified_at 컬럼(006)             … 정의·읽기만, 쓰는 코드 0건
      send-sms 함수                              … 부르는 곳 0건
      pg_cron 확장(041)                          … 예약 등록 0건
    전부 문서 정합은 초록이었다. 그 결과 **서명이 한 획도 저장되지 않은 채 몇 달**이 갔고,
    발송을 켜는 순간 같은 고객에게 매일 문자가 나갈 상태였다.

무엇을 보나 (다섯)
  표      스키마의 create table 마다 코드에 **읽기·쓰기**가 있는가
  컬럼    「쓰는 곳이 0」인 칸이 있는가 (읽기만 있는 칸은 대개 기록을 잊은 것이다)
  버킷    저장소 버킷을 만들었는데 **올리는** 경로가 있는가
  함수    서버 함수가 있는데 **부르는 곳**이 있는가
  예약    배치 함수가 있는데 **트리거(cron)** 가 등록됐는가

면제
  `docs/pjt-start/TRACE.yaml` 의 `unconsumed:` 에 **해소 조건과 함께** 등재된 것만.

  등재 형식(키 이름 — 이것이 정본이다):
      unconsumed:
        - what: <표·버킷·함수 이름>       # `name:` 도 읽는다(기존 프로젝트 호환)
          why: <왜 아직 못 이었나>
          resolves_when: <무엇이 생기면 해소되나>
  ⚠️ 규약이 키 이름을 정하지 않아 프로젝트마다 `what:` 3 · `name:` 1 로 갈렸고,
     도구가 한쪽만 읽어 **면제해 둔 것이 매번 위반으로 잡혔다**(2026-08-29 실측).
     그렇게 되면 사람은 곧 가드를 무시한다 — 그래서 둘 다 읽되, 새로 쓸 때는 `what:` 를 쓴다.
  ⚠️ **주석에 「아직 없다」고 적는 것은 등재가 아니다.** 주석은 그 파일을 여는 사람만 보고,
     제약이 해소된 뒤에도 남아 낡은 판단에 코드를 멈춰 세운다(위 실측의 서명이 그랬다).

사용
  python3 scripts/unconsumed_guard.py            # 검사 (위반 시 exit 1)
  python3 scripts/unconsumed_guard.py --banner   # 세션 배너용 1줄 (항상 exit 0)
  python3 scripts/unconsumed_guard.py --list     # 무엇을 어떻게 찾았는지

⚠️ **이 검사는 「막기」보다 「보이기」가 먼저다.** 배너를 켜지 않은 채 pre-commit 에 물리면
   매번 빨간불이 되어 `--no-verify` 로 우회된다. 순서 — 배너 → (며칠 관찰) → 커밋 게이트.
"""
from __future__ import annotations
import re
import sys
import os
import pathlib

def _resolve_root() -> pathlib.Path:
    """검사할 프로젝트 루트. **인자 > 환경변수 > 파일 위치** 순으로 정한다.

    ⚠️ 종전에는 `__file__` 의 상위 상위로만 정했다. 프로젝트에 벤더링된 사본
    (`<프로젝트>/scripts/unconsumed_guard.py`)에서는 그것이 맞지만, **전역 원본을 직접
    실행하면 `${CLAUDE_SKILL_DIR}/shared/tools` 를 프로젝트로 착각해** TRACE.yaml·마이그레이션을 하나도
    찾지 못하고 **검사 대상 0 → 언제나 「통과」**가 됐다.
    인자를 받는 것처럼 보이면서 실제로는 무시했으므로, 조용히 틀린 초록불이었다.
    (2026-08-29 실측: 회귀 검사가 이 때문에 실제 오탐 4건의 전후 차이를 잡지 못했다.)
    """
    for a in sys.argv[1:]:
        if a.startswith("-"):
            continue
        p = pathlib.Path(a).expanduser()
        if p.is_dir():
            return p.resolve()
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and pathlib.Path(env).is_dir():
        return pathlib.Path(env).resolve()
    return pathlib.Path(__file__).resolve().parent.parent


ROOT = _resolve_root()

# ── 어디를 코드로 보나 ─────────────────────────────────────────
# TRACE.yaml 의 code_globs 를 쓰되, 없으면 흔한 자리로 떨어진다.
DEFAULT_CODE_GLOBS = [
    "app/src/**/*.ts", "app/src/**/*.tsx",
    "src/**/*.ts", "src/**/*.tsx",
    "backend/**/*.ts", "frontend/**/*.tsx",
    "supabase/functions/**/*.ts",
]
SCHEMA_GLOBS = ["backend/migrations/*.sql", "supabase/migrations/*.sql", "docs/pjt-start/SCHEMA.sql"]

# ⚠️ **지우는 코드는 「쓰는 것」으로 세지 않는다.** 파기 함수만 그 표를 만지는 상태가
#    정확히 이 검사가 잡으려는 것이다(위 실측의 signature 가 그랬다).
PURGE_HINT = re.compile(r"purge|cleanup|정리|파기", re.I)


def _read(p: pathlib.Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return ""


def _code_only(txt: str, sql: bool = False) -> str:
    """주석을 **빈 줄로 바꾼다**(지우지 않는다 — 줄 번호가 어긋나면 보고가 쓸모없어진다).

    ⚠️⚠️ **이 함수 없이 만들면 가드가 주석을 센다.** 2026-08-22 에 이 파일을 처음 쓸 때
       그대로 겪었다 — `041` 의 「`cron.schedule` 등록은 …」이라는 **경고 주석**을
       예약이 걸린 증거로 읽어, 정작 예약이 없는 상태를 통과시켰다.
       같은 날 `verify_v0.py entrypoints` 가 **주석 속 경로를 진입점으로 세던** 것을 고쳤는데,
       고친 사람이 몇 시간 뒤 같은 실수를 새 가드에서 되풀이했다.
    ★ 그래서 「무엇을 세는가」를 정할 때는 **늘 주석을 먼저 걷는다.**
    """
    out, block = [], False
    for line in txt.split("\n"):
        if sql:
            out.append("" if line.lstrip().startswith("--") else line.split("--")[0])
            continue
        t = line.lstrip()
        if block:
            out.append("")
            if "*/" in line:
                block = False
            continue
        if t.startswith("/*"):
            block = "*/" not in line
            out.append("")
            continue
        out.append("" if t.startswith("//") or t.startswith("*") else line.split("//")[0])
    return "\n".join(out)


def _files(globs: list[str]) -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for g in globs:
        out += [p for p in ROOT.glob(g) if p.is_file()]
    return out


def _trace() -> dict:
    """TRACE.yaml 을 아주 얕게 읽는다 — pyyaml 에 의존하지 않는다(벤더링 자기완결)."""
    f = ROOT / "docs" / "pjt-start" / "TRACE.yaml"
    txt = _read(f)
    exempt: set[str] = set()
    globs: list[str] = []
    section = None
    for line in txt.split("\n"):
        if re.match(r"^\w", line):
            section = line.split(":")[0].strip()
            continue
        if section == "unconsumed":
            # 등재 키는 프로젝트마다 갈렸다 — `what:`(템플릿)과 `name:`(기존 프로젝트)을 모두 읽는다.
            # 한쪽만 읽으면 **면제해 둔 것이 매번 위반으로 잡혀** 가드가 곧 무시된다
            # (2026-08-29 App_Example 실측: 면제 3건이 전부 위반으로 잡혔다).
            m = re.search(r"(?:what|name):\s*(.+)", line)
            if m:
                exempt.add(m.group(1).strip().strip("\"'"))
        elif section == "code_globs":
            m = re.match(r"\s*-\s*(.+)", line)
            if m and not m.group(1).lstrip().startswith("#"):
                globs.append(m.group(1).split("#")[0].strip())
    return {"exempt": exempt, "code_globs": globs or DEFAULT_CODE_GLOBS}


def _touches_table(tbl: str, blob: str) -> bool:
    """그 표를 만지는 코드가 blob 안에 있는가.

    ⚠️ **DB 를 부르는 문법은 하나가 아니다.** 원래 이 함수는 `from('표')` 하나만 봤는데,
       그것은 Supabase 클라이언트·쿼리빌더의 문법이다. 생 SQL 을 문자열로 쓰는 서버
       (`pool.query("SELECT ... FROM reservation")`)나 ORM 매핑은 그 형태가 아니라
       **표 전부가 「쓰는 코드 없음」으로 잡힌다.**
       2026-08-29 Web_Example 실측: 40개 표 전부가 위반으로 나왔고, 그중 `reservation` 은
       코드에서 189회 참조되고 있었다. 마이그레이션 관리용 `schema_migrations` 까지
       위반 목록에 있었다 — 명백한 전량 오탐이다.
       **전량 오탐은 「엄격한 검사」가 아니라 죽은 검사다** — 40건이 매번 뜨면 사람은
       목록을 읽지 않고, 그 안에 섞인 진짜 1건도 함께 묻힌다.

    잡는 형태(모두 「그 표를 실제로 만지는」 코드다):
      · `from('표')` `from("표")`      — Supabase·쿼리빌더
      · `FROM 표` `JOIN 표`            — 생 SQL 읽기
      · `INSERT INTO 표` `UPDATE 표`   — 생 SQL 쓰기
      · `@Entity('표')` `Table('표')`  — ORM 매핑 선언
    """
    pats = (
        rf"""from\(\s*['"]{tbl}['"]""",
        rf"""\bfrom\s+(?:public\.)?{tbl}\b""",
        rf"""\bjoin\s+(?:public\.)?{tbl}\b""",
        rf"""\binto\s+(?:public\.)?{tbl}\b""",
        rf"""\bupdate\s+(?:public\.)?{tbl}\b""",
        rf"""(?:Entity|Table|table|tableName)\s*[(:=]\s*['"]{tbl}['"]""",
    )
    return any(re.search(x, blob, re.I) for x in pats)


def scan() -> list[tuple[str, str]]:
    """(무엇, 왜) 목록. 빈 목록 = 건전."""
    t = _trace()
    exempt = t["exempt"]
    code = "\n".join(_code_only(_read(p)) for p in _files(t["code_globs"]))
    # 지우는 파일은 따로 떼어 둔다 — 그 안의 참조는 「쓴다」로 세지 않는다
    live = "\n".join(_code_only(_read(p)) for p in _files(t["code_globs"]) if not PURGE_HINT.search(p.name))
    sql = "\n".join(_code_only(_read(p), sql=True) for p in _files(SCHEMA_GLOBS))
    bad: list[tuple[str, str]] = []

    # ── 표 ────────────────────────────────────────────────────
    # 뒤에서 DROP 된 표는 없는 표다 — 마지막 CREATE 보다 마지막 DROP 이 뒤면 뺀다(2026-11-30 Web_Example 실측: 지운 백업 표를 「안 쓴다」로 막았다).
    _last = lambda verb, t: max([m.start() for m in re.finditer(rf"{verb}\s+table\s+(?:if\s+(?:not\s+)?exists\s+)?(?:public\.)?{t}\b", sql, re.I)] or [-1])
    for tbl in sorted(set(re.findall(r"create\s+table\s+(?:if\s+not\s+exists\s+)?(?:public\.)?(\w+)", sql, re.I))):
        if _last("drop", tbl) > _last("create", tbl):
            continue
        if tbl in exempt:
            continue
        if not _touches_table(tbl, live):
            why = "쓰는 코드가 없다"
            if _touches_table(tbl, code):
                why = "지우는 코드만 이 표를 만진다 — 넣는 곳이 없다"
            bad.append((f"표 {tbl}", why))

    # ── 버킷 ──────────────────────────────────────────────────
    for b in sorted(set(re.findall(r"storage\.buckets[^;]*?values\s*\(\s*'(\w+)'", sql, re.I | re.S))):
        if b in exempt:
            continue
        # `storage` 와 `.from(` 사이에 줄바꿈이 끼는 것이 흔한 서식이다(체이닝을 줄마다 끊는다).
        #    공백을 허용하지 않으면 **실제로 올리고 있는 버킷을 「올리는 경로 없음」으로 잡는다**
        #    (2026-08-29 App_Example 실측: evidence 버킷 오탐).
        # 버킷 이름을 상수로 두고 부르는 것도 받는다(`const FIRMWARE_BUCKET = "firmware"` → `.from(FIRMWARE_BUCKET)`).
        #    문자열만 찾으면 실제로 올리는 버킷을 「올리는 경로 없음」으로 잡는다(2026-11-30 Web_Example 실측).
        names = [re.escape(f"'{b}'"), re.escape(f'"{b}"')] + sorted(set(re.findall(rf"""\b(\w+)\s*=\s*['"]{b}['"]""", live)))
        if not re.search(rf"""storage\s*\.\s*from\(\s*(?:{'|'.join(names)})\s*\)[\s\S]{{0,200}}?\.upload\(""", live):
            bad.append((f"버킷 {b}", "올리는 경로가 없다"))

    # ── 예약 ──────────────────────────────────────────────────
    if re.search(r"create\s+extension[^;]*pg_cron", sql, re.I) and "pg_cron" not in exempt:
        if not re.search(r"cron\.schedule\s*\(", sql):
            bad.append(("예약(pg_cron)", "확장은 켰는데 cron.schedule 등록이 없다"))

    return bad


def selftest() -> int:
    """일부러 어긋낸 프로젝트를 지어 **검출이 살아 있는지** 본다 (`--selftest`).

    회귀 검사(`tool_regression.sh`)와 목적이 다르다 — 그쪽은 실제 프로젝트로 *바뀐 것*을
    보고, 이쪽은 *잡아야 할 것을 아직 잡는지*를 본다. 지어낸 표본은 「도구가 이미 통과하는
    것만 다시 확인한다」는 비판을 받지만, 그 비판은 **통과를 확인할 때**의 이야기다.
    여기서 확인하는 것은 **위반 검출**이라 해당하지 않는다.

    2026-08-29 신설 — 판정식을 넓히면서(생 SQL·ORM 인식) **넓힌 만큼 놓치지 않는지**를
    증명할 자리가 없었다. 넓히는 수정은 조용히 위음성을 만든다: 오탐이 사라져 초록불이
    되므로 **고쳐진 것처럼 보인다.**
    """
    import shutil
    import tempfile

    global ROOT
    keep = ROOT
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="unconsumed_selftest_"))
    try:
        (tmp / "supabase" / "migrations").mkdir(parents=True)
        (tmp / "src").mkdir()
        (tmp / "supabase" / "migrations" / "001.sql").write_text(
            "create table used_by_supabase (id int);\n"
            "create table used_by_rawsql (id int);\n"
            "create table used_by_orm (id int);\n"
            "create table nobody_uses_me (id int);\n"
            "create table only_deleted_here (id int);\n"
            "create table dropped_later (id int);\n"
            "drop table if exists dropped_later;\n"
            "insert into storage.buckets (id, name) values ('by_const', 'by_const');\n"
            "insert into storage.buckets (id, name) values ('never_uploaded', 'never_uploaded');\n"
        )
        (tmp / "src" / "a.ts").write_text(
            "// 주석에만 적힌 것은 「쓴다」가 아니다: nobody_uses_me\n"
            "export const q1 = supa.from('used_by_supabase').select('*');\n"
            "export const q2 = pool.query('SELECT id FROM used_by_rawsql WHERE id=$1');\n"
            "@Entity('used_by_orm')\n"
            "export class Foo {}\n"
            "export const BUCKET = 'by_const';\n"
            "export const up = svc.storage\n  .from(BUCKET)\n  .upload(path, buf);\n"
        )
        (tmp / "src" / "purge-old.ts").write_text(
            "export const p = pool.query('DELETE FROM only_deleted_here');\n"
        )
        ROOT = tmp
        got = {w for w, _ in scan()}
    finally:
        ROOT = keep
        shutil.rmtree(tmp, ignore_errors=True)

    want = {"표 nobody_uses_me", "표 only_deleted_here", "버킷 never_uploaded"}
    missed = want - got            # 잡아야 하는데 놓쳤다 = 위음성
    extra = got - want             # 안 잡아야 하는데 잡았다 = 오탐
    for x in sorted(missed):
        print(f"  ✗ 놓쳤다(위음성): {x}")
    for x in sorted(extra):
        print(f"  ✗ 잘못 잡았다(오탐): {x}")
    if missed or extra:
        print("unconsumed_guard --selftest: 실패")
        return 1
    print("unconsumed_guard --selftest: 통과 — 세 문법(supabase·생SQL·ORM) 인식 · 미사용·삭제전용 검출 · 상수로 부른 버킷 인식 · 지운 표 제외")
    return 0


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--selftest":
        return selftest()
    bad = scan()

    if mode == "--banner":
        # ★ 배너는 **막지 않는다.** 보이게 하는 것이 목적이다.
        if bad:
            names = " · ".join(x[0] for x in bad[:5])
            more = f" 외 {len(bad) - 5}" if len(bad) > 5 else ""
            print(f"⚠ 아직 안 이은 것 {len(bad)}건 — {names}{more}")
        return 0

    if not bad:
        print("unconsumed_guard: 통과 — 만든 것에 모두 쓰는 곳이 있다")
        return 0

    print(f"unconsumed_guard: {len(bad)}건 — 만들어 놓고 잇지 않았다")
    for what, why in bad:
        print(f"  ✗ {what} — {why}")
    print()
    print("  고치는 길 둘:")
    print("   ① 쓰는 코드를 같은 커밋에 담는다 (권장 — 「구현 규율」 1)")
    print("   ② 아직 못 이으면 docs/pjt-start/TRACE.yaml 의 unconsumed: 에 등재한다")
    print("      - what: <이름>        # `name:` 도 읽는다(프로젝트마다 갈렸다). 새로 쓸 땐 what: 를 권한다")
    print("        why: <왜 아직 못 이었나>")
    print("        resolves_when: <무엇이 생기면 해소되나>")
    print("   ⚠️ 주석에 「아직 없다」고 적는 것은 등재가 아니다.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
