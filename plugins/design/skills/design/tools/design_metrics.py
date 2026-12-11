#!/usr/bin/env python3
# /design check 4단계 — 「정돈」(4-40)·「AI 가 만든 티」(9-13)·「공간 효율」(1-13)을 눈이 아니라 숫자로 잰다(스킬 목적 3·6·7).
# 화면을 실제로 띄워 본문 안 보이는 요소의 «계산된 스타일»을 센다. 소스 grep 이 아니라 나온 것을 잰다(측정 규율 11).
# 사용: design_metrics.py <URL|HTML>… [--config 설정.json] [--out 결과.json]
#   설정(없으면 기본값 — 기준이 없는 지표는 «모름»): {
#     "scope": "main",                 본문 자리(없으면 body)
#     "card": ".card",                 카드 선택자(정렬선·카드 폭)
#     "font_steps": 7,                 브리프 활자 단계 수(글자 크기 가짓수 상한)
#     "spacing_px": [0,2,4,8,…],       간격 토큰 단계(px) — padding·margin·gap 이 전부 여기 속해야 한다
#     "color_max": 20,                 색 토큰 수(색 가짓수 상한)
#     "columns": 3,                    한 화면 최대 열 수(카드 왼쪽 정렬선 상한)
#     "fill_min": 0.75,                가장 넓은 폭의 내용 폭 비율 하한(브리프가 정하면 그 값)
#     "allow": ["purple", …],          브리프가 고른 신호 — 그 신호는 세지 않는다(9-13 「브리프가 골랐으면 통과」)
#     "brief_fonts": ["Inter"],        브리프가 고른 글꼴 — 맨 앞 글꼴이 여기 있으면 라이브러리 기본 글꼴로 세지 않는다
#     "viewport": [1920,1080], "wait_ms": 1200, "init_js": "",  (init_js: 페이지보다 먼저 도는 JS — 저장소 값 심기 등)
#     "routes": [{"match": 정규식, "status": 200, "json": 값} | {"match": 정규식, "abort": true}]  (가짜 응답 — 위에서부터 처음 맞는 것.
#               로그인이 필요한 화면을 운영 서버에 아무것도 보내지 않고 연다. 문서 요청은 가로채지 않는다)
#   }
# 신호 6종: gradient_text·glow·glass(①) · emoji_icon(②) · same_layout(③ 「제목+설명+카드 3열」 화면 비율) ·
#           filler_phrase(④) · purple(⑤ 브리프에 없는 보라·인디고) · lib_default(⑥ 라이브러리 기본 모서리·그림자·글꼴)
# 종료 0 전부 기준 안 · 1 하나라도 넘었다 · 3 잴 수 없다(브라우저 없음·본문 비었음·기준 없음 — 통과가 아니다) · 자체 시험: --selftest
import json, os, re, sys, tempfile

DEFAULT = {"scope": "main", "card": ".card", "font_steps": None, "spacing_px": None, "color_max": None,
           "columns": None, "fill_min": 0.75, "allow": [], "viewport": [1920, 1080], "wait_ms": 1200, "init_js": "", "routes": [], "brief_fonts": [], "brief_radius": []}

FILLER = r"\b(Welcome|Unlock|Seamless(ly)?|Powerful|Revolutionary|Supercharge|Elevate|Empower|Cutting[- ]edge)\b|강력한|혁신적인|원활한|손쉽게|차원이 다른"
EMOJI = "[\\u{1F300}-\\u{1FAFF}\\u{2600}-\\u{27BF}]"   # 자바스크립트 u 정규식 꼴로 넘긴다
# 라이브러리 기본값(Tailwind·Bootstrap·MUI) — 브리프 토큰이 같은 모서리를 골랐으면 설정 brief_radius 에 그 값(예 "6px"), 글꼴은 brief_fonts
LIB_RADIUS = {"4px", "6px", "0.25rem", "0.375rem"}
LIB_SHADOW = re.compile(r"rgba\(0, 0, 0, 0\.1\) 0px 1px 3px 0px, rgba\(0, 0, 0, 0\.1\) 0px 1px 2px -1px|"
                        r"rgba\(0, 0, 0, 0\.1\) 0px 4px 6px -1px|rgba\(0, 0, 0, 0\.15\) 0px 0\.5rem 1rem")
LIB_FONT = re.compile(r"^\s*(\"?Inter\"?|ui-sans-serif|-apple-system|Roboto|\"?Helvetica Neue\"?)\s*,", re.I)

