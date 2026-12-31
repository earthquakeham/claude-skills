#!/usr/bin/env python3
"""db_advisor_guard — Supabase 점검(Advisors) 기준을 DB 를 만들 때부터 지키게 한다.

왜 (2026-11-30 Web_Example 실측):
  Supabase 가 스스로 점검해 경고 78건을 냈다. 그중 10건은 마이그레이션을 쓸 때 한 줄만 달리 썼으면
  생기지 않았다 — 규칙 안 auth.uid() 를 감싸지 않음 · 함수 search_path 미지정 · 트리거 함수 외부 호출.
  점검은 Supabase 관리 화면에만 있어 아무도 안 봤다.

두 겹:
  static [파일…]  커밋 때 — 스테이징된(또는 지정한) 마이그레이션 SQL 을 글자로 검사한다. 네트워크 없음.
      ① 정책(create/alter policy) 안의 auth.uid()·auth.jwt()·auth.role() 를 (select …) 로 감싸지 않았다
      ② create function 에 set search_path 가 없다
      ③ security definer 트리거 함수인데 같은 파일에 revoke execute … from anon/public 이 없다
      ④ 정책 안 함수(is_admin(…) 등)를 (select …) 밖에서 부른다 — 줄마다 다시 계산(2026-12-14 MyCompany).
         Supabase 점검(auth_rls_initplan)은 auth.*() 만 보므로 live 로는 안 잡힌다 — 이미 있는 규칙은
         optimize-db 의 pg_inspect.py(rls_per_row)로 본다.
      면제: 그 문장 안에 `-- advisor-ok: <사유>` 주석.
  live [루트]     적용 뒤 — `supabase db advisors --remote` 를 돌려 기준선(docs/pjt-start/ADVISOR_BASELINE.txt)에
      없는 새 경고만 실패로 낸다. 일부러 남기는 것은 기준선에 사유와 함께 둔다. --seed 는 지금 상태를 기준선으로 적는다.

종료코드: 0 통과 · 1 위반 · 3 검사 못 함(supabase CLI·연결 없음 — 통과 아님).
"""
import json, os, re, subprocess, sys

SQL_GLOB_DIR = "supabase/migrations"  # 앱이 하위 폴더에 있어도(frontend/supabase/migrations) 인식한다


def _is_migration(p: str) -> bool:
    return p.endswith(".sql") and (p.startswith(SQL_GLOB_DIR + "/") or ("/" + SQL_GLOB_DIR + "/") in p)


def _cli_dir(root: str) -> str:
    """supabase link 정보(supabase/.temp)가 있는 폴더 — 루트 또는 한 단계 아래(frontend/ 등)."""
    for d in [root] + sorted(os.path.join(root, x) for x in os.listdir(root) if not x.startswith(".")):
        if os.path.isdir(os.path.join(d, "supabase")):
            return d
    return root
BASELINE = "docs/pjt-start/ADVISOR_BASELINE.txt"


# ── 규칙 안 함수가 줄마다 도는가 (2026-12-14 MyCompany 실측) ───────────────────────────
# Supabase 점검(auth_rls_initplan)은 auth.uid() 만 본다. 그 바깥의 is_admin(…)·mall.can_use(…) 를
# (select …) 로 감싸지 않으면 줄마다 다시 부른다(security definer 라 펼쳐 넣지도 못한다) — 주문 4만 5천 건
# 읽기 20.7초 → 감싸고 0.18초. 73곳이 이 검사기를 통과했다. 같은 판정이 세 곳에 있다(함께 고친다):
#   이 파일 · ${CLAUDE_SKILL_DIR}/shared/tools/templates/db_advisor_guard.py · optimize-db/tools/pg_inspect.py
_CALL = re.compile(r"([a-z_][\w$]*(?:\.[a-z_][\w$]*)?)\s*\(")
_NOT_FN = {"select", "exists", "in", "any", "all", "some", "array", "and", "or", "not", "case", "when", "then",
           "else", "values", "row", "cast", "coalesce", "nullif", "greatest", "least", "lower", "upper", "now",
           "current_setting", "using", "check", "with", "on", "to", "for", "where", "from", "as", "is", "like",
           "ilike", "similar", "between", "over", "filter", "within", "auth.uid", "auth.jwt", "auth.role"}


