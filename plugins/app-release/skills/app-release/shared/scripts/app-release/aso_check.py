#!/usr/bin/env python3
"""스토어 등록정보(ASO) 검사 — 기준의 뜻과 근거는 app-release 스킬의 aso.md.

  aso_check.py <aso.json>                 검사. 0 통과 · 1 위반 · 3 모름(검사 못 함 = 통과 아님)
  aso_check.py <aso.json> --looked "본 것"  첫 화면(이름·첫 문장·첫 사진 3장)을 사람이 본 뒤 도장
  aso_check.py <aso.json> --rank          앱스토어 검색 순위를 재서 aso.json 에 쌓는다
  aso_check.py <aso.json> --live          App Store Connect 의 편집 중 판이 원고와 같은가(0 같음 · 1 다름 · 3 못 봄)
  aso_check.py --selftest

aso.json 형식은 aso.md '앱 프로필'. 경로는 aso.json 이 있는 폴더 기준이다.
"""
import argparse, datetime, hashlib, json, re, sys, tempfile, time, urllib.parse, urllib.request
from pathlib import Path

TYPES = {"결과형", "업무용", "도구형", "안전형", "콘텐츠형"}
LABELS = {
    "name": r"앱 이름|이름|名前|アプリ名|App name",
    "subtitle": r"부제|サブタイトル|Subtitle",
    "short": r"간단한 설명|簡単な説明|Short description",
    "promo": r"프로모션 텍스트|プロモーションテキスト|Promotional text",
    "desc": r"자세한 설명|설명|説明|Full description|Description",
    "keywords": r"키워드|キーワード|Keywords",
}
LIMIT = {"apple": {"name": 30, "subtitle": 30, "keywords": 100, "promo": 170, "desc": 4000},
         "google": {"name": 30, "short": 80, "desc": 4000}}
NEED = {"apple": ("name", "subtitle", "keywords", "desc"), "google": ("name", "short", "desc")}
PROMO = r"무료|할인|특가|최고|1위|인기|베스트|無料|割引|\bfree\b|\bsale\b|\bbest\b|\bno ads\b|#1"
PRICE = r"\d[\d,]*\s?원(?![가-힣])|[₩$€¥]\s?\d"
EMOJI = r"[\U0001F000-\U0001FAFF☀-➿⭐]"
OTHER = r"안드로이드|구글 플레이|플레이 스토어|갤럭시|android|google play"
APPLE_TM = r"아이폰|아이패드|애플|iphone|ipad|apple"
OVER = r"완벽|100\s?%|무조건|절대 안전|보장합|guarantee"
IPHONE = {(1260, 2736), (1290, 2796), (1320, 2868), (1242, 2688), (1284, 2778)}
IPAD = {(2064, 2752), (2048, 2732)}
RANK_DAYS = 60


def field(text, key, section=None):
    """등록정보 글에서 한 칸을 뽑는다 — 제목형(## 이름), 볼드형(**이름**), 표(| 이름 | 값 |)."""
    if section:
        m = re.search(rf"^(#+)[^\n]*{re.escape(section)}[^\n]*\n", text, re.M)
        if not m:
            return None
        end = re.search(rf"^#{{1,{len(m[1])}}} ", text[m.end():], re.M)
        text = text[m.end():m.end() + end.start()] if end else text[m.end():]
    m = re.search(rf"^(?:#+ *|\*\*)(?:{LABELS[key]})(?=[\s(*]|$)[^\n]*\n+", text, re.M | re.I)
    if m:
        rest = text[m.end():]
        fence = re.match(r"```[^\n]*\n(.*?)\n```", rest, re.S)
        return (fence[1] if fence else re.split(r"^(?:#|---|\*\*)", rest, maxsplit=1, flags=re.M)[0]).strip() or None
    m = re.search(rf"^\|\s*(?:{LABELS[key]})\s*\|\s*`?([^|`]+)`?\s*\|", text, re.M | re.I)
    return m[1].strip() if m else None


def app_version(cfg):
    """지금 낼 판의 이름 — version: {"file": 버전 파일, "pattern": 괄호 하나짜리 정규식}."""
    v = cfg.get("version") or {}
    try:
        return re.search(v["pattern"], (cfg["_root"] / v["file"]).read_text("utf-8"), re.M)[1]
    except (KeyError, OSError, TypeError, re.error):
        return None