JS = r"""(cfg) => {
  const root = document.querySelector(cfg.scope);
  if (!root) return { text: 0, noScope: true };   // 본문 자리가 없으면 body 로 대신 재지 않는다 — 엉뚱한 화면을 잰다
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0; };
  const els = [...root.querySelectorAll('*')].filter(vis);
  const fonts = new Set(), colors = new Set(), spacing = new Set(), radius = [], shadow = [], family = new Set();
  let text = 0, gradText = 0, glow = 0, glass = 0, emoji = 0, filler = 0;
  const purple = [];
  const hue = (c) => { const m = c.match(/rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?/); if (!m || m[4] === '0') return null;
    const [r, g, b] = [m[1], m[2], m[3]].map((x) => x / 255); const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    if (d < 0.15) return null; let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h = (h * 60 + 360) % 360;
    return { h, s: d / (1 - Math.abs(mx + mn - 1) || 1) }; };
  for (const el of els) {
    const s = getComputedStyle(el);
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(' ').trim();
    if (own) { text++; fonts.add(s.fontSize); colors.add(s.color); family.add(s.fontFamily);
      if (new RegExp(cfg.FILLER, 'i').test(own)) filler++;
      if (own.length <= 3 && new RegExp(cfg.EMOJI, 'u').test(own) && el.closest('button,a,h1,h2,h3,h4,li,[role=tab]')) emoji++;
      if (/text/.test(s.backgroundClip + s.webkitBackgroundClip) && /gradient/.test(s.backgroundImage)) gradText++; }
    if (s.backgroundColor !== 'rgba(0, 0, 0, 0)') colors.add(s.backgroundColor);
    if (parseFloat(s.borderTopWidth) > 0) colors.add(s.borderTopColor);
    const centered = s.marginLeft === s.marginRight && parseFloat(s.marginLeft) > 0;   // mx-auto 가 계산한 여백은 토큰이 아니다
    for (const k of ['paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'rowGap', 'columnGap']) {
      if (centered && (k === 'marginLeft' || k === 'marginRight')) continue;
      const v = s[k]; if (v && v !== 'normal' && v !== 'auto') spacing.add(Math.abs(parseFloat(v))); }
    if (s.borderTopLeftRadius !== '0px') radius.push(s.borderTopLeftRadius);
    if (s.boxShadow !== 'none') { shadow.push(s.boxShadow);
      if (/rgba?\((?!0, 0, 0)/.test(s.boxShadow) && /\b(\d{2,})px/.test(s.boxShadow)) glow++; }
    if (/blur/.test(s.backdropFilter || s.webkitBackdropFilter || '')) glass++;
    for (const c of [s.backgroundColor, s.borderTopColor, s.color]) { const h = hue(c); if (h && h.h >= 235 && h.h <= 290 && h.s > 0.35) { purple.push(c); break; } }
  }
  const cards = [...root.querySelectorAll(cfg.card)].filter(vis).map((c) => c.getBoundingClientRect());
  const lefts = new Set(cards.map((r) => Math.round(r.left / 4) * 4));
  const rb = root.getBoundingClientRect();
  const right = cards.length ? Math.max(...cards.map((r) => r.right)) : 0;
  const head = root.querySelector('h1,h2'); const desc = head && head.nextElementSibling && head.nextElementSibling.tagName === 'P';
  const rows = {}; cards.forEach((r) => { const k = Math.round(r.top / 8); rows[k] = (rows[k] || 0) + 1; });
  const layout = !!(head && desc && Object.values(rows).some((n) => n === 3));
  return { text, fonts: [...fonts], colors: [...colors], spacing: [...spacing], radius, shadow, family: [...family],
           gradText, glow, glass, emoji, filler, purple: purple.length, lefts: lefts.size, cards: cards.length,
           fill: cards.length && rb.width ? (right - rb.left) / rb.width : null, layout, vw: innerWidth };
}"""


def _brief_font(family, cfg):
    first = family.split(",")[0].strip().strip("'\"").lower()
    return first in {f.lower() for f in cfg.get("brief_fonts") or []}