def per_row_calls(expr: str) -> list:
    """규칙 식에서 (select …) 밖에서 부르는 함수 — 줄마다 다시 계산된다. auth.*() 는 위 ① 이 따로 본다."""
    s = (expr or "").lower()
    out, stack, i, n = [], [], 0, len(s)
    while i < n:
        c = s[i]
        if c == "'":
            j = s.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == "(":
            stack.append(bool(re.match(r"\(\s*select\b", s[i:])))
        elif c == ")":
            if stack:
                stack.pop()
        elif (c.isalpha() or c == "_") and (i == 0 or not (s[i - 1].isalnum() or s[i - 1] in "_.$")):
            m = _CALL.match(s, i)
            if m:
                if m.group(1) not in _NOT_FN and not any(stack):
                    out.append(m.group(1))
                i = m.end() - 1
                continue
            while i < n and (s[i].isalnum() or s[i] in "_.$"):
                i += 1
            continue
        i += 1
    return out


def _strip_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def static_findings(name: str, sql: str) -> list:
    out = []
    stmts = re.split(r";\s*(?:\n|$)", sql)
    file_nc = _strip_comments(sql).lower()
    for st in stmts:
        if "advisor-ok:" in st:
            continue
        s = _strip_comments(st)
        low = s.lower()
        head = " ".join(low.split()[:6])
        if re.search(r"\b(create|alter)\s+policy\b", low):
            bare = [m for m in re.finditer(r"auth\.(uid|jwt|role)\(\)", low)
                    if not re.search(r"\(\s*select\s+$", low[:m.start()])]
            if bare:
                pol = re.search(r"policy\s+(\"[^\"]+\"|\S+)", s, re.I)
                out.append(f"{name}: 정책 {pol.group(1) if pol else '?'} — auth.{bare[0].group(1)}() 를 (select auth.{bare[0].group(1)}()) 로 감싼다(행마다 재계산)")
        if re.match(r"\s*(create|alter)\s+policy\b", low):
            fns = per_row_calls(low)
            if fns:
                pol = re.search(r"policy\s+(\"[^\"]+\"|\S+)", s, re.I)
                out.append(f"{name}: 정책 {pol.group(1) if pol else '?'} — {fns[0]}(…) 를 (select {fns[0]}(…)) 로 감싼다(줄마다 다시 부른다)")
        if re.search(r"\bcreate\s+(or\s+replace\s+)?function\b", low):
            fn = re.search(r"function\s+([\w.\"]+)", s, re.I)
            fname = fn.group(1) if fn else "?"
            if "search_path" not in low:
                out.append(f"{name}: 함수 {fname} — set search_path = '' (또는 public) 를 적는다")
            if "security definer" in low and re.search(r"returns\s+trigger", low):
                short = fname.split(".")[-1].strip('"').lower()
                if not re.search(rf"revoke\s+execute\s+on\s+function\s+[\w.\"]*{re.escape(short)}\b[\s\S]*?from[^;]*\b(anon|public)\b", file_nc):
                    out.append(f"{name}: 트리거 함수 {fname} — revoke execute on function … from public, anon, authenticated 를 같은 파일에 둔다")
    return out


def staged_migrations() -> list:
    r = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=AM"], capture_output=True, text=True)
    return [p for p in r.stdout.split() if _is_migration(p)]


def cmd_static(paths: list) -> int:
    paths = paths or staged_migrations()
    bad = []
    for p in paths:
        try:
            bad += static_findings(os.path.basename(p), open(p, encoding="utf-8").read())
        except OSError as e:
            print(f"db_advisor_guard static: 모름 — {p} 를 못 읽었다({e})"); return 3
    if bad:
        print(f"db_advisor_guard static: {len(bad)}건 — Supabase 점검 기준 위반(면제는 문장 안 `-- advisor-ok: 사유`)")
        for b in bad: print("  ✗", b)
        return 1
    print(f"db_advisor_guard static: 통과 — 마이그레이션 {len(paths)}개")
    return 0


def _key(i: dict) -> str:
    return f"{i.get('name')}|{' '.join(str(i.get('detail') or '').replace(chr(92) + '`', '`').split())}"


