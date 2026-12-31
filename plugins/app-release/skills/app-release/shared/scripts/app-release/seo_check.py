#!/usr/bin/env python3
"""웹 검색(SEO)·AI 답변(AEO) 준비 검사 — 기준의 뜻과 근거는 app-release 스킬의 seo.md.

  seo_check.py <seo.json>          배포 전, 소스를 본다. 0 통과 · 1 위반 · 3 모름(통과 아님)
  seo_check.py <seo.json> --live   배포 뒤, 실제 주소를 읽고 잰 날을 seo.json 에 적는다
                                   (--base http://localhost:3000 이면 그 서버를 읽고 적지 않는다)
  seo_check.py <seo.json> --submit 배포 뒤, 사이트맵의 주소를 네이버·Bing 등에 알린다(IndexNow · 구글은 받지 않는다)
  seo_check.py --selftest

seo.json 형식은 seo.md '웹 프로필'. 경로는 seo.json 이 있는 폴더 기준이다.
"""
import argparse, datetime, html, json, re, sys, tempfile, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from pathlib import Path

RULES = {"제목", "설명", "대표주소", "공유그림", "색인차단", "로봇파일", "사이트맵",
         "본문글자", "구조정보", "질문답", "AI로봇", "없는기능"}
# 알려만 주고 막지 않는다 — 없으면 손해라는 공식 근거가 없다(구글은 FAQ 표시를 2026-05 에 없앴다).
ADVICE = {"큰제목", "구조정보없음", "질문답없음", "검색등록", "검색알림"}
ENGINES = {"google": "구글 서치 콘솔", "naver": "네이버 서치어드바이저", "bing": "Bing 웹마스터 도구"}
INDEXNOW = "https://api.indexnow.org/indexnow"  # 한 곳에만 보내면 참여 검색사가 나눠 받는다
# 검색·답변용만 본다. 학습용(GPTBot·ClaudeBot·Google-Extended)은 막아도 인용과 상관없다.
AI_BOTS = ["OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Claude-SearchBot", "Claude-User", "Bingbot"]
SOURCE = {  # 규칙: (소스에 있어야 할 모양, 없을 때 할 말)
    "제목": (r"<title|\btitle\s*[:,]", "제목이 없다"),
    "설명": (r"name=[\"']description|\bdescription\s*[:,]", "설명이 없다"),
    "대표주소": (r"rel=[\"']canonical|\bcanonical\s*:", "대표 주소(canonical)가 없다"),
    "공유그림": (r"og:image|openGraph[\s\S]*\bimages\s*:", "공유 미리보기 그림(og:image)이 없다"),
    "구조정보없음": (r"application/ld\+json", "검색용 구조 정보(JSON-LD)가 없다"),
    "질문답없음": (r"\bFAQPage\b", "자주 묻는 질문(FAQPage)이 없다"),
}
MIN_TEXT = 300  # 이보다 적으면 자바스크립트를 안 돌리는 AI 로봇에게는 빈 화면이다
STALE = 60