def judge(m, cfg, layout_ratio=None):
    """측정값 → 항목별 (판정, 근거). 판정은 통과·실패·모름."""
    al, out = set(cfg.get("allow") or []), {}
    def cap(name, val, lim, what):
        out[name] = ("모름", f"{what} {val}가지 — 기준 없음(설정 {name})") if lim is None else \
                    (("통과" if val <= lim else "실패"), f"{what} {val}가지 / 상한 {lim}")
    cap("font_steps", len(m["fonts"]), cfg.get("font_steps"), "글자 크기")
    cap("color_max", len(m["colors"]), cfg.get("color_max"), "색")
    cap("columns", m["lefts"], cfg.get("columns"), "카드 왼쪽 정렬선")
    sp = cfg.get("spacing_px")
    if sp is None: out["spacing_px"] = ("모름", f"간격 값 {len(m['spacing'])}가지 — 토큰 단계 없음(설정 spacing_px)")
    else:
        off = sorted(v for v in m["spacing"] if not any(abs(v - t) < 0.5 for t in sp))
        out["spacing_px"] = ("통과" if not off else "실패", f"토큰 밖 간격 {off[:8]}" if off else "간격 전부 토큰 단계")
    f = m.get("fill")
    out["fill"] = ("모름", "카드 없음 — 내용 폭을 못 잼") if f is None else \
                  (("통과" if f >= cfg.get("fill_min", 0.75) else "실패"), f"내용 폭 {f:.0%} / 하한 {cfg.get('fill_min', 0.75):.0%}")
    sig = {"gradient_text": m["gradText"], "glow": m["glow"], "glass": m["glass"], "emoji_icon": m["emoji"],
           "filler_phrase": m["filler"], "purple": m["purple"],
           "lib_default": sum(r in LIB_RADIUS and r not in cfg.get("brief_radius", []) for r in m["radius"]) + sum(bool(LIB_SHADOW.search(x)) for x in m["shadow"])
                          + sum(bool(LIB_FONT.match(x)) and not _brief_font(x, cfg) for x in m["family"])}
    for k, n in sig.items():
        out[k] = ("통과", f"브리프가 고름(allow) — {n}건") if k in al else (("통과" if n == 0 else "실패"), f"{n}건")
    if layout_ratio is not None:
        out["same_layout"] = ("통과", "브리프가 고름") if "same_layout" in al else \
            (("실패" if layout_ratio >= 0.6 else "통과"), f"「제목+설명+카드 3열」 화면 {layout_ratio:.0%}")
    return out


def run(srcs, cfg):
    try: from playwright.sync_api import sync_playwright
    except Exception: return None, "playwright 없음"
    res = []
    with sync_playwright() as pw:
        try: b = pw.chromium.launch(channel="chrome")
        except Exception: b = pw.chromium.launch()
        w, h = cfg["viewport"]
        for src in srcs:
            url = src if re.match(r"^(https?|file)://", src) else "file://" + os.path.abspath(src)
            pg = b.new_page(viewport={"width": w, "height": h})
            if cfg.get("init_js"): pg.add_init_script(cfg["init_js"])
            if cfg.get("routes"):
                rts = [(re.compile(r["match"]), r) for r in cfg["routes"]]
                def handle(route, req):
                    hit = next((r for rx, r in rts if rx.search(req.url)), None) if req.resource_type != "document" else None
                    if not hit: return route.fallback()
                    if hit.get("abort"): return route.abort()
                    route.fulfill(status=hit.get("status", 200), content_type="application/json", body=json.dumps(hit.get("json")))
                pg.route("**/*", handle)
            try:
                pg.goto(url); pg.wait_for_timeout(cfg["wait_ms"])
                res.append((src, pg.evaluate(JS, {**cfg, "FILLER": FILLER, "EMOJI": EMOJI})))
            except Exception as e:   # 열지 못한 화면은 «빈 화면»으로 남겨 모름이 되게 한다
                print(f"  ? 열지 못함: {src} — {str(e)[:80]}"); res.append((src, {"text": 0}))
            pg.close()
        b.close()
    return res, None


def report(res, cfg):
    empty = [s for s, m in res if m.get("text", 0) < 3]
    ok = [m for _, m in res if m.get("text", 0) >= 3]
    ratio = sum(m["layout"] for m in ok) / len(ok) if len(ok) >= 2 else None
    rows, code = {}, 0
    for s, m in res:
        if m.get("text", 0) < 3: continue
        for k, (v, why) in judge(m, cfg).items():
            rows.setdefault(k, []).append((s, v, why))
    if ratio is not None:
        v, why = judge(ok[0], cfg, ratio)["same_layout"]; rows["same_layout"] = [("전 화면", v, why)]
    print(f"[design_metrics] 화면 {len(res)} · 잰 화면 {len(res) - len(empty)} · 빈 화면 {len(empty)}")
    for s in empty: print(f"  ? {'본문 자리(scope)를 못 찾음' if dict(res)[s].get('noScope') else '본문 글자 3개 미만'} — 잴 것이 없다: {s}")
    for k, lst in rows.items():
        worst = "실패" if any(v == "실패" for _, v, _ in lst) else ("모름" if any(v == "모름" for _, v, _ in lst) else "통과")
        mark = {"통과": "✓", "실패": "✗", "모름": "?"}[worst]
        first = next((x for x in lst if x[1] == worst), lst[0])
        print(f"  {mark} {k}: {worst} — {first[2]}" + (f" ({first[0]})" if len(res) > 1 else ""))
        code = max(code, {"통과": 0, "모름": 3, "실패": 4}[worst])
    if not rows: code = 3
    code = 1 if code == 4 else code
    print({0: "  → 통과", 1: "  → 실패", 3: "  → 모름(기준·본문이 없다 — 통과 아님)"}[code])
    return code, rows


