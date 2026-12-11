#!/usr/bin/env python3
# /design choose 1·2단계 — 화면 요소 전수 조사(범용, 2026-11-21 사용자: 조사 도구는 범용이어야 한다).
# 메뉴를 실제로 하나씩 눌러 화면을 찾고(고정 목록 아님), 접힌 것을 펼친 뒤 보이는 요소를 «하는 일»로 묶어
# 같은 기능이 몇 가지 모양인지 센다. 모양마다 첫 실물을 잘라 그림으로 남긴다.
# 프로젝트마다 다른 것(메뉴 자리·화면 이름 읽는 법·부품 클래스·추가로 띄울 화면)은 설정 JSON 으로 받는다 — 없으면 기본값.
# 사용: ui_inventory.py <URL|HTML 파일> <출력 폴더> [--config 설정.json] [--save-baseline 파일] [--baseline 파일] [--expect 확정값.json]
#       ui_inventory.py --check-expect <inventory.json> <확정값.json>   — 확정한 후보 값과 다른 사이트 모양이 있으면 종료 1(2026-12-01)
#   --save-baseline : 지금 모양(색 뺀 지문)을 기준선으로 저장 — /design choose 4단계 적용이 끝난 직후에 쓴다
#   --baseline      : 기준선에 없는 새 모양이 생기면 기능·예시와 함께 알리고 종료 1 — /design check 가 쓴다
# 출력: <출력>/inventory.json {views:[{view,n}], groups:{기능:[{tag,sig,sig_nc,count,views,samples,crop,cls,data}]}, errors}
# 종료 0 · 1 화면 오류 또는 기준선 밖 새 모양 · 3 브라우저 없음 · 자체 시험: ui_inventory.py --selftest
import hashlib, json, os, sys

DEFAULT = {
    "scope": "main",                      # 요소를 찾을 자리(없으면 body)
    "nav": "nav a[href], nav button, [role=navigation] a, [role=navigation] button, aside nav a, aside nav button",
    "view_key": "location.pathname+location.hash+'|'+((document.querySelector('main h1,main h2,h1,h2')||{}).textContent||'').trim().slice(0,40)",
    "toggles": "",                        # 누르면 메뉴 목록이 바뀌는 단추(보기 바꾸기) — 누른 뒤 메뉴를 다시 돈다
    "expand": "document.querySelectorAll('details').forEach(d=>d.open=true)",
    "extra_views": [],                    # [{name, js}] 메뉴로는 안 닿는 화면(단계·탭 안쪽)을 여는 JS
    "tabs": "[role=tablist]",             # 이 안의 단추는 「단계·탭 이동」
    "multi": "[aria-multiselectable] [aria-pressed], [data-multi]",   # 눌러 켜는 단추 중 여럿 고르기
    "classes": [                          # 단추·입력이 아닌 요소의 기능(위에서부터 처음 맞는 것)
        {"sel": "[role=status], .status, .badge-status", "f": "상태 표시"},
        {"sel": ".tag, .chip, .badge, .pill", "f": "꼬리표"},
        {"sel": "[role=alert], .note, .notice, .alert, .callout", "f": "안내 글"},
        {"sel": ".card", "f": "묶음 상자"}],
    "headings": "h1,h2,h3,h4,h5,h6,[role=heading],legend",   # 제목 요소 — 그 밖에 «굵고 짧은 글이 상자 맨 앞»도 제목으로 본다(2026-11-21 사용자: 세부 메뉴 제목 통일)
    "text_rules": [],                     # [[정규식, 기능]] 단추 글 규칙 — 기본 규칙보다 먼저 본다
    "viewport": [1280, 900], "color_scheme": "dark", "wait_ms": 1200,
    "init_js": "",                        # 페이지보다 먼저 도는 JS — 가짜 세션 심기 등(design_metrics.py 와 같은 칸)
    "routes": [],
    # 레벨(2026-11-25 사용자: 메인 메뉴 › 하위 메뉴 › 그 하부… 단계를 나눠 같은 레벨 안에서만 디자인을 맞춘다 — 섞어 통일하면 어색해진다)
    "levels": [],                         # [{name, sel}] 위에서부터 처음 맞는 것(요소 자신에 e.matches) — 메뉴처럼 납작한 목록의 단계를 클래스로 가른다
    "depth": None,
    # 메뉴별 레이아웃(2026-11-25 사용자: 부품을 정한 뒤 메뉴마다 레이아웃을 확정해 반영) — 같은 틀을 쓰는 화면을 한 메뉴로 묶는 JS 식과 그 이름
    "layout_key": "",                     # 비면 view_key 와 같다(화면마다 따로)
    "layout_name": "",                    # 비면 첫 화면의 view 이름
    # 페이지 구성 나무(2026-11-25 사용자 결정: 레이아웃 먼저 — 페이지 구성을 분석해 같은 구성끼리 묶는다)
    "skeleton": None,                     # {root, roles:[{name, sel}]} 역할 상자만 남긴 나무. 같은 형제가 이어지면 «…반복»으로 접는다
    "views_js": "",
    "max_depth": None,                    # 1단계 레이아웃 확정 뒤 «최대 겹 수» — 넘는 페이지가 있으면 종료 1(2026-11-25 /design choose 흐름 3)                       # [{name, js}] 를 돌려주는 JS — 메뉴로 다 닿지 않는 화면(브랜드마다 같은 메뉴 등)을 모두 연다                        # {sel, names:[…]} 위 규칙에 안 걸린 요소는 sel 로 맞는 조상 수(자기 제외)로 단계를 정한다 — names[n](넘치면 마지막)                         # [{match 정규식, status, json} | {match, abort}] 가짜 응답 — 운영 서버에 보내지 않고 로그인 화면을 연다
}
# 단추 글 기본 규칙(한국어·영어) — 프로젝트 규칙(text_rules) 뒤에 본다
BASE_TEXT = [
    [r"⇄", "보기 바꾸기"],
    [r"보내기|반영|확정|받기|진행|저장|맞음|합격|올려|submit|save|send|confirm|apply", "보내기·확정"],
    [r"지우기|삭제|빼기|안 받기|^다시$|^×$|^✕$|delete|remove", "지우기·거절"],
    [r"추가|더하기|＋|^\+$|지정|찾아|add|new|browse", "더하기·찾기"],
    [r"가기|열기|이전|다음|보기|닫기|open|next|back|close|view", "이동 단추"],
    [r"^[−＋+-]$", "수 바꾸기"]]