def words(s):
    return [w for w in re.split(r"[\s,·・、|/\-–—:()&.]+", s.casefold()) if w]


def load(cfg_path):
    cfg = json.loads(Path(cfg_path).read_text("utf-8"))
    if cfg.get("internal"):
        return cfg
    root = cfg["_root"] = Path(cfg_path).resolve().parent
    for item in cfg["listings"]:
        item["_f"] = {}
        for key in LIMIT[item["store"]]:
            path = root / item.get("fields", {}).get(key, item["file"])
            item["_f"][key] = field(path.read_text("utf-8"), key, item.get("section")) if path.exists() else None
        item["_shots"] = {k: [root / p for p in v] for k, v in item.get("shots", {}).items()}
    return cfg


def first_look(item):
    """사람이 본 첫 화면의 지문 — 글이나 사진이 바뀌면 달라진다."""
    f, h = item["_f"], hashlib.sha256()
    head = "\n".join((f.get("desc") or "").splitlines()[:3])
    h.update("|".join([f.get("name") or "", f.get("subtitle") or "", f.get("short") or "", head]).encode())
    for paths in item["_shots"].values():
        for p in paths[:3]:
            h.update(p.read_bytes() if p.exists() else b"-")
    return h.hexdigest()[:16]


def check_shots(item, bad, unk, tip):
    shots = item["_shots"]
    if not shots:
        return unk("사진목록", "shots 가 비어 사진을 검사하지 못했다")
    try:
        from PIL import Image
    except ImportError:
        return unk("사진크기", "Pillow 가 없어 사진 크기를 못 쟀다")
    for kind, paths in shots.items():
        gone = [p.name for p in paths if not p.exists()]
        if gone:
            bad("사진없음", f"{kind}: {', '.join(gone)}")
        size = {p.name: Image.open(p).size for p in paths if p.exists()}
        if kind in ("iphone", "ipad"):
            ok = IPHONE if kind == "iphone" else IPAD
            off = [f"{n} {s}" for n, s in size.items() if tuple(sorted(s)) not in ok]
            if off:
                bad("사진크기", f"{kind}: {', '.join(off)}")
            if not 3 <= len(paths) <= 10:
                bad("사진장수", f"{kind} {len(paths)}장 — 검색 결과에 셋이 보인다(3~10장)")
        elif kind == "phone":
            off = [f"{n} {s}" for n, s in size.items()
                   if min(s) < 1080 or abs(max(s) / min(s) - 16 / 9) > 0.01]
            if off:
                tip("추천자리", f"9:16·짧은 변 1080px 이상이 아니면 플레이 추천 자리에 못 오른다: {', '.join(off)}")
            if not 4 <= len(paths) <= 8:
                bad("사진장수", f"phone {len(paths)}장 — 추천 자리는 4장부터, 최대 8장")
        elif kind == "feature":
            off = [f"{n} {s}" for n, s in size.items() if s != (1024, 500)]
            if off:
                bad("대표그림", f"1024×500 이 아니다: {', '.join(off)}")
        else:
            unk("사진종류", f"모르는 종류 {kind} (iphone·ipad·phone·feature)")
    need = ("iphone",) if item["store"] == "apple" else ("phone", "feature")
    for k in need:
        if k not in shots:
            unk("사진목록", f"{k} 사진이 aso.json 에 없다")