def cmd_live(root: str, seed: bool) -> int:
    try:
        r = subprocess.run(["supabase", "db", "advisors", "--remote", "-o", "json"], cwd=_cli_dir(root),
                           capture_output=True, text=True, timeout=180)
        items = json.loads(r.stdout)
        assert isinstance(items, list)
    except Exception as e:
        print(f"db_advisor_guard live: 모름 — supabase 점검을 못 돌렸다({type(e).__name__}) · CLI 로그인·link 를 확인"); return 3
    keys = {_key(i): i for i in items if i.get("level") in ("ERROR", "WARN")}
    bp = os.path.join(root, BASELINE)
    if seed:
        os.makedirs(os.path.dirname(bp), exist_ok=True)
        with open(bp, "w", encoding="utf-8") as f:
            f.write("# Supabase 점검 기준선 — 여기 있는 경고는 봐준다. 일부러 남기는 것은 줄 끝에 `  # 사유` 를 단다.\n")
            for k in sorted(keys): f.write(k + "\n")
        print(f"db_advisor_guard live: 기준선 {len(keys)}건 기록 → {BASELINE}"); return 0
    if not os.path.exists(bp):
        print(f"db_advisor_guard live: 모름 — 기준선 없음({BASELINE}) · 한 번 --seed"); return 3
    base = {l.split("  #")[0].strip() for l in open(bp, encoding="utf-8") if l.strip() and not l.startswith("#")}
    new = [keys[k] for k in keys if k not in base]
    gone = len(base - set(keys))
    if new:
        print(f"db_advisor_guard live: 새 경고 {len(new)}건(기준선 {len(base)} · 사라진 것 {gone})")
        for i in new: print(f"  ✗ {i.get('level')} {i.get('name')} — {' '.join(str(i.get('detail')).split())[:160]}")
        return 1
    print(f"db_advisor_guard live: 통과 — 새 경고 없음(기준선 {len(base)} · 지금 {len(keys)} · 사라진 것 {gone})")
    return 0


def selftest() -> int:
    cases = {
        "create policy p on t using (auth.uid() = user_id);": 1,
        "create policy p on t using ((select auth.uid()) = user_id);": 0,
        "alter policy \"own\" on t with check (auth.uid() is not null);": 1,
        "create policy p on t using (auth.uid() = u); -- advisor-ok: 테스트": 0,
        "create policy p on mall.t using (mall.can_use((select auth.uid())));": 1,
        "create policy p on mall.t using ((select mall.can_use((select auth.uid()))));": 0,
        "alter policy p on t using (is_admin((select auth.uid()))) with check (is_admin((select auth.uid())));": 1,
        "create policy p on t using (coalesce(owner, 'f(x)') = (select auth.uid())::text);": 0,
        "create policy p on t using (exists (select 1 from m where m.f(m.id)));": 0,
        "create function f() returns int language sql as $$ select 1 $$;": 1,
        "create function f() returns int language sql set search_path = '' as $$ select 1 $$;": 0,
        ("create or replace function public.h() returns trigger language plpgsql security definer "
         "set search_path = public as $$ begin return new; end $$;"): 1,
        ("create or replace function public.h() returns trigger language plpgsql security definer "
         "set search_path = public as $$ begin return new; end $$;\n"
         "revoke execute on function public.h() from public, anon, authenticated;"): 0,
    }
    for sql, n in cases.items():
        got = len(static_findings("t.sql", sql))
        assert got == n, (sql, got, static_findings("t.sql", sql))
    k = _key({"name": "x", "detail": "Table \\`public.a\\`  has"})
    assert k == "x|Table `public.a` has", k
    assert _is_migration("supabase/migrations/1_a.sql") and _is_migration("frontend/supabase/migrations/1_a.sql")
    assert not _is_migration("docs/supabase/migrations.md") and not _is_migration("frontend/src/a.sql")
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        assert _cli_dir(t) == t
        os.makedirs(os.path.join(t, "frontend", "supabase"))
        assert _cli_dir(t) == os.path.join(t, "frontend")
        os.makedirs(os.path.join(t, "supabase"))
        assert _cli_dir(t) == t  # 루트가 먼저
    print(f"db_advisor_guard --selftest: 통과 — 글자 검사 {len(cases)}건 · 기준선 열쇠 1건 · 위치 찾기 7건"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a: sys.exit(selftest())
    if a and a[0] == "live":
        rest = [x for x in a[1:] if not x.startswith("--")]
        sys.exit(cmd_live(rest[0] if rest else ".", "--seed" in a))
    if a and a[0] == "static": a = a[1:]
    sys.exit(cmd_static(a))