JS_COLLECT = r"""
(C) => {
  const root = document.querySelector(C.scope) || document.body;
  const navEls = new Set(document.querySelectorAll(C.nav));
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 2 && r.height > 2 && s.visibility != 'hidden' && s.display != 'none' && +s.opacity > 0.05; };
  const tx = e => (e.innerText || e.value || e.getAttribute('aria-label') || e.title || '').trim().replace(/\s+/g, ' ').slice(0, 40);
  const RULES = C.text_rules.concat(C.base_text).map(([r, f]) => [new RegExp(r, 'i'), f]);
  const fn = e => {
    const t = e.tagName, x = tx(e), role = e.getAttribute('role');
    if (navEls.has(e)) return /⇄/.test(x) ? '보기 바꾸기' : '메뉴 이동';
    if (t == 'SELECT') return '하나 고르기';
    if (t == 'INPUT' && e.type == 'checkbox') return '여럿 고르기';
    if (t == 'INPUT' && e.type == 'radio') return '하나 고르기';
    if (t == 'INPUT' && /^(button|submit|reset)$/.test(e.type)) { /* 단추로 본다 */ } else if (t == 'INPUT' || t == 'TEXTAREA') return '글 입력';
    if (t == 'SUMMARY') return '접기·펼치기';
    if (t == 'A' && role != 'button' && role != 'tab') return '바깥 링크';
    if (t == 'BUTTON' || t == 'INPUT' || role == 'button' || role == 'tab' || t == 'A') {
      if (role == 'tab' || (C.tabs && e.closest(C.tabs))) return '단계·탭 이동';
      if (e.hasAttribute('aria-pressed')) return (C.multi && e.matches(C.multi)) ? '여럿 고르기' : '하나 고르기';
      for (const [re, f] of RULES) if (re.test(x)) return f;
      return '그 밖 단추';
    }
    if (C.headings && e.matches(C.headings)) return '제목';
    if (e.hasAttribute('data-inv-h')) return '제목';
    for (const c of C.classes) if (e.matches(c.sel)) return c.f;
    if (t == 'DETAILS') return '접는 상자';
    if (t == 'TABLE') return '표';
    return null;
  };
  const sig = e => { const s = getComputedStyle(e);   // 높이는 내용 양을 따라가므로 모양에서 뺀다
    return [e.tagName, s.backgroundColor, s.borderTopColor, s.borderTopWidth, s.borderLeftWidth, s.borderRadius, s.paddingTop + ' ' + s.paddingLeft, s.fontSize, s.fontWeight, s.color, s.boxShadow == 'none' ? '' : 'shadow'].join('|'); };
  const Q = 'select,input,textarea,button,summary,a[href],details,table,[role=button],[role=tab]' + C.classes.map(c => ',' + c.sel).join('') + (C.headings ? ',' + C.headings : '');
  // 이름 없는 제목: 자기 글이 1~40자 · 굵기 600 이상 · 부모의 첫 요소 · 단추·링크·칩 안이 아님
  const own = e => [...e.childNodes].filter(n => n.nodeType == 3).map(n => n.textContent).join('').trim();
  const hx = [...root.querySelectorAll('b,strong,div,span,p,label')].filter(e => { const t = own(e) || (e.children.length == 0 ? e.textContent.trim() : '');
    if (!t || t.length > 40 || +getComputedStyle(e).fontWeight < 600) return false;
    if (e.closest('button,a,summary,select,option,[role=button],[role=tab],th,td,li.chip,.chip,.tag,label:has(input)')) return false;
    if (C.headings && e.closest(C.headings)) return false;
    const p = e.parentElement; return p && p.firstElementChild == e; });
  hx.forEach(e => e.setAttribute('data-inv-h', ''));
  const lvOf = e => { for (const L of C.levels || []) if (e.matches(L.sel)) return L.name;
    if (!C.depth) return ''; let n = 0, p = e.parentElement; while (p && p != document.body) { if (p.matches(C.depth.sel)) n++; p = p.parentElement; }
    return C.depth.names[Math.min(n, C.depth.names.length - 1)]; };
  const els = new Set([...root.querySelectorAll(Q), ...navEls, ...hx]);
  const out = [];
  let i = 0;
  els.forEach(e => { i++; if (!vis(e)) return; const f = fn(e); if (!f) return;
    e.setAttribute('data-inv', i);
    const bb = e.getBoundingClientRect();   // 화면 속 자리(문서 좌표) — 고르기 화면의 위치 지도에 쓴다(2026-12-01)
    out.push({ i, f, sig: sig(e), text: tx(e), at: [Math.round(bb.left + scrollX), Math.round(bb.top + scrollY), Math.round(bb.width), Math.round(bb.height)], cls: (e.className && e.className.baseVal === undefined) ? String(e.className) : '', data: Object.keys(e.dataset).filter(k => k != 'inv').join(','), tag: e.tagName, lv: lvOf(e) }); });
  return out;
}
"""

