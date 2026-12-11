#!/usr/bin/env python3
"""가입한 서비스 장부(~/keys/services.env)와 Chrome 가져오기용 북마크 파일을 관리한다.

장부가 정본이고 북마크 파일은 장부에서 매번 다시 만든다.
비밀번호·키·토큰은 받지도 적지도 않는다.
"""
import argparse, html, os, re, sys, tempfile

LEDGER = os.path.expanduser(os.environ.get("ADD_SERVICE_LEDGER", "~/keys/services.env"))
EXPORT = os.path.expanduser(os.environ.get("ADD_SERVICE_EXPORT", "~/Downloads/Service-bookmarks.html"))
ROOT = "[Service]"
# 하위 폴더 순서 — 여기 없는 종류는 받지 않는다(폴더가 제멋대로 늘지 않게)
CATEGORIES = ["도메인·호스팅", "DB·백엔드", "스토어·개발자", "로그인 콘솔", "결제", "메일·알림",
              "AI·API", "광고·검색", "SNS·마케팅", "판매 채널", "정부·공공", "개발 도구"]
LOGINS = ["google", "github", "apple", "microsoft", "kakao", "naver", "password", "magic-link", "cert", "none"]
FIELDS = ["URL", "ACCOUNT", "LOGIN", "NOTE"]
SECRET = re.compile(r"(password|passwd|비밀번호|secret|token|api[_ -]?key|sk-[A-Za-z0-9]|eyJ[A-Za-z0-9])", re.I)
HEAD = "# add-service 장부 — 가입한 서비스의 주소·계정·로그인 방식. 비밀번호·키는 적지 않는다(비밀번호 관리자에 둔다).\n"


def key_of(name):
    k = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_").upper()
    if not k:  # 한글뿐인 이름 — 글자 코드로 안정된 키를 만든다
        k = "S_" + "".join(f"{ord(c):X}" for c in name if not c.isspace())
    return k


def load(path=None):
    path = path or LEDGER
    out, cur = [], None
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        m = re.match(r"^# \[(.+?)\] (.+)$", line)
        if m:
            cur = {"category": m.group(1), "name": m.group(2), "URL": "", "ACCOUNT": "", "LOGIN": "", "NOTE": ""}
            out.append(cur)
            continue
        m = re.match(r"^[A-Z0-9_]+_(URL|ACCOUNT|LOGIN|NOTE)=(.*)$", line)
        if m and cur is not None:
            v = m.group(2)
            if len(v) >= 2 and v[0] == v[-1] == '"':
                v = v[1:-1].replace('\\"', '"')
            cur[m.group(1)] = v
    return out


def save(items, path=None):
    path = path or LEDGER
    items = sorted(items, key=lambda s: (CATEGORIES.index(s["category"]), s["name"].lower()))
    lines = [HEAD]
    for s in items:
        lines.append(f"\n# [{s['category']}] {s['name']}\n")
        k = key_of(s["name"])
        for f in FIELDS:
            v = s[f].replace('"', '\\"')
            lines.append(f'{k}_{f}="{v}"\n')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.writelines(lines)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def upsert(items, name, category, url, account, login, note):
    if category not in CATEGORIES:
        sys.exit(f"종류가 목록에 없다: {category}\n고를 것: {' | '.join(CATEGORIES)}")
    if login and login not in LOGINS:
        sys.exit(f"로그인 방식이 목록에 없다: {login}\n고를 것: {' | '.join(LOGINS)}")
    if not re.match(r"^https://", url or ""):
        sys.exit("주소는 https:// 로 시작해야 한다")
    for v in (name, account, note):
        if v and SECRET.search(v):
            sys.exit("비밀번호·키로 보이는 말이 들어 있다 — 장부에는 적지 않는다")
    dup = [s for s in items if key_of(s["name"]) == key_of(name) and s["name"] != name]
    if dup:
        sys.exit(f"이름이 겹친다: {dup[0]['name']}")
    old = next((s for s in items if s["name"] == name), None)
    new = {"category": category, "name": name, "URL": url, "ACCOUNT": account or "", "LOGIN": login or "", "NOTE": note or ""}
    if old:
        old.update(new)
        return "수정"
    items.append(new)
    return "추가"


