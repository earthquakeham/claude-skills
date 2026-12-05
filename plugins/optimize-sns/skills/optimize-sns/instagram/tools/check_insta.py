#!/usr/bin/env python3
"""optimize-sns 인스타 검사. 종료코드: 0 통과 · 1 위반 · 3 확인 못 한 것 또는 남은 일 있음

  check_insta.py catalog              설정 목록의 형식·확인 날짜·삭제 기록
  check_insta.py bio "소개 글"         소개 글 길이
  check_insta.py logo <그림> <폴더>    로고 규격 검사와 원형 미리보기
  check_insta.py init <계정> [--brand <브랜드>] [--design-from <인스타 계정>]  진행표 만들기(있으면 새 항목만 더함, 설계서는 빈 칸에만 옮김)
  check_insta.py done <계정>          계정 완료 판정
  check_insta.py researched           월간 조사를 끝냄: last_research=오늘, next_research=다음 달 1일
  check_insta.py stamp <계정>         이 계정을 지금 점검표로 다시 점검함(catalog_applied 기록)
월간 갱신(2026-11-12 사용자): 매달 1일이 조사 날이다. 그날 이후 처음 실행할 때 조사부터 하고,
계정마다 catalog_applied 가 점검표 last_research 보다 옛것이면 그 사이 바뀐 항목만 다시 점검한다.
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
CATALOG = SKILL / "catalog.json"
LEDGER = CATALOG.with_name("catalog_ledger.txt")  # 한 번 등록된 항목 id. 삭제도 removed 기록과 대조한다.
STATE = pathlib.Path(os.environ.get("OPTIMIZE_INSTA_STATE") or SKILL / "state")
REQUIRED = ["id", "area", "item", "where", "path", "recommend", "grade", "source", "verified", "why"]
WHY_MIN = 80  # why: 무엇에 영향·켜면/끄면·왜 그 값인가 — 짧으면 설명이 아니다
TYPES = {"app", "store", "creator", "managed"}  # by_type: 계정 유형별 권장 값
GRADES = {"official", "screen", "case", "claim"}
WHERE = {"web", "accounts_center", "app", "user_only"}
STATUS = {"ok", "applied", "decided", "todo", "deferred", "na", "handoff", "unknown"}  # decided: 사용자가 이유를 남기고 지금 값으로 정함 = 완료(2026-11-12)
SCOPES = {"account", "post"}  # post: 게시할 때마다 지키는 것. 진행표에 넣지 않는다.
LENSES = {"growth", "automation", "safety", "hygiene"}  # 관점: 팔로워 증가 · 자동화 · 보안 · 정리. 카드 순서를 정한다.
DESIGN = {"audience": "누가 보는가", "message": "3초 안에 알릴 것", "action": "바라는 행동", "tone": "말투", "evidence": "근거 자리"}
AUTOMATION = {  # metricool/flow.md 7절 자동화 점검표. Metricool 을 쓰는 계정만 본다.
    "professional": "프로페셔널 계정", "connected_app": "연결된 앱에 metricool-IG 활성", "metricool_link": "Metricool 쪽 인스타 연결",
    "account_status": "계정 상태 초록", "native_schedule": "앱 자체 예약 목록 비움", "crosspost_dup": "교차 게시 중복 없음",
    "ai_label": "AI 레이블 처리 방식 정함", "cover_alt": "릴스 커버·대체 텍스트 처리 방식 정함", "two_factor": "2단계 인증",
    "reply_scope": "댓글·메시지 범위가 자동 응답 범위와 같음", "saved_replies": "저장된 답장 등록",
}
AUTOMATION_STATUS = {"pass", "blocked", "unknown", "na"}
BIO_MAX = 150
LOGO_MIN = 320


def check_catalog() -> int:
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    items = data["items"]
    fail, unknown, seen = [], [], set()
    today = dt.date.today()
    due = research_due(data, today)
    if due:
        unknown.append(due)
    for it in items:
        name = it.get("id", "?")
        for key in REQUIRED:
            if not it.get(key):
                fail.append(f"{name}: {key} 비어 있음")
        if name in seen:
            fail.append(f"{name}: id 중복")
        seen.add(name)
        if it.get("grade") not in GRADES:
            fail.append(f"{name}: 등급 잘못됨 {it.get('grade')}")
        if it.get("where") not in WHERE:
            fail.append(f"{name}: where 잘못됨 {it.get('where')}")
        if it.get("scope", "account") not in SCOPES:
            fail.append(f"{name}: scope 잘못됨 {it.get('scope')}")
        lens = it.get("lens")
        if not isinstance(lens, list) or not lens or not set(lens) <= LENSES:
            fail.append(f"{name}: lens 는 growth·automation·safety·hygiene 중 1개 이상의 목록이어야 함")
        try:
            if dt.date.fromisoformat(it.get("verified", "")) > today:
                fail.append(f"{name}: 미래 날짜")
        except ValueError:
            fail.append(f"{name}: 날짜 형식 잘못됨")
        if it.get("status") == "unconfirmed":
            unknown.append(f"{name}: 확인 못 함 — {it.get('unconfirmed', '')}")
        if len(str(it.get("why", ""))) < WHY_MIN:
            fail.append(f"{name}: why 가 {WHY_MIN}자 미만 — 무엇에 영향·켜면/끄면·왜 그 값인지 적는다")
        if it.get("grade") == "official" and not it.get("official"):
            fail.append(f"{name}: 등급이 official 인데 official(공식 URL) 비어 있음")
        if it.get("grade") == "claim" and it.get("status") != "unconfirmed":
            unknown.append(f"{name}: 근거가 claim(검증 안 된 주장) — 공식·화면·사례로 올리거나 이유를 note 에 둔다")
        bt = it.get("by_type")
        if bt is not None and (not isinstance(bt, dict) or set(bt) != TYPES):
            fail.append(f"{name}: by_type 은 app·store·creator·managed 네 칸이어야 함")
    known = LEDGER.read_text(encoding="utf-8").split() if LEDGER.exists() else []
    if not known:
        unknown.append("항목 기록 파일이 없어 기존 항목 유지를 확인하지 못함")
    removed = {r.get("id"): r for r in data.get("removed", [])}
    for name, rec in removed.items():
        for key in ("date", "reason", "evidence"):
            if not rec.get(key):
                fail.append(f"{name}: 삭제 기록의 {key} 비어 있음")
        if name in seen:
            fail.append(f"{name}: 삭제 기록과 항목에 함께 있음")
    for name in known:
        if name not in seen and name not in removed:
            fail.append(f"{name}: 기록 없이 사라짐. 되살리거나 removed 에 이유와 근거를 적는다")
    new = [x for x in seen if x not in known]
    by_id = {it.get("id"): it for it in items}
    for x in new:  # 2026-11-12 사용자: 조사로 찾은 새 항목은 사용자와 이야기해 정한 것만 점검표에 오른다
        if "사용자" not in str(by_id[x].get("added_by", "")):
            fail.append(f"{x}: 새 항목인데 added_by 에 사용자 승인(「사용자 날짜 …」)이 없음 — 제안 카드로 묻고 적는다")
    if known and new and not fail:
        with LEDGER.open("a", encoding="utf-8") as f:
            f.write("".join(f"{x}\n" for x in sorted(new)))
        print("새 항목 등록:", ", ".join(sorted(new)))
    for line in fail:
        print("✗", line)
    for line in unknown:
        print("?", line)
    print(f"항목 {len(items)} · 위반 {len(fail)} · 모름 {len(unknown)}")
    return 1 if fail else 3 if unknown else 0


def next_first(day: dt.date) -> dt.date:
    return dt.date(day.year + day.month // 12, day.month % 12 + 1, 1)


def research_due(data: dict, today: dt.date) -> str:
    """월간 조사가 밀렸으면 그 이유 한 줄, 아니면 빈 문자열."""
    try:
        nxt = dt.date.fromisoformat(data.get("next_research", ""))
    except ValueError:
        return "next_research(다음 조사 날) 기록 없음 — 조사 뒤 researched 를 실행한다"
    if today >= nxt:
        return f"월간 조사 날짜 지남(다음 조사 날 {nxt}, 마지막 조사 {data.get('last_research', '기록 없음')}) — 조사부터 하고 researched 를 실행한다"
    return ""


def mark_researched() -> int:
    if check_catalog() == 1:
        print("✗ 점검표에 위반이 있어 조사 날짜를 기록하지 않음")
        return 1
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    today = dt.date.today()
    data["last_research"], data["next_research"] = today.isoformat(), next_first(today).isoformat()
    CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"조사 기록: last_research {data['last_research']} · next_research {data['next_research']}")
    return 0


FP_KEYS = ("item", "where", "path", "path_web", "path_app", "recommend", "by_type", "scope", "app_confirm")


def item_fp(it: dict) -> str:
    """점검표 항목의 «기준 내용» 지문 — 읽은 날짜(verified)는 빼서, 다시 읽기만 한 갱신은 바뀐 것으로 치지 않는다."""
    import hashlib
    return hashlib.sha1(json.dumps({k: it.get(k) for k in FP_KEYS}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]


def stale_items(items: list, st: dict) -> list:
    """맞춰 둔 항목 중 기준 내용이 그 뒤 바뀐 것만(2026-12-01 사용자: 웹에서 이미 설정된 내용을 기억하고 다시 하지 않는다).
    지문(fp)이 없는 옛 기록은 «기억함»으로 본다 — 다시 하라고 하지 않는다."""
    recs = st.get("items", {})
    return [it for it in items if it.get("scope") != "post" and (it.get("where") != "app" or it.get("app_confirm"))
            and recs.get(it["id"], {}).get("status", "unknown") != "unknown" and recs[it["id"]].get("fp") and recs[it["id"]]["fp"] != item_fp(it)]


def changed_since(items: list, since: str) -> list:
    """since 뒤에 verified 가 바뀐 계정 항목(점검표 갱신으로 다시 볼 것)."""
    return [it for it in items if it.get("scope") != "post" and (it.get("where") != "app" or it.get("app_confirm")) and str(it.get("verified", "")) > since]


def check_bio(text: str) -> int:
    # 인스타 편집 화면의 글자 수와 맞추려고 줄바꿈도 한 글자로 센다.
    size = len(text)
    print(f"{size} / {BIO_MAX}")
    if size > BIO_MAX:
        print("✗ 소개 글이 너무 깁니다")
        return 1
    if not text.strip():
        print("✗ 소개 글이 비어 있습니다")
        return 1
    return 0


def check_logo(src: str, out_dir: str) -> int:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("? Pillow 가 없어 로고를 검사하지 못함")
        return 3
    if not pathlib.Path(src).is_file():
        print(f"✗ 그림 파일이 없음: {src}")
        return 1
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    print(f"크기 {w}x{h}")
    fail = []
    if w != h:
        fail.append(f"정사각형이 아님: {w}x{h}")
    if min(w, h) < LOGO_MIN:
        fail.append(f"너무 작음: 짧은 변 {min(w, h)}px, 최소 {LOGO_MIN}px")
    if fail:
        for line in fail:
            print("✗", line)
        return 1

    def circle(size: int, bg: tuple):
        big = size * 4  # 가장자리를 부드럽게 하려고 크게 그린 뒤 줄인다.
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
        flat = Image.new("RGBA", im.size, bg + (255,))
        flat.alpha_composite(im)
        tile = Image.new("RGBA", (size, size), bg + (255,))
        tile.paste(flat.resize((size, size), Image.LANCZOS), (0, 0), mask.resize((size, size), Image.LANCZOS))
        return tile

    pad, sizes = 24, (150, 40)  # 프로필 화면의 큰 원과 댓글·피드의 작은 원
    half = pad * 3 + sum(sizes)
    sheet = Image.new("RGBA", (half * 2, sizes[0] + pad * 2))
    for n, bg in enumerate(((12, 16, 20), (255, 255, 255))):
        sheet.paste(Image.new("RGBA", (half, sheet.height), bg + (255,)), (half * n, 0))
        x = half * n + pad
        for size in sizes:
            sheet.paste(circle(size, bg), (x, (sheet.height - size) // 2))
            x += size + pad
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    dst = out / f"{pathlib.Path(src).stem}-원형미리보기.png"
    sheet.convert("RGB").save(dst)
    print(f"미리보기: {dst}")
    print("규격 통과. 작은 원에서 알아볼 수 있는지는 미리보기를 보고 판정한다")
    return 0


ACCOUNT_RE = r"[A-Za-z0-9._]{1,30}"  # 유튜브 핸들은 「-」도 쓴다 — check_sns.py 가 바꾼다


def state_file(account: str) -> pathlib.Path:
    name = account.lstrip("@")
    if not re.fullmatch(ACCOUNT_RE, name):
        print(f"✗ 계정 이름 형식이 아님: {account}")
        sys.exit(1)
    return STATE / f"{name}.json"


def init_state(account: str, brand: str = "", design_from: str = "") -> int:
    path = state_file(account)
    STATE.mkdir(parents=True, exist_ok=True)
    if path.exists():
        st = json.loads(path.read_text(encoding="utf-8"))
    else:
        st = {"account": path.stem, "design": {k: "" for k in DESIGN}, "metricool": {"status": "unknown", "note": ""}, "items": {}, "automation": {}}
    if brand:  # 현황표가 계정을 브랜드 줄에 놓는 근거(sns_report.py 가 진행표 brand 를 먼저 본다)
        st["brand"] = brand
    if design_from:  # 같은 브랜드의 인스타 설계서를 빈 칸에만 옮긴다(2026-11-12 사용자: 틱톡은 「인스타와 같게」가 기본)
        src = json.loads(design_from_file(design_from).read_text(encoding="utf-8")).get("design", {})
        for k, v in src.items():
            if not str(st["design"].get(k, "")).strip():
                st["design"][k] = v
    added = 0
    for it in json.loads(CATALOG.read_text(encoding="utf-8"))["items"]:
        if it.get("scope") == "post":
            continue
        if it["id"] not in st["items"]:
            st["items"][it["id"]] = {"status": "unknown", "value": "", "note": ""}
            added += 1
    path.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"진행표: {path} · 새 항목 {added}")
    return 0


def design_from_file(account: str) -> pathlib.Path:
    path = pathlib.Path(__file__).resolve().parent.parent / "state" / f"{account.lstrip('@')}.json"
    if not path.exists():
        print(f"✗ 인스타 진행표 없음: {path}")
        sys.exit(1)
    return path


APP_AUTOMATION = set()  # 앱에서만 보이는 자동화 점검 줄 — check_sns.py 가 SNS 마다 채운다
BRAND_REQUIRED = True  # 현황표가 계정을 놓을 브랜드 줄(2026-11-13 모든 SNS 공통)


def check_done(account: str) -> int:
    path = state_file(account)
    if not path.exists():
        print("? 진행표가 없음. init 을 먼저 실행한다")
        return 3
    st = json.loads(path.read_text(encoding="utf-8"))
    fail, mine, user, handed, habits, app_left = [], [], [], [], [], []   # app_left: 앱에서 확인할 것 — 통과를 막지 않는다(2026-11-18 사용자: 웹은 모두 끝나야 다음 단계, 앱은 아니다)
    app_only = 0
    buckets = {"me": mine, "user": user}
    if BRAND_REQUIRED and not str(st.get("brand", "")).strip():
        mine.append("브랜드 칸 비어 있음 — init <계정> --brand <Metricool 브랜드 이름>")
    for key, label in DESIGN.items():
        if not str(st.get("design", {}).get(key, "")).strip():
            mine.append(f"설계서: {label} 비어 있음")
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    due = research_due(cat, dt.date.today())
    if due:
        mine.append(due)
    redo = stale_items(cat["items"], st)   # 점검표 갱신 날짜가 아니라 항목마다 기준 내용이 바뀌었는지로 본다(2026-12-01 사용자)
    if redo:
        mine.append(f"맞춘 뒤 점검표 기준이 바뀐 항목 — 다시 볼 것: {', '.join(it['id'] for it in redo)} · 끝나면 stamp")
    for it in cat["items"]:
        if it.get("scope") == "post":
            habits.append(it["item"])
            continue
        if it.get("where") == "app" and not it.get("app_confirm"):  # app_confirm(2026-11-17 사용자): Rule 세팅 제안의 앱 항목은 「앱에서 확인함」 한 번으로 판정에 넣는다. 그 밖은 2026-11-12 사용자: 앱 최적화는 자동화되지 않아 판정·결과에서 뺀다(참고 한 줄만)
            app_only += 1
            continue
        rec = st.get("items", {}).get(it["id"], {"status": "unknown"})
        status, note = rec.get("status"), str(rec.get("note", "")).strip()
        label = f"{it['item']}({it['id']})"
        tail = f": {note}" if note else ""
        if status not in STATUS:
            fail.append(f"{label}: status 잘못됨 {status}")
        elif status == "unknown" and (it.get("app_confirm") or it.get("where") == "user_only"):   # 본인만 할 수 있는 항목도 앱처럼 제안으로 — 통과를 막지 않는다(2026-12-01 사용자: 웹은 필수, 앱·본인은 제안 · 운영판 웹 표와 판정이 어긋났다)
            app_left.append(f"{label}: 앱에서 확인 필요 — 운영판 브랜드 세팅 「앱에서 확인함」")
        elif status == "unknown":
            mine.append(f"{label}: 현재 값을 읽지 않음")
        elif status == "ok" and not str(rec.get("value", "")).strip():
            mine.append(f"{label}: ok 인데 읽은 값을 적지 않음")
        elif status == "applied" and rec.get("verified") is not True:
            mine.append(f"{label}: 바꾼 뒤 다시 읽지 않음")
        elif status == "decided" and "사용자" not in note:
            fail.append(f"{label}: decided 는 note 에 사용자의 결정(「사용자 …」)이 있어야 한다")
        elif status in ("deferred", "na", "handoff") and not note:
            fail.append(f"{label}: {status} 의 이유가 note 에 없음")
        elif status == "handoff":
            handed.append(f"{label}{tail}")
        elif status == "todo":
            if rec.get("who") not in buckets:
                fail.append(f"{label}: todo 의 who 가 me·user 가 아님. 콘텐츠가 필요한 자리는 handoff 로 적는다")
            else:
                buckets[rec["who"]].append(f"{label}{tail}")
    m = st.get("metricool", {})
    m_note = str(m.get("note", "")).strip()
    if m.get("status") == "todo" and m.get("who") in buckets:
        buckets[m["who"]].append(f"Metricool: {m_note}")
    elif m.get("status") == "skipped" and not m_note:
        fail.append("Metricool: 건너뛴 이유가 note 에 없음")
    elif m.get("status") not in ("ok", "skipped"):
        mine.append("Metricool: 확인하지 않음")
    blocked = []
    if m.get("status") == "ok":  # 자동화 점검표(metricool.md 7절): Metricool 을 쓰는 계정은 줄마다 pass·blocked·unknown·na 를 적는다
        auto = st.get("automation") or {}
        for key, label in AUTOMATION.items():
            rec = auto.get(key) or {}
            a_status, a_note = rec.get("status", "unknown"), str(rec.get("note", "")).strip()
            if a_status not in AUTOMATION_STATUS:
                fail.append(f"자동화 점검 {label}({key}): status 잘못됨 {a_status}")
            elif a_status == "unknown" and key in APP_AUTOMATION:
                app_left.append(f"자동화 점검 {label}({key}): 읽지 않음 — 앱에서만 보임")
            elif a_status == "unknown":
                mine.append(f"자동화 점검 {label}({key}): 읽지 않음")
            elif a_status in ("blocked", "na") and not a_note:
                fail.append(f"자동화 점검 {label}({key}): {a_status} 의 이유가 note 에 없음")
            elif a_status == "blocked":
                blocked.append(f"{label}({key}): {a_note}")
    for line in fail:
        print("✗", line)
    for title, rows in (("내가 할 것", mine), ("사용자가 할 것", user)):
        if rows:
            print(f"[{title}]")
            for line in rows:
                print("  ?", line)
    if blocked:  # 완료를 막지 않지만 최종 보고 첫 줄에 올린다(SKILL.md 「두 관점」).
        print("[자동화 막힘: 예약 전에 풀 것]")
        for line in blocked:
            print("  !", line)
    if handed:  # 완료를 막지 않는다. 제작·게시는 이 스킬의 범위 밖이다.
        print("[넘긴 것: 콘텐츠 제작·게시]")
        for line in handed:
            print("  -", line)
    if habits:
        print("[게시할 때 지킬 것]", " · ".join(habits))
    if app_only:
        print(f"[참고] 앱 최적화는 자동화되지 않는다 — 앱에서만 하는 항목 {app_only}개는 판정에서 뺐다")
    if app_left:
        print("[앱에서 확인할 것 — 통과를 막지 않음]")
        for line in app_left:
            print("  ?", line)
    left = len(mine) + len(user)
    print(f"{path.stem} · 위반 {len(fail)} · 남은 일 {left} · 앱 확인 {len(app_left)} · 넘긴 것 {len(handed)} · 자동화 막힘 {len(blocked)}")
    if not fail and not left:
        print("완료")
    return 1 if fail else 3 if left else 0


def stamp(account: str) -> int:
    path = state_file(account)
    if not path.exists():
        print("? 진행표가 없음. init 을 먼저 실행한다")
        return 3
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    due = research_due(cat, dt.date.today())
    if due:  # 조사가 밀린 채 적용 날짜만 올리면 낡은 기준을 최신으로 속인다
        print("✗", due)
        return 1
    st = json.loads(path.read_text(encoding="utf-8"))
    st["catalog_applied"] = cat["last_research"]
    fp = {it["id"]: item_fp(it) for it in cat["items"]}
    for k, rec in st.get("items", {}).items():   # 지금 기준으로 맞춘 것을 기억한다 — 다음 갱신에서 기준이 바뀐 항목만 다시 보게
        if k in fp and rec.get("status", "unknown") != "unknown":
            rec["fp"] = fp[k]
    path.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{path.stem}: catalog_applied {cat['last_research']}")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if args == ["catalog"]:
        return check_catalog()
    if len(args) == 2 and args[0] == "bio":
        return check_bio(args[1])
    if len(args) == 3 and args[0] == "logo":
        return check_logo(args[1], args[2])
    if len(args) >= 2 and args[0] == "init":
        opt = dict(zip(args[2::2], args[3::2]))
        if set(opt) - {"--brand", "--design-from"} or len(args) % 2:
            print(__doc__)
            return 1
        return init_state(args[1], opt.get("--brand", ""), opt.get("--design-from", ""))
    if len(args) == 2 and args[0] == "done":
        return check_done(args[1])
    if args == ["researched"]:
        return mark_researched()
    if args == ["--selftest-fp"]:
        it = {"id": "x", "item": "a", "where": "web", "recommend": "켬", "verified": "2026-11-01"}
        st = {"items": {"x": {"status": "applied", "fp": item_fp(it)}}}
        assert stale_items([dict(it, verified="2026-12-01")], st) == [], "읽은 날짜만 바뀐 갱신은 다시 하지 않는다"
        assert stale_items([dict(it, recommend="끔")], st), "기준 내용이 바뀌면 다시 본다"
        assert stale_items([it], {"items": {"x": {"status": "ok"}}}) == [], "지문 없는 옛 기록은 기억함"
        assert stale_items([it], {"items": {}}) == [], "기록 없는 항목은 «현재 값을 읽지 않음»이 따로 센다"
        print("selftest-fp 4건 통과")
        return 0
    if len(args) == 2 and args[0] == "stamp":
        return stamp(args[1])
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