NC = [0, 3, 4, 5, 6, 7, 8, 10]   # 색(바탕·테두리색·글자색)을 뺀 지문 칸 — 색은 토큰이 맞추고, 모양만 본다


def sig_nc(sig):
    p = sig.split("|")
    return "|".join(p[k] for k in NC if k < len(p))


def load_cfg(path):
    cfg = dict(DEFAULT)
    if path:
        user = json.load(open(path, encoding="utf-8"))
        cfg.update({k: v for k, v in user.items() if k in DEFAULT})
    cfg["base_text"] = BASE_TEXT
    return cfg


def drift(groups, base):
    """기준선(기능 → 색 뺀 지문 목록)에 없는 새 모양. [(기능, 지문, 개수, 예시)]"""
    new = []
    for f, rows in groups.items():
        known = set(base.get(f, []))
        for r in rows:
            if r["sig_nc"] not in known:
                new.append((f, r["sig_nc"], r["count"], " / ".join(r["samples"][:2])))
    return new


SPEC_KEYS = ("borderTopWidth", "borderLeftWidth", "borderRadius", "fontSize", "fontWeight", "shadow", "filled")


def got_of(sig):   # 지문 → 고른 견본과 같은 열쇠의 값(색은 토큰이 맞추므로 «바탕 있음/없음»만 본다)
    p = (sig.split("|") + [""] * 11)[:11]
    return {"borderTopWidth": p[3], "borderLeftWidth": p[4], "borderRadius": p[5], "fontSize": p[7], "fontWeight": p[8],
            "shadow": p[10] == "shadow", "filled": p[1] not in ("rgba(0, 0, 0, 0)", "transparent", "")}