def load_cfg(path):
    cfg = dict(DEFAULT)
    if path: cfg.update({k: v for k, v in json.load(open(path, encoding="utf-8")).items() if k in DEFAULT})
    return cfg


def selftest():
    cfg = {**DEFAULT, "font_steps": 2, "spacing_px": [0, 8, 16], "color_max": 4, "columns": 1, "card": ".card", "wait_ms": 100,
           "viewport": [800, 600]}
    m = {"fonts": ["14px", "16px", "13px"], "colors": ["a", "b"], "spacing": [0, 8, 10], "lefts": 1, "fill": 0.9, "text": 9,
         "radius": ["0.375rem"], "shadow": [], "family": ["Inter, sans-serif"], "gradText": 0, "glow": 0, "glass": 0,
         "emoji": 0, "filler": 0, "purple": 2, "layout": False}
    j = judge(m, cfg)
    assert j["font_steps"][0] == "실패" and j["color_max"][0] == "통과" and j["spacing_px"][0] == "실패"
    assert j["purple"][0] == "실패" and j["lib_default"][0] == "실패" and j["fill"][0] == "통과"
    assert judge(m, {**cfg, "allow": ["purple"]})["purple"][0] == "통과"
    assert judge(m, DEFAULT)["font_steps"][0] == "모름"
    assert judge({**m, "radius": []}, {**cfg, "brief_fonts": ["Inter"]})["lib_default"][0] == "통과"
    assert judge(m, {**cfg, "brief_fonts": ["Inter"], "brief_radius": sorted(LIB_RADIUS)})["lib_default"][0] == "통과"  # 브리프 토큰이 고른 모서리는 기본값이 아니다
    # 실제 브라우저로 — 일부러 넣은 신호를 잡는가(역검산), 깨끗한 화면은 통과하는가
    bad = ("<!doctype html><meta charset=utf-8><main><h2>Welcome</h2><p>강력한 도구</p>"
           "<div style='display:flex;gap:10px'>" + "<div class=card style='width:200px;padding:16px;border-radius:0.375rem;"
           "box-shadow:0 0 24px rgba(99,102,241,.6);backdrop-filter:blur(8px);background:#6366f1;color:#fff'>"
           "<button>🚀</button><span style='background:linear-gradient(90deg,#f0f,#0ff);-webkit-background-clip:text;"
           "background-clip:text;color:transparent'>Unlock</span></div>" * 3 + "</div></main>")
    good = ("<!doctype html><meta charset=utf-8><main style='padding:16px'><h2 style='margin:0'>수거 원장</h2>"
            "<div class=card style='padding:16px;margin:0'><span>가게 547곳</span><span>이번 달</span></div></main>")
    d = tempfile.mkdtemp()
    open(os.path.join(d, "bad.html"), "w").write(bad); open(os.path.join(d, "good.html"), "w").write(good)
    res, err = run([os.path.join(d, "bad.html"), os.path.join(d, "good.html")], cfg)
    if err: print(f"selftest 판정 함수 ok · 브라우저 시험 모름({err})"); return 3
    (_, mb), (_, mg) = res
    jb, jg = judge(mb, cfg), judge(mg, cfg)
    for k in ("gradient_text", "glow", "glass", "emoji_icon", "filler_phrase", "purple", "lib_default"):
        assert jb[k][0] == "실패", (k, jb[k])
    assert all(jg[k][0] == "통과" for k in ("gradient_text", "glow", "glass", "emoji_icon", "filler_phrase", "purple")), jg
    assert jb["spacing_px"][0] == "실패" and jg["spacing_px"][0] == "통과", (jb["spacing_px"], jg["spacing_px"])
    print("selftest ok")
    return 0


def main(a):
    if "--selftest" in a: return selftest()
    cfg = load_cfg(a[a.index("--config") + 1] if "--config" in a else None)
    outp = a[a.index("--out") + 1] if "--out" in a else None
    srcs = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--config", "--out"))]
    if not srcs: print(__doc__ or "사용: design_metrics.py <URL|HTML>… [--config] [--out]"); return 3
    res, err = run(srcs, cfg)
    if err: print(f"[design_metrics] 모름 — {err}"); return 3
    code, rows = report(res, cfg)
    if outp: json.dump({"screens": [{"src": s, **m} for s, m in res], "judge": rows}, open(outp, "w", encoding="utf-8"),
                       ensure_ascii=False, indent=1)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