def visible(page):
    page = re.sub(r"<!--.*?-->|<(script|style|template|head)\b.*?</\1>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def uncomment(text):
    return re.sub(r"<!--.*?-->|/\*.*?\*/|^\s*//[^\n]*", "", text, flags=re.S | re.M)


def page_body(where, page, out):
    n = len(re.findall(r"<h1[\s>]", page, re.I))
    if n != 1:
        out.append(("큰제목", f"{where}: 큰 제목(h1)이 {n}개다(1개여야 한다)"))
    if len(visible(page)) < MIN_TEXT:
        out.append(("본문글자", f"{where}: 자바스크립트 없이 읽히는 글이 {len(visible(page))}자다({MIN_TEXT}자 이상)"))


def robots_txt(text, urls, out):
    r = urllib.robotparser.RobotFileParser()
    r.parse(text.splitlines())
    for u in urls:
        if not r.can_fetch("Googlebot", u):
            out.append(("색인차단", f"robots 가 구글 로봇에게 {u} 를 막는다"))
        shut = [b for b in AI_BOTS if not r.can_fetch(b, u)]
        if shut:
            out.append(("AI로봇", f"robots 가 {', '.join(shut)} 에게 {u} 를 막는다"))
    if not re.search(r"^\s*sitemap:\s*https?://", text, re.I | re.M):
        out.append(("사이트맵", "robots 가 사이트맵 주소를 알려 주지 않는다"))


def check_source(p, base):
    out = []
    never = [re.compile(x) for x in p.get("never", [])]
    for page in p["pages"]:
        where, files = page["path"], [base / f for f in page["files"]]
        text = uncomment("\n".join(f.read_text("utf8") for f in files))
        for rule, (pattern, say) in SOURCE.items():
            if re.search(pattern, text):
                continue
            if rule == "공유그림" and any(list(f.parent.glob("opengraph-image.*")) for f in files):
                continue
            out.append((rule, f"{where}: {say}"))
        if re.search(r"noindex|\bindex\s*:\s*false", text):
            out.append(("색인차단", f"{where}: 검색에 올리지 말라(noindex)고 적혀 있다"))
        out += [("없는기능", f"{where}: 쓰지 않기로 한 말 「{m[0]}」") for r in never if (m := r.search(text))]
        for f in files:
            if f.suffix == ".html":
                page_body(where, f.read_text("utf8"), out)
    robots = p.get("robots")
    if not robots:
        out.append(("로봇파일", "robots 파일이 없다"))
    else:
        text = (base / robots).read_text("utf8")
        if robots.endswith(".txt"):
            robots_txt(text, [p["site"].rstrip("/") + x["path"] for x in p["pages"]], out)
        else:
            text = re.sub(r"^\s*(//|\*|/\*).*$", "", text, flags=re.M)
            if re.search(r"disallow\s*:\s*(\[[^\]]*)?[\"'`]/[\"'`]", text):
                out.append(("색인차단", "robots 가 사이트 전체를 막는다"))
                if any(b in text for b in AI_BOTS):
                    out.append(("AI로봇", "robots 가 AI 검색 로봇을 막는다"))
            if not re.search(r"\bsitemap\s*:", text):
                out.append(("사이트맵", "robots 가 사이트맵 주소를 알려 주지 않는다"))
    if not p.get("sitemap"):
        out.append(("사이트맵", "사이트맵 파일이 없다"))
    elif not (base / p["sitemap"]).is_file():
        raise FileNotFoundError(p["sitemap"])
    todo = [name for k, name in ENGINES.items() if not p.get("engines", {}).get(k)]
    if todo:
        out.append(("검색등록", f"등록한 기록이 없다: {', '.join(todo)} (seo.md '검색엔진 등록')"))
    if not p.get("indexnow"):
        out.append(("검색알림", "IndexNow 키가 없어 --submit 을 못 쓴다"))
    return out


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; seo-check/1.0)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf8", "replace"), r.headers


def optional(url):
    """없음(404)은 '', 그 밖의 실패는 예외 — 못 읽은 것을 없는 것으로 치지 않는다."""
    try:
        return fetch(url)[0]
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return ""
        raise


def attr(tag, name):
    m = re.search(rf"\b{name}\s*=\s*(\"([^\"]*)\"|'([^']*)')", tag, re.I)
    return html.unescape(m[2] if m[2] is not None else m[3]) if m else ""


def metas(page):
    return {(attr(t, "name") or attr(t, "property")).lower(): attr(t, "content")
            for t in re.findall(r"<meta\b[^>]*>", page, re.I)}


def ld_nodes(x):
    if isinstance(x, list):
        return [n for i in x for n in ld_nodes(i)]
    return [x] + [n for v in x.values() for n in ld_nodes(v)] if isinstance(x, dict) else []