def expect_miss(groups, expect):
    """확정한 후보 값(/design choose final/parts 의 expect)과 다른 사이트 모양. [(고른 칸, 기능, 개수, 예시, 다른 값)]
    shortcut: 여백(padding)·색은 보지 않는다 — 여백은 견본 크기가 화면과 달라서, 색은 토큰 가드가 맡아서. 여백까지 맞출 때 열쇠를 더한다."""
    miss = []
    for fid, e in expect.items():
        for of in e.get("of", []):
            f, _, tag = of.partition(":")
            for r in groups.get(f, []):
                if (tag and r.get("tag") != tag) or (e.get("lv") and r.get("lv", "") != e["lv"]): continue
                got = got_of(r["sig"])
                if "sizes" in e:
                    if e["sizes"] and got["fontSize"] not in e["sizes"]: diff = f"글자 {got['fontSize']} ∉ 단계표 {'·'.join(e['sizes'])}"
                    else: continue
                else:
                    specs = e.get("specs") or []
                    if not specs: continue
                    best = min(specs, key=lambda sp: sum(str(sp.get(k)) != str(got[k]) for k in SPEC_KEYS))
                    bad = [k for k in SPEC_KEYS if str(best.get(k)) != str(got[k])]
                    if not bad: continue
                    diff = " · ".join(f"{k} {got[k]}→{best.get(k)}" for k in bad)
                miss.append((fid, f, r["count"], " / ".join(r["samples"][:2]), diff))
    return miss


def report_expect(groups, path):
    if not os.path.exists(path): print("[모름] 확정 값 파일 없음 — /design choose 확정 뒤 final/parts 의 expect 를 저장한다"); return 3
    miss = expect_miss(groups, json.load(open(path, encoding="utf-8")))
    for fid, f, n, ex, d in miss: print(f"[확정과 다름] {fid}({f}) · {n}곳 · 예: {ex or '-'} · {d}")
    print(f"확정 값과 다른 모양 {len(miss)}가지" if miss else "확정 값과 다른 모양 없음")
    return 1 if miss else 0


def baseline_of(groups):
    return {f: sorted({r["sig_nc"] for r in rows}) for f, rows in groups.items()}


JS_SKEL = r"""(C) => {
  const S = C.skeleton, root = document.querySelector(S.root || C.scope) || document.body;
  const role = e => { for (const r of S.roles) if (e.matches(r.sel)) return r.name; return null; };
  const vis = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility != 'hidden';
  let maxd = 0;
  const kids = (e, d) => { const out = [];
    for (const c of e.children) { if (!vis(c)) continue; const r = role(c);
      if (r) { maxd = Math.max(maxd, d + 1); out.push({ r, k: kids(c, d + 1), el: c }); } else out.push(...kids(c, d)); }
    return out; };
  const cols = L => { if (L.length < 2) return 1; const t = L[0].el.getBoundingClientRect().top; return L.filter(x => Math.abs(x.el.getBoundingClientRect().top - t) < 4).length; };
  const pack = L => { const s = L.map(x => ({ r: x.r, k: pack(x.k), c: cols(x.k) })), o = [];
    for (const x of s) { const p = o[o.length - 1], j = JSON.stringify(x);
      if (p && p._j == j) p.n++; else o.push({ ...x, n: 1, _j: j }); }
    return o.map(({ _j, ...x }) => ({ ...x, n: x.n > 1 ? 2 : 1 })); };   // 반복은 «여럿» 하나로 — 브랜드마다 편 수가 달라도 같은 구성
  const top = kids(root, 0);
  return { tree: pack(top), cols: cols(top), depth: maxd };
}"""