def check(cfg, today=None):
    today = today or datetime.date.today()
    out = []  # (등급, 자리, 규칙, 말)
    allow = cfg.get("allow", {})
    types = set(cfg.get("type", []))

    def sink(level, where):
        def add(rule, msg):
            why = allow.get(f"{where}:{rule}") or allow.get(rule)
            out.append(("예외" if why else level, where, rule, f"{msg} ← {why}" if why else msg))
        return add

    unk = sink("모름", "프로필")
    if not types or types - TYPES:
        unk("유형", f"type 은 {'·'.join(sorted(TYPES))} 중에서 하나 이상")
    if not cfg.get("value"):
        unk("가치", "value(누가 무엇을 얻나, 한 문장)가 비었다")
    if "competitors" not in cfg:
        unk("경쟁앱", "competitors 가 없다 — 검색어로 실제 검색해 위에 뜨는 앱을 적는다")
    if types & {"업무용", "콘텐츠형"} and not cfg.get("audience"):
        unk("대상", "업무용·콘텐츠형은 audience(쓰는 사람을 부르는 말)가 있어야 한다")
    if types & {"결과형", "안전형"} and not cfg.get("limits"):
        unk("한계", "결과형·안전형은 limits(과장을 막는 문장)가 있어야 한다")

    if not cfg.get("listings"):
        unk("등록정보", "listings 가 비었다 — 검사한 글이 하나도 없다")
    now = app_version(cfg)
    if not now:
        unk("판", "version(file·pattern)으로 지금 낼 버전을 읽지 못했다 — 사진이 이 판의 화면인지 알 수 없다")

    for it in cfg["listings"]:
        store, loc, f = it["store"], it["locale"], it["_f"]
        where = f"{store}/{loc}"
        bad, unk, tip = sink("위반", where), sink("모름", where), sink("권고", where)
        lang = loc.split("-")[0]
        for k in NEED[store]:
            if not f.get(k):
                unk("빈칸", f"{k} 칸을 글에서 못 찾았다")
        for k, n in LIMIT[store].items():
            if f.get(k) and len(f[k]) > n:
                bad("길이", f"{k} {len(f[k])}자 > {n}자")
        name, desc = f.get("name") or "", f.get("desc") or ""
        second = f.get("subtitle" if store == "apple" else "short") or ""
        kws = [k for k in (f.get("keywords") or "").split(",") if k]
        shown = " ".join([name, second])

        hit = re.findall(PROMO, " ".join([shown, " ".join(kws)]), re.I)
        if hit:
            bad("홍보말", f"이름·부제·간단한 설명·검색어에 {', '.join(sorted(set(hit)))}")
        if re.search(PRICE, f"{shown} {desc}"):
            bad("가격", f"값이 적혀 있다: {re.search(PRICE, f'{shown} {desc}')[0]}")
        if re.search(EMOJI, shown):
            bad("이모지", "이름·부제·간단한 설명에 그림 글자")
        caps = [w for w in re.findall(r"\b[A-Z]{4,}\b", name) if w not in cfg.get("caps_ok", [])]
        if caps:
            bad("대문자", f"이름에 {', '.join(caps)} (상표면 caps_ok 에)")
        if store == "apple" and re.search(OTHER, " ".join([shown, desc, f.get("promo") or "", " ".join(kws)]), re.I):
            bad("다른플랫폼", "애플 글에 안드로이드·구글 플레이를 적었다(심사 지침 2.3.10)")
        if store == "apple" and re.search(APPLE_TM, shown, re.I):
            bad("애플상표", "이름·부제에 아이폰·애플 같은 상표를 적었다(심사 지침 5.2.5 · 실제 반려 사례)")
        rivals = [c for c in cfg.get("competitors", []) if c.casefold() in f"{shown} {desc} {' '.join(kws)}".casefold()]
        if rivals:
            bad("경쟁앱이름", f"{', '.join(rivals)}")
        if types & {"결과형", "안전형"} and re.search(OVER, f"{shown} {desc}", re.I):
            bad("과장", f"'{re.search(OVER, f'{shown} {desc}', re.I)[0]}' — 결과·안전을 다루는 앱은 쓰지 않는다")
        for line in desc.splitlines():
            parts = [p.strip() for p in re.split(r"[,、]", line)]
            if len(parts) >= 8 and sum(map(len, parts)) / len(parts) < 8:
                bad("낱말나열", f"설명에 낱말만 늘어놓은 줄: {line[:40]}…")

        if store == "apple" and kws:
            raw = f["keywords"]
            if re.search(r",\s|\s,|[、，]", raw):
                bad("쉼표", "검색어는 반각 쉼표로만 나누고 쉼표 옆을 띄우지 않는다")
            low = [k.strip().casefold() for k in kws]
            twice = sorted({k for k in low if low.count(k) > 1})
            used = set(words(f"{shown} {cfg.get('apple_category', '')}"))
            again = [k for k in low if k in used]
            if twice or again:
                bad("검색어중복", "이름·부제·카테고리에 이미 있거나 두 번 쓴 말: " + ", ".join(dict.fromkeys(twice + again)))
            glued = [k for k in low if k not in used and " " not in k and k in re.sub(r"\s", "", shown.casefold())]
            if glued:
                tip("붙은말", f"이름·부제를 붙여 읽으면 나오는 말: {', '.join(glued)} — 다른 말로 바꿀지 본다")
            if len(raw) < 85:
                tip("빈자리", f"검색어 칸 {100 - len(raw)}자가 남았다(앱과 상관있는 말만 채운다)")
        if store == "google" and second and second.rstrip(".") in desc:
            bad("같은말", "간단한 설명을 자세한 설명에 그대로 되풀이했다")

        terms = cfg.get("terms", {}).get(lang)
        if not terms:
            unk("검색어표", f"terms.{lang} 이 비었다 — 사람이 실제로 칠 말을 중요한 순서로 적는다")
        else:
            # shortcut: 부분 글자 비교라 «반영구화장»이 «반영구»를 덮는다고 본다. 스토어가 쪼개 읽는지는 --rank 로 확인한다
            pool = f"{shown} {' '.join(kws)} {desc if store == 'google' else ''}".casefold()
            if not all(w in name.casefold() for w in words(terms[0])):
                bad("핵심말", f"이름에 첫째 검색어 '{terms[0]}' 가 없다")
            miss = [t for t in terms if not all(w in pool for w in words(t))]
            if miss:
                bad("빠진말", f"검색에 쓰이는 칸 어디에도 없는 말: {', '.join(miss)}")
        if "업무용" in types and cfg.get("audience") and lang in cfg["audience"]:
            if not any(a.casefold() in shown.casefold() for a in cfg["audience"][lang]):
                bad("대상", f"이름·{'부제' if store == 'apple' else '간단한 설명'}에 쓰는 사람({'/'.join(cfg['audience'][lang])})이 안 보인다")
        if types & {"결과형", "안전형"} and cfg.get("limits"):
            lim = cfg["limits"].get(lang)
            if not lim:
                unk("한계", f"limits.{lang} 이 없다")
            elif lim not in desc:
                bad("한계", f"설명에 '{lim}' 가 없다")
        check_shots(it, bad, unk, tip)
        if cfg.get("looked", {}).get(where, {}).get("stamp") != first_look(it):
            unk("눈으로", "첫 화면을 사람이 본 도장이 없거나, 그 뒤에 글·사진이 바뀌었다(--looked)")
        elif now and cfg["looked"][where].get("version") != now:
            unk("눈으로", f"사진을 본 판은 {cfg['looked'][where].get('version')}, 지금 낼 판은 {now} — 지금 화면과 같은지 다시 본다(--looked)")

    if cfg.get("apple_id"):
        last = max((r["date"] for r in cfg.get("ranks", [])), default=None)
        if not last or (today - datetime.date.fromisoformat(last)).days > RANK_DAYS:
            sink("모름", "순위")("기준값", f"최근 {RANK_DAYS}일 안에 잰 순위가 없다(--rank) — 없으면 고친 효과를 못 본다")
    return out