def export(items, path=None):
    path = path or EXPORT
    e = html.escape
    out = ["<!DOCTYPE NETSCAPE-Bookmark-file-1>\n<META HTTP-EQUIV=\"Content-Type\" CONTENT=\"text/html; charset=UTF-8\">\n"
           "<TITLE>Bookmarks</TITLE>\n<H1>Bookmarks</H1>\n<DL><p>\n", f"<DT><H3>{e(ROOT)}</H3>\n<DL><p>\n"]
    for c in CATEGORIES:
        rows = sorted((s for s in items if s["category"] == c), key=lambda s: s["name"].lower())
        if not rows:
            continue
        out.append(f"  <DT><H3>{e(c)}</H3>\n  <DL><p>\n")
        for s in rows:
            out.append(f"    <DT><A HREF=\"{e(s['URL'], quote=True)}\">{e(s['name'])}</A>\n")
        out.append("  </DL><p>\n")
    out.append("</DL><p>\n</DL><p>\n")
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(out)
    return path


def selftest():
    d = tempfile.mkdtemp()
    led, exp = os.path.join(d, "s.env"), os.path.join(d, "b.html")
    items = []
    assert upsert(items, "ImprovMX", "메일·알림", "https://app.improvmx.com/", "a@b.c", "password", '메모 "따옴표"') == "추가"
    assert upsert(items, "가비아", "도메인·호스팅", "https://www.gabia.com/", "", "password", "") == "추가"
    save(items, led)
    back = load(led)
    assert len(back) == 2 and back[1]["NOTE"] == '메모 "따옴표"', back      # 왕복해도 값이 같다
    assert back[0]["name"] == "가비아"                                        # 종류 순서대로 선다
    assert oct(os.stat(led).st_mode)[-3:] == "600"
    assert upsert(back, "ImprovMX", "메일·알림", "https://app.improvmx.com/", "x@y.z", "password", "") == "수정" and len(back) == 2
    for bad in (dict(category="없는종류"), dict(url="http://x.y"), dict(note="password: abc"), dict(login="pw")):
        a = dict(name="X", category="결제", url="https://x.y", account="", login="google", note="")
        a.update(bad)
        try:
            upsert(list(back), **a)
            raise AssertionError(f"막혀야 한다: {bad}")
        except SystemExit:
            pass
    h = open(export(back, exp), encoding="utf-8").read()
    assert h.index("도메인·호스팅") < h.index("메일·알림") and ">ImprovMX</A>" in h and "x@y.z" not in h  # 계정은 북마크에 안 나간다
    print("selftest 통과")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("add")
    a.add_argument("--name", required=True)
    a.add_argument("--category", required=True)
    a.add_argument("--url", required=True)
    a.add_argument("--account", default="")
    a.add_argument("--login", default="")
    a.add_argument("--note", default="")
    sub.add_parser("list")
    sub.add_parser("export")
    p.add_argument("--selftest", action="store_true")
    args = p.parse_args()
    if args.selftest:
        return selftest()
    items = load()
    if args.cmd == "add":
        did = upsert(items, args.name, args.category, args.url, args.account, args.login, args.note)
        save(items)
        print(f"{did} [{args.category}] {args.name} — {LEDGER} · 북마크 파일 {export(items)}")
    elif args.cmd == "list":
        for c in CATEGORIES:
            rows = [s for s in items if s["category"] == c]
            if rows:
                print(f"[{c}] " + " · ".join(f"{s['name']}({s['ACCOUNT'] or '계정 모름'})" for s in rows))
        print(f"합계 {len(items)}개")
    elif args.cmd == "export":
        print(export(items))
    else:
        p.print_help()


if __name__ == "__main__":
    main()