def run(src, out, cfg):
    os.makedirs(os.path.join(out, "crops"), exist_ok=True)
    try: from playwright.sync_api import sync_playwright
    except Exception: print("[모름] playwright 없음"); return None
    tmp = None
    if src.startswith(("http://", "https://", "file://")): url = src
    else:
        body = open(src, encoding="utf-8").read()
        if body.lstrip()[:9].lower() != "<!doctype":   # 조각 HTML(아티팩트 본문)은 문서 틀을 씌워 띄운다
            tmp = os.path.join(os.path.dirname(os.path.abspath(src)), ".ui_inventory.html")
            open(tmp, "w", encoding="utf-8").write("<!doctype html><meta charset=utf-8>" + body)
        url = "file://" + os.path.abspath(tmp or src)
    res, errs, seen = {}, [], []
    with sync_playwright() as pw:
        try: b = pw.chromium.launch(channel="chrome")
        except Exception: b = pw.chromium.launch()
        w, h = cfg["viewport"]
        pg = b.new_page(viewport={"width": w, "height": h}, color_scheme=cfg["color_scheme"])
        pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
        if cfg.get("init_js"): pg.add_init_script(cfg["init_js"])
        if cfg.get("routes"):
            import re as _re
            rts = [(_re.compile(r["match"]), r) for r in cfg["routes"]]
            def _handle(route, req):
                hit = next((r for rx, r in rts if rx.search(req.url)), None) if req.resource_type != "document" else None
                if not hit: return route.fallback()
                if hit.get("abort"): return route.abort()
                route.fulfill(status=hit.get("status", 200), content_type="application/json", body=json.dumps(hit.get("json")))
            pg.route("**/*", _handle)
        pg.goto(url); pg.wait_for_timeout(cfg["wait_ms"])
        crops = {}; lays = {}

        def collect(name):
            if any(v["view"] == name for v in seen): return
            try: pg.evaluate(cfg["expand"])
            except Exception: pass
            try:   # 메뉴마다 첫 화면 한 장(위 900px) — 레이아웃 고르기에 지금 모습으로 쓴다
                sk = pg.evaluate(JS_SKEL, cfg) if cfg["skeleton"] else None
                lk = json.dumps(sk["tree"], ensure_ascii=False) if sk else (pg.evaluate(cfg["layout_key"]) if cfg["layout_key"] else name)
                nm = (pg.evaluate(cfg["layout_name"]) if cfg["layout_name"] else name) or name
                if lk in lays and nm not in lays[lk]["names"]: lays[lk]["names"].append(nm)
                if lk not in lays:
                    hh = "L_" + hashlib.md5(str(lk).encode()).hexdigest()[:10]
                    pg.screenshot(path=os.path.join(out, "crops", hh + ".jpg"), type="jpeg", quality=55)
                    lays[lk] = {"key": lk, "name": nm, "names": [nm], "shot": hh, "views": [], "lv": {}, "tree": sk and sk["tree"], "cols": sk and sk["cols"], "depth": sk and sk["depth"]}
                lays[lk]["views"].append(name); L = lays[lk]
            except Exception as e: L = None; errs.append(f"레이아웃 {name}: {e}"[:160])
            pg.wait_for_timeout(80)
            items = pg.evaluate(JS_COLLECT, cfg)
            try: tt = (pg.evaluate(cfg.get("view_name") or cfg["layout_name"]) if (cfg.get("view_name") or cfg["layout_name"]) else "") or name   # 사람이 읽는 화면 이름 — «지금 쓰는 곳»에 보인다
            except Exception: tt = name
            pw_, ph_ = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
            seen.append({"view": name, "n": len(items), "name": tt, "W": pw_, "H": ph_,
                         "els": [it["at"] + [it["f"]] for it in items if it.get("at")]})   # 위치 지도의 바탕(그 화면의 모든 요소 자리)
            if L is not None and len(L["views"]) == 1:
                for it in items: L["lv"][it["lv"]] = L["lv"].get(it["lv"], 0) + 1
            for it in items:
                key = it["f"] + "§" + it["lv"] + "§" + it["sig"]
                r = res.setdefault(key, {"f": it["f"], "lv": it["lv"], "sig": it["sig"], "sig_nc": sig_nc(it["sig"]), "count": 0, "views": [], "samples": [],
                                         "cls": it["cls"], "tag": it["tag"], "data": set()})
                r["count"] += 1
                if name not in r["views"]:
                    r["views"].append(name)
                    if it.get("at"): r.setdefault("at", {})[name] = it["at"]   # 화면마다 첫 자리 하나 — «어느 화면의 어디»
                if len(r["samples"]) < 4 and it["text"] and it["text"] not in r["samples"]: r["samples"].append(it["text"])
                if it["data"]: r["data"].update(it["data"].split(","))
                if key not in crops:
                    hh = hashlib.md5(key.encode()).hexdigest()[:10]; fp = os.path.join(out, "crops", hh + ".png")
                    try:
                        loc = pg.locator(f'[data-inv="{it["i"]}"]').first; box = loc.bounding_box()
                        if box and box["height"] < 700 and box["width"] < 1300: loc.screenshot(path=fp, timeout=3000); crops[key] = hh
                    except Exception: pass
                r["crop"] = crops.get(key, "")

        def walk_nav():   # 메뉴를 하나씩 실제로 누르고 그 화면을 센다
            n = pg.locator(cfg["nav"]).count()
            for k in range(n):
                btn = pg.locator(cfg["nav"]).nth(k)
                try:
                    if (btn.get_attribute("href") or "").startswith(("http", "mailto")): continue   # 바깥으로 나가는 메뉴는 누르지 않는다
                    btn.click(timeout=2000)
                except Exception: continue
                pg.wait_for_timeout(80)
                try: collect(pg.evaluate(cfg["view_key"]))
                except Exception as e: errs.append(f"메뉴 {k}: {e}"[:160])

        collect(pg.evaluate(cfg["view_key"]))
        walk_nav()
        if cfg["toggles"]:
            for t in pg.locator(cfg["toggles"]).all():
                try: t.click(timeout=2000); pg.wait_for_timeout(80)
                except Exception: continue
                walk_nav()
        more = []
        if cfg["views_js"]:
            try: more = pg.evaluate(cfg["views_js"]) or []
            except Exception as e: errs.append(f"views_js: {e}"[:160])
        for x in cfg["extra_views"] + more:
            try: pg.evaluate(x["js"]); pg.wait_for_timeout(80); collect(x["name"])
            except Exception as e: errs.append(f'{x["name"]}: {e}'[:160])
        b.close()
    if tmp: os.remove(tmp)
    for r in res.values(): r["data"] = sorted(r["data"])
    groups = {}
    for r in sorted(res.values(), key=lambda r: -r["count"]): groups.setdefault(r["f"], []).append(r)
    return {"views": seen, "groups": groups, "layouts": list(lays.values()), "errors": errs}