def search_rank(term, country, lang, apple_id):
    q = urllib.parse.urlencode(dict(term=term, country=country, entity="software", limit=200, lang=lang))
    with urllib.request.urlopen(f"https://itunes.apple.com/search?{q}", timeout=20) as r:
        hits = json.load(r)["results"]
    ids = [h["trackId"] for h in hits]
    return {"rank": ids.index(apple_id) + 1 if apple_id in ids else None, "of": len(ids),
            "top": [h["trackName"] for h in hits[:3]]}


def live(cfg):
    """App Store Connect 의 편집 중 판 ↔ 원고. asc: {"env": 발급자 ID 가 든 파일, "key_id": 열쇠 이름}"""
    import jwt
    a = cfg["asc"]
    env = Path(a["env"]).expanduser().read_text("utf-8")
    iss = re.search(r"ASC_ISSUER_ID=[\"']?([^\"'\s]+)", env)[1]
    key = Path(f"~/.appstoreconnect/private_keys/AuthKey_{a['key_id']}.p8").expanduser().read_text()
    n = int(time.time())
    tok = jwt.encode({"iss": iss, "iat": n, "exp": n + 600, "aud": "appstoreconnect-v1"}, key,
                     algorithm="ES256", headers={"kid": a["key_id"]})

    def get(path):
        q = urllib.request.Request("https://api.appstoreconnect.apple.com/v1/" + path, headers={"Authorization": "Bearer " + tok})
        with urllib.request.urlopen(q, timeout=30) as r:
            return json.load(r)["data"]

    app = f"apps/{cfg['apple_id']}"
    ver = next((v for v in get(f"{app}/appStoreVersions?limit=5")
                if v["attributes"]["appStoreState"] in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED")), None)
    if not ver:
        print("모름 — 편집 중인 판이 없다")
        return 3
    info = next(i for i in get(f"{app}/appInfos") if i["attributes"]["appStoreState"] != "READY_FOR_SALE")
    vl = {x["attributes"]["locale"]: x["attributes"] for x in get(f"appStoreVersions/{ver['id']}/appStoreVersionLocalizations")}
    il = {x["attributes"]["locale"]: x["attributes"] for x in get(f"appInfos/{info['id']}/appInfoLocalizations")}
    off, now = [], app_version(cfg)
    if ver["attributes"]["versionString"] != now:
        off.append(f"버전 — 스토어 {ver['attributes']['versionString']} ≠ 앱 {now}")
    for it in (i for i in cfg["listings"] if i["store"] == "apple"):
        loc = it["locale"]
        got = {**{k: (il.get(loc) or {}).get(k) for k in ("name", "subtitle")},
               "keywords": (vl.get(loc) or {}).get("keywords"), "promo": (vl.get(loc) or {}).get("promotionalText"),
               "desc": (vl.get(loc) or {}).get("description")}
        off += [f"[{loc}] {k} — 스토어 «{(got[k] or '빈칸')[:30]}» ≠ 원고 «{(it['_f'].get(k) or '빈칸')[:30]}»"
                for k in got if (got[k] or "").strip() != (it["_f"].get(k) or "").strip()]
    print("\n".join("다름 " + o for o in off) or f"스토어와 원고가 같다 — {now}")
    return 1 if off else 0


def save(path, cfg):
    cfg.pop("_root", None)
    for it in cfg["listings"]:
        it.pop("_f", None), it.pop("_shots", None)
    Path(path).write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", "utf-8")


def selftest():
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        Image.new("RGB", (1290, 2796)).save(d / "a.png")
        good = ("## 이름 (30자)\n\n본보기 - 눈썹 시뮬레이션\n\n## 부제 (30자)\n\n반영구 샵 고객 차트\n\n"
                "## 설명 (4000자)\n\n시술 전에 보여 주세요.\n실제와 다를 수 있습니다\n\n## 키워드 (100자)\n\n예약,네일,아이브로우\n")
        (d / "v.txt").write_text("version 1.2.0\n", "utf-8")
        cfg = {"version": {"file": "v.txt", "pattern": r"^version (\S+)"}, "type": ["결과형", "업무용"], "value": "v", "competitors": ["남의앱"], "audience": {"ko": ["샵"]},
               "limits": {"ko": "실제와 다를 수 있습니다"}, "terms": {"ko": ["눈썹 시뮬레이션", "네일"]},
               "listings": [{"store": "apple", "locale": "ko", "file": "l.md", "shots": {"iphone": ["a.png"] * 3}}]}

        def run(text=good, stamp=True, seen="1.2.0", **over):
            (d / "l.md").write_text(text, "utf-8")
            (d / "c.json").write_text(json.dumps({**cfg, **over}), "utf-8")
            c = load(d / "c.json")
            if stamp:
                c["looked"] = {"apple/ko": {"stamp": first_look(c["listings"][0]), "version": seen}}
            return {(lv, rule) for lv, _, rule, _ in check(c) if lv != "권고"}

        assert run() == set(), run()
        assert run(stamp=False) == {("모름", "눈으로")}
        assert run(seen="1.1.0") == {("모름", "눈으로")}, "옛 판에서 본 도장이 통과한다"
        (d / "c.json").write_text(json.dumps({**cfg, "listings": []}), "utf-8")
        assert ("모름", "등록정보") in {(lv, r) for lv, _, r, _ in check(load(d / "c.json"))}, "빈 등록정보가 통과한다"
        assert run(version=None) == {("모름", "판")}
        for text, rule in [
            (good.replace("예약,", "반영구,"), "검색어중복"), (good.replace("예약,", "예약,예약,"), "검색어중복"),
            (good.replace("예약,", "예약, "), "쉼표"), (good.replace("예약", "남의앱"), "경쟁앱이름"),
            (good.replace("예약", "무료"), "홍보말"), (good.replace("본보기 - 눈썹 시뮬레이션", "본보기"), "핵심말"),
            (good.replace("네일,", ""), "빠진말"), (good.replace("샵 ", ""), "대상"),
            (good.replace("실제와 다를 수 있습니다", "완벽합니다"), "한계"), (good.replace("실제와", "완벽! 실제와"), "과장"),
            (good.replace("본보기 -", "본보기" * 10), "길이"), (good.replace("시술 전에", "안드로이드에서"), "다른플랫폼"),
            (good.replace("반영구 샵", "아이폰 샵"), "애플상표"),
            (good.replace("시술 전에", "월 9,900원,"), "가격"), (good.replace("시술 전에", "가,나,다,라,마,바,사,아"), "낱말나열"),
        ]:
            assert ("위반", rule) in run(text), rule
        assert ("모름", "빈칸") in run(good.replace("## 키워드", "## 검색말"))
        assert ("예외", "핵심말") in run(good.replace("본보기 - 눈썹 시뮬레이션", "본보기"), allow={"핵심말": "상표만 쓴다"})
        assert ("모름", "기준값") in run(apple_id=1)
        assert field("## 한국어 (ko)\n**부제** (30자)\n```\n값\n```\n## English (en)\n**부제**\n```\nv\n```", "subtitle", "(en)") == "v"
        assert field("| 부제 | `물 위` | 30자 |", "subtitle") == "물 위"
    print("자체 시험 통과")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?")
    ap.add_argument("--looked")
    ap.add_argument("--rank", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.config or not Path(a.config).exists():
        print("모름 — aso.json 이 없다. aso.md '앱 프로필'대로 먼저 만든다")
        return 3
    try:
        cfg = load(a.config)
    except (json.JSONDecodeError, KeyError) as e:
        print(f"모름 — aso.json 을 읽지 못했다: {e!r}")
        return 3
    if cfg.get("internal"):
        print(f"모름 — 스토어에 내지 않는 앱이다({cfg['internal']}). 내기로 하면 internal 을 지우고 프로필을 채운다")
        return 3
    if a.live:
        try:
            return live(cfg)
        except Exception as e:  # 열쇠 없음·통신 실패는 전부 «못 봄»
            print(f"모름 — App Store Connect 를 읽지 못했다: {e!r}")
            return 3
    today = datetime.date.today().isoformat()
    if a.looked:
        cfg["looked"] = {f"{i['store']}/{i['locale']}": {"stamp": first_look(i), "date": today, "version": app_version(cfg), "note": a.looked}
                         for i in cfg["listings"]}
        save(a.config, cfg)
        print("도장을 찍었다")
        return 0
    if a.rank:
        for lang, terms in cfg["terms"].items():
            country = {"ko": "kr", "ja": "jp", "en": "us"}.get(lang)
            if not country or country not in cfg.get("countries", ["kr"]):
                continue
            for t in terms:
                r = search_rank(t, country, lang, cfg["apple_id"])
                cfg.setdefault("ranks", []).append({"date": today, "country": country, "term": t, **r})
                print(f"{country} {t}: {r['rank'] or '안 나옴'} / {r['of']}개 · 위 {', '.join(r['top'])}")
                time.sleep(3)
        save(a.config, cfg)
        return 0
    res = check(cfg)
    for lv in ("위반", "모름", "예외", "권고"):
        for _, where, rule, msg in (r for r in res if r[0] == lv):
            print(f"{lv} [{where}] {rule} — {msg}")
    n = {lv: sum(r[0] == lv for r in res) for lv in ("위반", "모름", "권고")}
    print(f"위반 {n['위반']} · 모름 {n['모름']} · 권고 {n['권고']}")
    return 1 if n["위반"] else 3 if n["모름"] else 0


if __name__ == "__main__":
    sys.exit(main())
