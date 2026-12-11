#!/usr/bin/env python3
"""optimize-sns Metricool 검사. 종료코드: 0 통과 · 1 위반 · 3 확인 못 한 것 또는 남은 일 있음

  check_metricool.py catalog   점검표 형식 검사(필수 칸·등급·관점·확인 날짜·삭제 기록)
  check_metricool.py init      진행표 state/account.json 을 만들거나 새 항목을 더한다
  check_metricool.py done      진행표의 모든 항목이 끝났는지 판정한다

진행표 항목 status: ok · applied(+verified) · todo(+who me|user) · deferred · na · handoff · unknown
scope 가 brand·network 인 항목은 brands: {<브랜드>: {status, value}} 로 브랜드마다 적을 수 있다.
"""
import datetime as dt
import json
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
CATALOG = HERE / "catalog.json"
LEDGER = HERE / "catalog_ledger.txt"
STATE = pathlib.Path(os.environ.get("OPTIMIZE_METRICOOL_STATE") or HERE / "state") / "account.json"
REQUIRED = ["id", "scope", "area", "item", "where", "path", "recommend", "why", "grade", "source", "verified", "lens"]
SCOPES = {"account", "brand", "network"}
WHERE = {"web", "user_only", "mcp", "policy"}
GRADES = {"official", "screen", "blog", "case", "claim"}
LENSES = {"growth", "automation", "safety", "hygiene"}
STATUS = {"ok", "applied", "todo", "deferred", "na", "handoff", "unknown"}
NEEDS_NOTE = {"deferred", "na", "handoff"}
WHY_MIN = 60
STALE_DAYS = 30


def load(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_catalog() -> int:
    data = load(CATALOG)
    items = data.get("items", [])
    fail, unknown, seen = [], [], set()
    today = dt.date.today()
    if data.get("last_research") != today.isoformat():
        unknown.append(f"오늘 조사를 끝내지 않음: 마지막 조사 {data.get('last_research', '기록 없음')}")
    for it in items:
        name = it.get("id", "?")
        for key in REQUIRED:
            if not it.get(key):
                fail.append(f"{name}: {key} 비어 있음")
        if name in seen:
            fail.append(f"{name}: id 중복")
        seen.add(name)
        if it.get("scope") not in SCOPES:
            fail.append(f"{name}: scope 잘못됨 {it.get('scope')}")
        if it.get("where") not in WHERE:
            fail.append(f"{name}: where 잘못됨 {it.get('where')}")
        if it.get("grade") not in GRADES:
            fail.append(f"{name}: 등급 잘못됨 {it.get('grade')}")
        if it.get("grade") == "official" and not it.get("official"):
            fail.append(f"{name}: 등급이 official 인데 official(공식 URL) 비어 있음")
        if it.get("grade") == "claim":
            unknown.append(f"{name}: 근거가 claim — 효과를 약속하지 않는다")
        lens = it.get("lens")
        if not isinstance(lens, list) or not lens or not set(lens) <= LENSES:
            fail.append(f"{name}: lens 는 growth·automation·safety·hygiene 중 1개 이상의 목록이어야 함")
        if len(str(it.get("why", ""))) < WHY_MIN:
            fail.append(f"{name}: why 가 {WHY_MIN}자 미만 — 무엇에 영향·켜면/끄면·왜 그 값인지 적는다")
        try:
            age = (today - dt.date.fromisoformat(it.get("verified", ""))).days
            if age > STALE_DAYS:
                unknown.append(f"{name}: {age}일 전 확인")
            if age < 0:
                fail.append(f"{name}: 미래 날짜")
        except ValueError:
            fail.append(f"{name}: 날짜 형식 잘못됨")
    known = LEDGER.read_text(encoding="utf-8").split() if LEDGER.exists() else []
    removed = {r.get("id"): r for r in data.get("removed", [])}
    for name, rec in removed.items():
        for key in ("date", "reason", "evidence"):
            if not rec.get(key):
                fail.append(f"{name}: 삭제 기록의 {key} 비어 있음")
    for name in known:
        if name not in seen and name not in removed:
            fail.append(f"{name}: 기록 없이 사라짐. 되살리거나 removed 에 이유와 근거를 적는다")
    new = sorted(x for x in seen if x not in known)
    if new and not fail:
        with LEDGER.open("a", encoding="utf-8") as f:
            f.write("".join(f"{x}\n" for x in new))
        print("새 항목 등록:", ", ".join(new))
    for line in fail:
        print("✗", line)
    for line in unknown:
        print("?", line)
    print(f"항목 {len(items)} · 위반 {len(fail)} · 모름 {len(unknown)}")
    return 1 if fail else 3 if unknown else 0


def init_state() -> int:
    items = load(CATALOG)["items"]
    state = load(STATE) if STATE.exists() else {"items": {}}
    added = [it["id"] for it in items if it["id"] not in state["items"]]
    for name in added:
        state["items"][name] = {"status": "unknown", "value": "", "note": ""}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{STATE} · 새 항목 {len(added)}")
    return 0


def judge(name: str, rec: dict, where: str, fail: list, left: list, item: str) -> None:
    st = rec.get("status")
    if st not in STATUS:
        fail.append(f"{where}: status 잘못됨 {st}")
    elif st == "unknown":
        left.append(f"? {item}({where}): 아직 읽지 않음")
    elif st == "todo":
        if rec.get("who") not in ("me", "user"):
            fail.append(f"{where}: todo 인데 who(me|user) 없음")
        else:
            left.append(f"{'내가' if rec['who'] == 'me' else '사용자가'} 할 것 · {item}({where}): {rec.get('note', '')}")
    elif st == "applied" and not rec.get("verified"):
        left.append(f"? {item}({where}): 바꿨지만 다시 읽어 확인하지 않음")
    elif st in NEEDS_NOTE and not rec.get("note"):
        fail.append(f"{where}: {st} 인데 note(이유) 없음")
    elif st == "ok" and not rec.get("value"):
        left.append(f"? {item}({where}): ok 인데 읽은 값이 비어 있음")


def check_done() -> int:
    if not STATE.exists():
        print("? 진행표가 없습니다. init 부터 실행하세요")
        return 3
    items = {it["id"]: it for it in load(CATALOG)["items"]}
    state = load(STATE)["items"]
    fail, left = [], []
    for name, it in items.items():
        rec = state.get(name)
        if rec is None:
            left.append(f"? {it['item']}({name}): 진행표에 없음 — init 을 다시 실행")
            continue
        brands = rec.get("brands")
        if brands:
            if it["scope"] == "account":
                fail.append(f"{name}: 계정 항목인데 brands 가 있음")
            for b, br in brands.items():
                judge(name, br, f"{name}@{b}", fail, left, it["item"])
        else:
            judge(name, rec, name, fail, left, it["item"])
    for line in fail:
        print("✗", line)
    for line in left:
        print(" ", line)
    print(f"Metricool · 위반 {len(fail)} · 남은 일 {len(left)}")
    if not fail and not left:
        print("완료")
    return 1 if fail else 3 if left else 0


def main() -> int:
    args = sys.argv[1:]
    if args == ["catalog"]:
        return check_catalog()
    if args == ["init"]:
        return init_state()
    if args == ["done"]:
        return check_done()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