def over_depth(inv, mx):   # 확정한 최대 겹 수를 넘는 페이지
    if not mx: return []
    return [(L.get("depth") or 0, L.get("name", "")) for L in inv.get("layouts") or [] if (L.get("depth") or 0) > mx]


def selftest():
    s = "BUTTON|rgb(0, 0, 0)|rgb(1, 1, 1)|1px|1px|6px|5px 16px|14px|400|rgb(2, 2, 2)|"
    assert sig_nc(s) == "BUTTON|1px|1px|6px|5px 16px|14px|400|", sig_nc(s)
    g = {"주 단추": [{"sig_nc": "A", "count": 3, "samples": ["보내기"]}], "표": [{"sig_nc": "T", "count": 1, "samples": []}]}
    base = baseline_of(g)
    assert drift(g, base) == [], "기준선과 같은데 새 모양이라 함"
    g["주 단추"].append({"sig_nc": "B", "count": 2, "samples": ["확정"]})
    assert [d[1] for d in drift(g, base)] == ["B"], "새 모양을 못 잡음"
    g["새 기능"] = [{"sig_nc": "C", "count": 1, "samples": []}]
    assert len(drift(g, base)) == 2, "기준선에 없던 기능의 모양을 못 잡음"
    c = load_cfg(None)
    assert c["base_text"] and all(k in c for k in DEFAULT) and c["levels"] == [] and c["depth"] is None
    assert over_depth({"layouts": [{"depth": 5, "name": "a"}, {"depth": 3, "name": "b"}]}, 4) == [(5, "a")] and over_depth({"layouts": []}, None) == []
    assert "pack" in JS_SKEL and c["skeleton"] is None and c["views_js"] == ""
    assert "lvOf" in JS_COLLECT and 'it["lv"]' in open(__file__, encoding="utf-8").read(), "레벨을 지문 열쇠에 넣지 않음"
    S = "BUTTON|rgba(0, 0, 0, 0)|x|1px|1px|0px|4px 8px|14px|500|x|"
    ex = {"secondary": {"of": ["그 밖 단추"], "lv": "", "specs": [dict(borderTopWidth="1px", borderLeftWidth="1px", borderRadius="0px", fontSize="14px", fontWeight="500", shadow=False, filled=False)]}}
    G2 = {"그 밖 단추": [{"sig": S, "count": 2, "samples": ["열기"]}]}
    assert expect_miss(G2, ex) == [], "확정 값과 같은 모양을 다르다고 함"
    G2["그 밖 단추"].append({"sig": S.replace("|0px|", "|6px|"), "count": 1, "samples": ["찾기"]})
    m = expect_miss(G2, ex)
    assert len(m) == 1 and "borderRadius 6px→0px" in m[0][4], f"확정과 다른 모서리를 못 잡음 {m}"
    hs = {"heading_scale": {"of": ["제목"], "sizes": ["24px", "16px"]}}
    assert len(expect_miss({"제목": [{"sig": "H2|x|x|0px|0px|0px|0px 0px|18px|700|x|", "count": 1, "samples": []}]}, hs)) == 1, "단계표 밖 제목 크기를 못 잡음"
    print("자체 시험 8건 통과"); return 0