def check_page(url, page, header_robots, never):
    """실제로 내보낸 화면 하나. 네트워크를 쓰지 않는다."""
    out, meta = [], metas(page)
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    if not (title and title[1].strip()):
        out.append(("제목", f"{url}: 제목이 없다"))
    if not meta.get("description"):
        out.append(("설명", f"{url}: 설명이 없다"))
    canon = next((attr(t, "href") for t in re.findall(r"<link\b[^>]*>", page, re.I)
                  if attr(t, "rel").lower() == "canonical"), "")
    if not canon:
        out.append(("대표주소", f"{url}: 대표 주소(canonical)가 없다"))
    elif urllib.parse.urljoin(url, canon).rstrip("/") != url.rstrip("/"):
        out.append(("대표주소", f"{url}: 대표 주소가 다른 화면({canon})을 가리킨다"))
    if not meta.get("og:image"):
        out.append(("공유그림", f"{url}: 공유 미리보기 그림이 없다"))
    if "noindex" in f"{meta.get('robots', '')} {meta.get('googlebot', '')} {header_robots}".lower():
        out.append(("색인차단", f"{url}: 검색에 올리지 말라(noindex)고 내보낸다"))
    page_body(url, page, out)
    nodes = []
    for raw in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            nodes += ld_nodes(json.loads(raw))
        except ValueError:
            out.append(("구조정보", f"{url}: 구조 정보(JSON-LD)가 깨져 읽히지 않는다"))
    if not any(n.get("@type") for n in nodes):
        out.append(("구조정보없음", f"{url}: 구조 정보(JSON-LD)가 없다"))
    asks = [re.sub(r"\s+", " ", str(n.get("name", ""))).strip() for n in nodes if n.get("@type") == "Question"]
    seen = visible(page)
    if not asks:
        out.append(("질문답없음", f"{url}: 자주 묻는 질문(FAQPage)이 없다"))
    out += [("질문답", f"{url}: 화면에 안 보이는 질문 「{q}」") for q in asks if q not in seen]
    out += [("없는기능", f"{url}: 쓰지 않기로 한 말 「{m[0]}」") for r in never if (m := re.search(r, seen))]
    return out