def main(a):
    if a == ["--selftest"]: return selftest()
    if a[:1] == ["--check-expect"] and len(a) == 3:   # 이미 모은 inventory(크롬으로 잰 작업실 등)를 확정 값과 대조
        return report_expect(json.load(open(a[1], encoding="utf-8"))["groups"], a[2])
    opt = {k: None for k in ("--config", "--save-baseline", "--baseline", "--expect")}
    pos = []
    it = iter(a)
    for x in it:
        if x in opt: opt[x] = next(it, None)
        else: pos.append(x)
    if len(pos) != 2: print("사용: ui_inventory.py <URL|HTML> <출력 폴더> [--config 설정.json] [--save-baseline 파일] [--baseline 파일]"); return 3
    inv = run(pos[0], pos[1], load_cfg(opt["--config"]))
    if inv is None: return 3
    json.dump(inv, open(os.path.join(pos[1], "inventory.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    G = inv["groups"]
    print(f"화면 {len(inv['views'])}개 · 요소 {sum(r['count'] for L in G.values() for r in L)}개 · 모양 {sum(len(L) for L in G.values())}가지"
          f"(색 빼면 {sum(len({r['sig_nc'] for r in L}) for L in G.values())}가지)")
    for f, L in sorted(G.items(), key=lambda kv: -sum(r['count'] for r in kv[1])):
        print(f"  {f}: {sum(r['count'] for r in L)}개 · 모양 {len({r['sig_nc'] for r in L})}가지")
    LV = sorted({r.get("lv", "") for L in G.values() for r in L} - {""})
    for lv in LV:   # 레벨마다 기능·모양 수(같은 레벨 안에서만 맞춘다)
        rows = [r for L in G.values() for r in L if r.get("lv") == lv]
        print(f"  [레벨] {lv}: 요소 {sum(r['count'] for r in rows)}개 · 기능 {len({r['f'] for r in rows})}가지 · 모양 {len({(r['f'], r['sig_nc']) for r in rows})}가지")
    for e in inv["errors"]: print("[오류]", e)
    rc = 1 if inv["errors"] else 0
    over = over_depth(inv, load_cfg(opt["--config"])["max_depth"])
    for d, nm in over: print(f"[겹 초과] {nm} · {d}겹")
    if over: rc = 1
    if opt["--save-baseline"]:
        json.dump(baseline_of(G), open(opt["--save-baseline"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("기준선 저장:", opt["--save-baseline"])
    if opt["--baseline"]:
        if not os.path.exists(opt["--baseline"]): print("[모름] 기준선 없음 — /design choose 4단계에서 --save-baseline 으로 만든다"); return 3
        new = drift(G, json.load(open(opt["--baseline"], encoding="utf-8")))
        for f, s, n, ex in new: print(f"[새 모양] {f} · {n}곳 · 예: {ex or '-'} · {s}")
        print(f"기준선 밖 새 모양 {len(new)}가지" if new else "기준선 밖 새 모양 없음")
        if new: rc = 1
    if opt["--expect"]:
        r = report_expect(G, opt["--expect"])
        if r: rc = max(rc, r)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