def sitemap_urls(base):
    """사이트맵 묶음이면 한 겹 더 연다."""
    urls = re.findall(r"<loc>\s*(.*?)\s*</loc>", optional(base + "/sitemap.xml"))
    deep = [u for x in urls if x.endswith(".xml") for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", optional(x))]
    return [html.unescape(u) for u in urls + deep if not u.endswith(".xml")]


def submit(path):
    path = Path(path)
    try:
        p = load(path)
        if p.get("internal"):
            print(f"검색에 올리지 않는 웹: {p['internal']}")
            return 0
        site, key = p["site"].rstrip("/"), p.get("indexnow", "")
        if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", key):
            raise ValueError("seo.json 의 indexnow 에 키가 없다")
        if optional(f"{site}/{key}.txt").strip() != key:
            raise ValueError(f"{site}/{key}.txt 가 키를 보여 주지 않는다 — 키 파일을 먼저 배포한다")
        urls = list(dict.fromkeys(u for u in sitemap_urls(site) if u == site or u.startswith(site + "/")))[:10000]
        if not urls:
            raise ValueError("사이트맵에 알릴 주소가 없다")
        body = {"host": urllib.parse.urlsplit(site).netloc, "key": key, "urlList": urls}
        req = urllib.request.Request(INDEXNOW, json.dumps(body).encode(),
                                     {"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=20) as r:
            code = r.status
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"모름: 알리지 못했다 — {type(e).__name__}: {e}")
        return 3
    p["submitted"] = {"date": datetime.date.today().isoformat(), "urls": len(urls)}
    path.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf8")
    print(f"주소 {len(urls)}개를 알렸다(응답 {code}{' — 키 확인 중' if code == 202 else ''}). 색인을 보장하지는 않는다")
    return 0


def check_live(p, base):
    base, site = base.rstrip("/"), p["site"].rstrip("/")
    out = []
    robots = optional(base + "/robots.txt")
    if robots and "<html" not in robots.lower():
        robots_txt(robots, [site + x["path"] for x in p["pages"]], out)
    else:
        out.append(("로봇파일", "/robots.txt 가 없다"))
    listed = {u.rstrip("/") for u in sitemap_urls(base)}
    for x in p["pages"]:
        page, headers = fetch(base + x["path"])
        out += check_page(site + x["path"], page, headers.get("X-Robots-Tag") or "", p.get("never", []))
        if (site + x["path"]).rstrip("/") not in listed:
            out.append(("사이트맵", f"사이트맵에 {x['path']} 가 없다"))
        image = metas(page).get("og:image")
        if image:
            try:
                fetch(urllib.parse.urljoin(base + "/", image))
            except urllib.error.HTTPError as e:
                out.append(("공유그림", f"{x['path']}: 공유 그림 주소가 {e.code} 로 열리지 않는다"))
    return out


def load(path):
    p = json.loads(path.read_text("utf8"))
    if p.get("internal"):
        return p
    if not re.match(r"https://", p.get("site", "")) or not p.get("pages"):
        raise ValueError("site(https 주소)와 pages 가 있어야 한다")
    for x in p["pages"]:
        if not x.get("path", "").startswith("/") or not x.get("files"):
            raise ValueError("pages 마다 path(/ 로 시작)와 files 가 있어야 한다")
    allow = p.get("allow", {})
    if set(allow) - RULES or not all(isinstance(v, str) and v.strip() for v in allow.values()):
        raise ValueError(f"allow 는 «규칙 이름: 까닭» 이다. 규칙: {', '.join(sorted(RULES))}")
    return p


def run(path, live=False, base=None):
    path = Path(path)
    try:
        p = load(path)
        if p.get("internal"):
            print(f"검색에 올리지 않는 웹: {p['internal']}")
            return 0
        found = check_live(p, base or p["site"]) if live else check_source(p, path.parent)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as e:
        print(f"모름: 검사하지 못했다 — {type(e).__name__}: {e}")
        return 3
    allow = p.get("allow", {})
    bad = [x for x in dict.fromkeys(found) if x[0] not in allow and x[0] not in ADVICE]
    tips = [x for x in dict.fromkeys(found) if x[0] in ADVICE]
    for rule, say in bad:
        print(f"위반 [{rule}] {say}")
    for rule, say in tips:
        print(f"권고 [{rule}] {say}")
    for rule, why in allow.items():
        print(f"예외 [{rule}] {why}")
    unknown = 0
    if live and not base:
        p["live"] = {"date": datetime.date.today().isoformat(), "violations": len(bad)}
        path.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf8")
    elif not live:
        try:
            days = (datetime.date.today() - datetime.date.fromisoformat(p["live"]["date"])).days
        except (KeyError, TypeError, ValueError):
            days = None
        if days is None or days > STALE:
            unknown = 1
            print(f"모름: 실제 주소를 {'잰 적이 없다' if days is None else f'{days}일 동안 안 쟀다'} — --live 로 잰다")
    print(f"위반 {len(bad)} · 모름 {unknown} · 권고 {len(tips)}")
    return 1 if bad else 3 if unknown else 0


def selftest():
    import contextlib, io
    good = """import x from 'y';
export const metadata = { title: 'A', description: 'B', alternates: { canonical: '/' },
  openGraph: { images: ['/a.jpg'] } };
// robots: { index: false }
<script type="application/ld+json">{'FAQPage'}</script>"""
    today = datetime.date.today().isoformat()
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)

        def rc(tsx=good, robots="rules: { allow: '/', disallow: ['/api/'] }, sitemap: 'x'", **more):
            for name, body in (("page.tsx", tsx), ("robots.ts", robots), ("sitemap.ts", "x")):
                (d / name).write_text(body, "utf8")
            p = {"site": "https://a.test", "pages": [{"path": "/", "files": ["page.tsx"]}], "robots": "robots.ts",
                 "sitemap": "sitemap.ts", "live": {"date": today}, **more}
            (d / "seo.json").write_text(json.dumps(p), "utf8")
            with contextlib.redirect_stdout(io.StringIO()) as o:
                code = run(d / "seo.json")
            return code, o.getvalue()

        assert rc()[0] == 0, rc()
        for old, rule in (("title: 'A',", "제목"), ("description: 'B',", "설명"), ("canonical: '/'", "대표주소"),
                          ("images: ['/a.jpg']", "공유그림")):
            code, said = rc(good.replace(old, ""))
            assert code == 1 and f"[{rule}]" in said, (rule, said)
        assert "[색인차단]" in rc(good + "\nrobots: { index: false }")[1]
        assert "[색인차단]" in rc(robots="disallow: ['/api/', '/'], sitemap: 'x'")[1]
        assert "[사이트맵]" in rc(robots="allow: '/'")[1]
        assert "[사이트맵]" in rc(sitemap="")[1]
        assert "[없는기능]" in rc(good + "\n자동 신고", never=["자동 신고"])[1]
        code, said = rc(good.replace("FAQPage", "").replace("application/ld+json", ""))
        assert code == 0 and "[질문답없음]" in said and "[구조정보없음]" in said, said
        assert rc(good.replace("title: 'A',", ""), allow={"제목": "까닭"})[0] == 0
        assert rc(allow={"질문답": ""})[0] == 3 and rc(allow={"오타": "까닭"})[0] == 3
        assert rc(live={})[0] == 3 and rc(live={"date": "2020-01-01"})[0] == 3
        assert rc(sitemap="none.ts")[0] == 3 and rc(site="")[0] == 3
        assert rc(internal="사내용")[0] == 0
        assert "네이버" in rc(engines={"google": today})[1] and "검색알림" not in rc(indexnow="abcd1234")[1]
        global optional, INDEXNOW
        real, INDEXNOW = (optional, INDEXNOW), "http://127.0.0.1:9/"
        pages = {"https://a.test/abcd1234.txt": "abcd1234", "https://a.test/sitemap.xml": "<loc>https://a.test/</loc>"}
        optional = lambda u: pages.get(u, "")
        try:
            sent = []
            for key in ("", "abcd1234", "zzzz9999"):  # 키 없음 · 보내다 실패 · 키 파일이 안 열림
                rc(indexnow=key)
                with contextlib.redirect_stdout(io.StringIO()) as o:
                    assert submit(d / "seo.json") == 3
                sent.append(o.getvalue())
            assert "키가 없다" in sent[0] and "URLError" in sent[1] and "키 파일" in sent[2], sent
            assert "submitted" not in json.loads((d / "seo.json").read_text("utf8"))
        finally:
            optional, INDEXNOW = real
        (d / "i.html").write_text("<title>A</title><body><div id=root></div>", "utf8")
        assert "[본문글자]" in rc(pages=[{"path": "/", "files": ["i.html"]}])[1]
    out = []
    robots_txt("User-agent: *\nAllow: /\nUser-agent: OAI-SearchBot\nDisallow: /\nSitemap: https://a.test/s.xml", ["https://a.test/"], out)
    assert [r for r, _ in out] == ["AI로봇"], out
    faq = json.dumps({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "무엇인가요?"}]}, ensure_ascii=False)
    page = f"""<head><title>A</title><meta content="B" name="description"><link rel="canonical" href="https://a.test">
<meta property="og:image" content="/a.jpg"><script type="application/ld+json">{faq}</script></head>
<body><h1>A</h1><p>무엇인가요?</p>{'글' * 300}</body>"""
    u = "https://a.test/"
    assert check_page(u, page, "", []) == [], check_page(u, page, "", [])
    rules = lambda *a: {r for r, _ in check_page(*a)}
    assert rules(u, page.replace("<p>무엇인가요?</p>", ""), "", []) == {"질문답"}
    assert rules(u, page.replace('href="https://a.test"', 'href="https://a.test/b"'), "", []) == {"대표주소"}
    assert rules(u, page, "noindex", []) == {"색인차단"}
    assert rules(u, page.replace('"@type": "FAQPage"', '"@type" "FAQPage"'), "", []) == {"구조정보", "구조정보없음", "질문답없음"}
    assert rules(u, page.replace("<h1>A</h1>", ""), "", ["글글"]) == {"큰제목", "없는기능"}
    print("자체 시험 통과")
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("profile", nargs="?")
    a.add_argument("--live", action="store_true")
    a.add_argument("--submit", action="store_true")
    a.add_argument("--base")
    a.add_argument("--selftest", action="store_true")
    a = a.parse_args()
    if not a.selftest and not a.profile:
        print("seo.json 경로를 준다", file=sys.stderr)
        sys.exit(3)
    sys.exit(selftest() if a.selftest else submit(a.profile) if a.submit else run(a.profile, a.live, a.base))
