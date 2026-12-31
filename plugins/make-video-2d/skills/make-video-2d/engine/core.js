/* make-video-2d 엔진 — 장면을 세우고 시각 t 로 되감는다.
 *
 * ★ 장면 종류는 범용 열 가지다(SCENES). 업종·주제에 묶인 장면을 여기 넣지 않는다 —
 *   «전·후» 는 compare, «작품 모음» 은 grid, «강점 셋» 은 list 로 표현한다.
 * ★ 고지(notices)는 설정으로 끌 수 없다 — project.json 에 적힌 고지는 지정 장면이 보이는 동안 반드시 켠다.
 *   지정 장면이 하나도 없으면 멈춘다(조용히 빠지지 않게).
 * ★ 숫자 올라감·실사 클립처럼 CSS 로 못 하는 움직임은 Stage.onSeek 로 시각마다 그린다(되감아도 같은 그림).
 */
(() => {
  const $ = (tag, cls, html) => { const el = document.createElement(tag); if (cls) el.className = cls; if (html != null) el.innerHTML = html; return el; };
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const br = (s) => esc(s).replace(/\n/g, '<br>');
  const later = (el, d) => { el.style.setProperty('--d', `${d}s`); return el; };

  let seed = 20261017;
  const rnd = () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const between = (a, b) => a + (b - a) * rnd();

  const STAR = 'M12 0C13 8 16 11 24 12C16 13 13 16 12 24C11 16 8 13 0 12C8 11 11 8 12 0Z';
  const HEART = 'M12 21s-7.5-4.6-9.5-9.2C1 8.2 3.3 4.5 7 4.5c2 0 3.6 1.1 5 3 1.4-1.9 3-3 5-3 3.7 0 6 3.7 4.5 7.3C19.5 16.4 12 21 12 21z';
  const ICONS = {
    pin: '<path fill="currentColor" d="M12 2C8 2 5 5 5 9c0 5 7 13 7 13s7-8 7-13c0-4-3-7-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"/>',
    subway: '<path fill="currentColor" d="M7 2h10a3 3 0 0 1 3 3v10a3 3 0 0 1-2.2 2.9L20 21h-2.6l-2-3H8.6l-2 3H4l2.2-3.1A3 3 0 0 1 4 15V5a3 3 0 0 1 3-3z"/><rect x="6.5" y="5" width="11" height="5.5" rx="1.2" fill="#fff"/>',
    parking: '<rect x="2" y="2" width="20" height="20" rx="5" fill="currentColor"/><path fill="#fff" d="M9 6h4.2a4 4 0 0 1 0 8H11.4v4H9zm2.4 2.2v3.6h1.8a1.8 1.8 0 0 0 0-3.6z"/>',
    phone: '<path fill="currentColor" d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/>',
    dm: '<path fill="currentColor" d="M2.5 11.2 20.6 3.4c.8-.3 1.5.4 1.2 1.2l-7.8 18.1c-.3.8-1.4.8-1.7 0l-2.4-6.4-6.4-2.4c-.8-.3-.8-1.4 0-1.7zm7.9 3.4 1.7 4.5 5.3-12.3-7 7.8z"/>',
    web: '<path fill="currentColor" d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm6.9 6h-3a15.7 15.7 0 0 0-1.4-3.6A8 8 0 0 1 18.9 8zM12 4c.8 1.2 1.5 2.5 1.9 4h-3.8c.4-1.5 1.1-2.8 1.9-4zM4.3 14a8 8 0 0 1 0-4h3.4a16 16 0 0 0 0 4zm.8 2h3a15.7 15.7 0 0 0 1.4 3.6A8 8 0 0 1 5.1 16zm3-8h-3a8 8 0 0 1 4.4-3.6C8.9 5.5 8.4 6.7 8.1 8zM12 20c-.8-1.2-1.5-2.5-1.9-4h3.8c-.4 1.5-1.1 2.8-1.9 4zm2.3-6H9.7a14.6 14.6 0 0 1 0-4h4.6a14.6 14.6 0 0 1 0 4zm.2 5.6c.6-1.1 1.1-2.3 1.4-3.6h3a8 8 0 0 1-4.4 3.6zm1.8-5.6a16 16 0 0 0 0-4h3.4a8 8 0 0 1 0 4z"/>',
    clock: '<path fill="currentColor" d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 10.4 3.5 2.1-.8 1.3L11 13V7h2z"/>',
    mail: '<path fill="currentColor" d="M3 5h18a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zm9 7.6L4 7.3V17h16V7.3zM5.3 7 12 11.4 18.7 7z"/>',
    heart: `<path fill="currentColor" d="${HEART}"/>`,
    sparkle: `<path fill="currentColor" d="${STAR}"/>`,
  };
  // 연락 줄 — contact 끝화면과 QR 끝화면이 같은 부품을 쓴다
  const contactRows = (lines) => (lines ?? []).map((row) => (row === '---' ? '<hr>' : `<div class="row ${row.size ?? 'mid'}">${row.icon ? icon(row.icon) : ''}<span>${br(row.text)}</span></div>`)).join('');
  const icon = (name, cls = 'ico', color = 'var(--accent)') => `<svg class="${cls}" viewBox="0 0 24 24" style="color:${color}">${ICONS[name] ?? ''}</svg>`;

  /* ── 시각 훅 ─────────────────────────────── */
  const hooks = [];
  const onSeek = (fn) => hooks.push(fn);

  /* ── 부품 ─────────────────────────────────── */
  const logo = (src, width = 56, d = 0) => {
    const w = later($('div', 'logo pop'), d);
    w.style.setProperty('--lw', `${width}vmin`);
    const img = $('img'); img.src = src;
    const shine = later($('div', 'shine'), d);
    shine.style.webkitMaskImage = shine.style.maskImage = `url("${src}")`;
    w.append(img, shine);
    return w;
  };
  const text = (cls, s, d, anim = 'rise') => (s ? later($('div', `${cls} ${anim}`, br(s)), d) : null);
  const add = (el, ...kids) => { for (const k of kids) if (k) el.append(k); return el; };
  /** 사진 칸 — 초점(focus.x·y 비율)을 중심으로 천천히 다가간다(켄 번스) */
  const media = (src, sc, cls = '') => {
    const m = $('div', `media ${sc.fit === 'contain' ? 'fit-contain' : ''} ${cls}`);
    const f = sc.focus ?? {};
    m.style.setProperty('--fx', `${(f.x ?? 0.5) * 100}%`);
    m.style.setProperty('--fy', `${(f.y ?? 0.5) * 100}%`);
    m.style.setProperty('--z0', f.from ?? 1);
    m.style.setProperty('--z1', f.zoom ?? 1.1);
    if (src) {
      const l = $('div', 'layer');
      l.style.backgroundImage = `url("${src}")`;
      l.style.backgroundPosition = `${(f.x ?? 0.5) * 100}% ${(f.y ?? 0.5) * 100}%`;
      m.append(l);
    }
    return m;
  };
  // *별표* 로 감싼 낱말은 강조(em) — E13 두 색 강조가 색을 준다. 다른 자막에서는 그냥 글자다
  const emph = (s) => br(s).replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
  const caption = (el, sc) => {
    if (!sc.caption) return;
    const at = sc.captionAt ?? 0.8, body = document.body.classList, raw = String(sc.caption);
    if (body.contains('cap-chars')) {   // E16 타자기 — 글자 하나씩
      const span = $('span'); let k = 0;
      for (const ch of raw) { if (ch === '\n') { span.append($('br')); continue; } span.append(later($('span', 'ch', esc(ch)), at + 0.045 * k++)); }
      const c = $('div', 'caption'); c.append(span); el.append(c); return;
    }
    if (body.contains('cap-lines')) {   // E17 줄마다 밀려 올라옴
      const span = $('span'); raw.split('\n').forEach((ln, i) => span.append(later($('span', 'ln', emph(ln)), at + 0.35 * i)));
      const c = $('div', 'caption'); c.append(span); el.append(c); return;
    }
    if (body.contains('cap-chunks')) {   // E24 한 덩어리씩 — 낱말 2~4개가 한 자리에서 0.6~0.9초씩(2026 자막 흐름)
      const words = raw.replace(/\n/g, ' ').split(/\s+/).filter(Boolean), chunks = [];
      for (let i = 0; i < words.length;) { const left = words.length - i, n = left <= 4 ? left : 3; chunks.push(words.slice(i, i + n).join(' ')); i += n; }
      const avail = Math.max(1.2, (sc.dur ?? 3) - at - 0.3), each = Math.min(0.9, Math.max(0.6, avail / Math.max(chunks.length, 1)));
      const span = $('span');
      chunks.forEach((t, i) => { const e = $('span', 'ck', esc(t)); e.style.setProperty('--d', `${(at + i * each).toFixed(2)}s`);
        e.style.setProperty('--len', `${(i === chunks.length - 1 ? Math.max(each, (sc.dur ?? 3) - at - i * each - 0.2) : each).toFixed(2)}s`); span.append(e); });
      const c = $('div', 'caption'); c.append(span); el.append(c); return;
    }
    if (body.contains('cap-words')) {   // E7 — 낱말마다 늦춰 하나씩
      const words = String(sc.caption).split(/(\s+|\n)/).filter((w) => w.trim() || w === '\n');
      const span = $('span'); let k = 0;
      for (const w of words) { if (w === '\n') { span.append($('br')); continue; } span.append(later($('span', 'wd', esc(w)), at + 0.18 * k++)); }
      const c = $('div', 'caption'); c.append(span); el.append(c); return;
    }
    el.append(later($('div', 'caption rise', `<span>${emph(sc.caption)}</span>`), at));
  };
  /** 머리글 묶음(kicker·head·sub) — 장면 대부분이 쓴다 */
  // 줄을 직접 나눈 머리글(\n)은 가장 긴 줄이 한 줄에 들어가게 글자를 줄인다 — 나눈 줄이 다시 꺾이면 뜻 단위가 깨진다(2026-11-27)
  // keep — 영상 안 가리면 안 되는 자리([x0,y0,x1,y1] 0~1, 여럿이면 목록) · 화면 글·자막을 그 위·아래 빈 띠(폰 안전 영역 17%~81% 안) 중 넓은 쪽에 모은다(2026-12-03 사용자: 제품 화면에서 글씨가 제품을 가림)
  // .keep 상자는 render 가 가독성 검사에서 «덮음»을 잴 때 쓴다
  const keepZone = (el, keep) => {
    const bs = Array.isArray(keep[0]) ? keep : [keep];
    for (const b of bs) { const k = $('div', 'keep'); Object.assign(k.style, { left: `${b[0] * 100}%`, top: `${b[1] * 100}%`, width: `${(b[2] - b[0]) * 100}%`, height: `${(b[3] - b[1]) * 100}%` }); el.append(k); }
    const y0 = Math.min(...bs.map((b) => b[1])), y1 = Math.max(...bs.map((b) => b[3]));
    const top = [0.17, y0 - 0.01], bot = [y1 + 0.01, 0.81];   // render 배치 검사의 안전 띠(위 16%·아래 82%) 안
    let [a, z] = top[1] - top[0] >= bot[1] - bot[0] ? top : bot;
    // 좁은 위 띠(20% 미만)는 render 검사 한계(위 16%)까지 넓힌다 — 머리글 + 자막이 읽힘 하한(2.2%)으로 들어가게(2026-12-08 ExampleC 안전 ⑥)
    if (z - a < 0.2 && a === top[0]) { a = 0.16; }
    const box = $('div', `kz${z - a < 0.2 ? ' tight' : ''}`); box.style.top = `${a * 100}vh`; box.style.height = `${Math.max(0, z - a) * 100}vh`; el.append(box);
    return box;
  };
  const heading = (sc, d = 0.1) => { const h = text(`head${sc.big ? ' big' : ''}`, sc.head, d + 0.2, 'pop');
    if (h && /\n/.test(String(sc.head))) h.style.fontSize = `min(calc(10.5 * var(--u)), ${(80 / Math.max(...String(sc.head).split('\n').map((x) => x.length), 1)).toFixed(2)}vw)`;
    return [text('kicker', sc.kicker, d), h, text('sub', sc.sub, d + 0.5)]; };

  /* ── 장면 열 가지 ─────────────────────────── */
  const SCENES = {
    title(cfg, sc, el) {
      if (sc.logo !== false && cfg.brand.logo) el.append(logo(cfg.brand.logo, sc.logoSize ?? 56, 0));
      if (sc.latin) el.append(text('latin', sc.latin, 0.4, 'pop'));
      add(el, ...heading(sc, 0.8));
      if (sc.chip) el.append(later($('div', 'pop', `<span class="chip">${br(sc.chip)}</span>`), 1.5));
    },
    kinetic(cfg, sc, el) {
      const box = $('div', 'kinetic');
      const words = sc.words ?? [];
      const step = sc.step ?? Math.min(0.55, (sc.dur - 1.4) / Math.max(words.length, 1));
      words.forEach((w, i) => {
        const hl = typeof w === 'object' && w.hl;
        const t = typeof w === 'object' ? w.text : w;
        const el = later($('div', `w${hl ? ' hl' : ''}`, br(t)), 0.2 + i * step);
        // 긴 낱말은 화면 폭에 맞춰 글자를 줄인다 — 낱말 가운데서 끊지 않는다
        const len = Math.max(...String(t).split('\n').map((x) => x.length));
        el.style.fontSize = `min(calc(15 * var(--u)), ${Math.floor(74 / Math.max(len, 1))}vw)`;
        box.append(el);
      });
      el.append(box);
      caption(el, sc);
    },
    image(cfg, sc, el) {
      // full — 그림을 화면에 꽉 채운다(2026-11-09 exampled 사용자 결정). 잘라 내지 않는다(contain)·확대 움직임 없음(z 1→1).
      // 그림이 화면과 같은 비율(9:16)이면 빈틈 없이 꽉 차고, 비율이 달라도 잘리지 않고 남는 칸만 배경이 보인다
      if (sc.full) {
        const m = media(sc.src, { ...sc, fit: 'contain', focus: { ...(sc.focus ?? {}), from: 1, zoom: 1 } }, 'clip full');
        el.append(m); el.style.padding = '0';
        if (sc.head || sc.kicker) { const box = $('div', 'side'); add(box, ...heading(sc, 0.1)); el.append(box); }
        caption(el, sc);
        return;
      }
      el.classList.add('split');
      const side = $('div', 'side');
      add(side, ...heading(sc, 0.1));
      const m = media(sc.src, sc, 'soft');
      // aspect(가로/세로) — 넓은 그림(문서 일부·표)은 틀을 그림 비율에 맞춘다. 세로 틀에 넣으면 작게 떠서 빈칸이 남았다(2026-10-18 실측)
      if (sc.aspect) { m.style.setProperty('--mw', '86vw'); m.style.setProperty('--mh', `calc(86vw / ${Number(sc.aspect)})`); }
      el.append(side, later(m, 0));
      caption(el, sc);
    },
    compare(cfg, sc, el) {
      el.classList.add('split');
      const side = $('div', 'side');
      add(side, ...heading(sc, 0.1));
      const m = media(sc.before, sc);
      if (sc.split != null) m.style.setProperty('--split', `${sc.split * 100}%`);   // 경계선 자리(0~1 · 기본 가운데)
      const a = $('div', 'layer after');
      a.style.backgroundImage = `url("${sc.after}")`;
      const f = sc.focus ?? {};
      a.style.backgroundPosition = `${(f.x ?? 0.5) * 100}% ${(f.y ?? 0.5) * 100}%`;
      later(a, sc.revealAt ?? 0.8);
      const edge = later($('div', 'edge'), sc.revealAt ?? 0.8);
      const [lb, la] = sc.labels ?? ['Before', 'After'];
      m.append(a, edge, $('div', 'tag l', esc(lb)), later($('div', 'tag r rise', esc(la)), (sc.revealAt ?? 0.8) + 1.2));
      el.append(side, m);
      caption(el, sc);
    },
    grid(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      const g = $('div', 'grid');
      const items = sc.items ?? [];
      const cols = sc.cols ?? (cfg.ratio === 'landscape' ? Math.min(items.length, 4) : items.length > 4 ? 3 : 2);
      g.style.setProperty('--cols', cols);
      g.style.setProperty('--tile-ratio', sc.tileRatio ?? 1);
      items.forEach((it, i) => {
        const t = later($('div', 'tile pop'), 0.5 + i * 0.22);
        const img = $('div', 'img');
        img.style.backgroundImage = `url("${it.src}")`;
        if (it.focus) img.style.backgroundPosition = `${it.focus.x * 100}% ${it.focus.y * 100}%`;
        t.append(img);
        if (it.label) t.append($('div', 'label', br(it.label)));
        g.append(t);
      });
      el.append(g);
      caption(el, sc);
    },
    list(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      const l = $('div', 'list');
      (sc.items ?? []).forEach((it, i) => {
        const row = later($('div', 'item rise'), 0.7 + i * (sc.step ?? 0.45));
        row.innerHTML = `<span class="no">${sc.marks?.[i] ?? i + 1}</span><span class="tx">${br(typeof it === 'object' ? it.text : it)}</span>`;
        l.append(row);
      });
      el.append(l);
      caption(el, sc);
    },
    stat(cfg, sc, el) {
      if (sc.kicker) el.append(text('kicker', sc.kicker, 0.1));
      const n = later($('div', 'stat pop'), 0.3);
      const num = $('span'); const suf = $('small', null, esc(sc.suffix ?? ''));
      n.append(document.createTextNode(sc.prefix ?? ''), num, suf);
      el.append(n);
      add(el, text('head', sc.head, 1.2, 'pop'), text('sub', sc.sub, 1.5));
      const from = sc.from ?? 0, to = Number(sc.value ?? 0), a = sc.start + 0.4, b = a + (sc.countFor ?? 1.6);
      const fmt = (v) => Math.round(v).toLocaleString('ko-KR');
      onSeek((t) => {
        const k = Math.min(1, Math.max(0, (t - a) / (b - a)));
        num.textContent = fmt(from + (to - from) * (1 - Math.pow(1 - k, 3)));
      });
      caption(el, sc);
    },
    quote(cfg, sc, el) {
      add(el, text('quote', sc.text, 0.2, 'soft'), text('by', sc.by, 1.2));
      caption(el, sc);
    },
    clip(cfg, sc, el) {
      const m = media(null, { fit: sc.fit === 'contain' ? 'contain' : 'cover' }, `clip${sc.full !== false ? ' full' : ''}`);   // fit contain — 영상도 잘라 내지 않는다(2026-11-09)
      const img = $('img', 'frame');
      m.append(img);
      el.append(m);
      if (sc.full !== false) el.style.padding = '0';
      const host = sc.keep?.length ? keepZone(el, sc.keep) : el;
      if (sc.head || sc.kicker) { const box = $('div', 'side'); add(box, ...heading(sc, 0.3)); host.append(box); }
      // 시각 자막(captions: [{from,to,text}]) — 샷 대본의 자막을 그 시각에만 띄운다(2026-11-08 표준 v2 「자막 시각」). 있으면 장면 내내 뜨는 caption 은 안 그린다
      if (sc.captions?.length && !sc.subs?.length) sc.subs = sc.captions.map((c) => ({ from: c.from, to: c.to, text: c.text }));
      if (!sc.captions?.length) caption(host, sc);
      const f = sc.frames;   // { base, count, fps, pos? } — lib.mjs 가 미리 뽑아 둔 낱장(+ 피사체 위치 경로)
      // 말소리 자막(subs) — 시각마다 그 조각을 띄우고 지금 말하는 낱말에 색을 준다
      let subEl = null, subShown = -2;
      if (sc.subs?.length) { subEl = $('div', 'caption subs'); host.append(subEl); }
      let shown = -1;
      onSeek((t) => {
        const lt = t - sc.start;
        if (subEl) {
          const k = sc.subs.findIndex((c) => lt >= c.from && lt < c.to + 0.25);
          if (k !== subShown || k >= 0) {
            subShown = k;
            subEl.innerHTML = k < 0 ? '' : `<span>${sc.subs[k].words ? sc.subs[k].words.map((w) => `<b class="${lt >= w.from && lt < w.to ? 'on' : ''}">${esc(w.w)}</b>`).join('') : esc(sc.subs[k].text).replace(/\n/g, '<br>')}</span>`;
          }
        }
        const i = Math.min(f.count - 1, Math.max(0, Math.floor(lt * f.fps)));
        if (i === shown) return null;
        shown = i;
        if (f.pos) img.style.objectPosition = `${f.pos[i][0]}% ${f.pos[i][1]}%`;
        img.src = `${f.base}/${String(i + 1).padStart(5, '0')}.jpg`;
        return img.decode().catch(() => {});
      });
    },
    /** 둘로 나눈 화면 — 나란히 비교·두 가지 보여 주기 (dir: 'h' 옆으로 · 'v' 위아래) */
    split(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      const box = $('div', `splitbox ${sc.dir === 'v' ? 'v' : 'h'}`);
      for (const [i, side] of [sc.left, sc.right].entries()) {
        const m = later(media(side?.src, { focus: side?.focus }, 'rise'), 0.4 + i * 0.35);
        if (side?.label) m.append($('div', `tag ${i ? 'r' : 'l'}`, esc(side.label)));
        box.append(m);
      }
      el.append(box);
      caption(el, sc);
    },
    /** 사진 콜라주 — 기울어진 사진이 하나씩 쌓인다(최대 5장) */
    collage(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      const box = $('div', 'collage');
      const spots = [[-22, -12, -7], [20, -16, 6], [-16, 14, 5], [22, 12, -5], [0, 0, -2]];
      (sc.items ?? []).slice(0, 5).forEach((it, i) => {
        const p = later($('div', 'snap pop'), 0.4 + i * 0.35);
        const [x, y, r] = spots[i];
        p.style.setProperty('--x', `${x}%`); p.style.setProperty('--y', `${y}%`); p.style.setProperty('--r', `${r}deg`);
        const img = $('div', 'img'); img.style.backgroundImage = `url("${it.src}")`;
        if (it.focus) img.style.backgroundPosition = `${it.focus.x * 100}% ${it.focus.y * 100}%`;
        p.append(img);
        if (it.label) p.append($('div', 'label', br(it.label)));
        box.append(p);
      });
      el.append(box);
      caption(el, sc);
    },
    /** 막대 차트 — 값이 자라 오른다(근거 있는 숫자만) */
    chart(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      const bars = sc.bars ?? [], max = Math.max(...bars.map((b) => b.value), 1);
      const box = $('div', 'chart');
      bars.forEach((b, i) => {
        const row = later($('div', 'bar rise'), 0.5 + i * 0.25);
        row.innerHTML = `<span class="bl">${br(b.label)}</span><span class="track"><span class="fill${b.hl ? ' hl' : ''}" style="--w:${(b.value / max) * 100}%"></span></span><span class="bv">${esc(b.value.toLocaleString('ko-KR'))}${esc(sc.unit ?? '')}</span>`;
        later(row.querySelector('.fill'), 0.7 + i * 0.25);
        box.append(row);
      });
      el.append(box);
      caption(el, sc);
    },
    /** 기기 화면 — 앱·웹 캡처를 폰(또는 노트북) 틀에 넣고, 길면 천천히 내려 보인다 */
    screen(cfg, sc, el) {
      el.classList.add('split');
      const side = $('div', 'side');
      add(side, ...heading(sc, 0.1));
      const dev = later($('div', `device ${sc.device === 'laptop' ? 'laptop' : 'phone'} rise`), 0);
      // 멈춘 화면(scroll:false)은 캡처 비율대로 틀을 맞춘다 — 고정 틀에 넣으면 화면이 잘린다(2026-10-18 실측)
      if (sc.scroll === false) { dev.classList.add('fit'); const im = $('img', 'shotimg'); im.src = sc.src; dev.append(im); }
      else { const shot = $('div', 'shot scroll'); shot.style.backgroundImage = `url("${sc.src}")`; dev.append(shot); }
      el.append(side, dev);
      caption(el, sc);
    },
    /** 단계·시간 순서 — 점이 이어지며 한 칸씩 켜진다 */
    timeline(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      const box = $('div', 'tline');
      (sc.steps ?? []).forEach((st, i) => {
        const row = later($('div', 'step rise'), 0.6 + i * (sc.step ?? 0.5));
        row.innerHTML = `<span class="dot"></span><span class="when">${br(st.when ?? '')}</span><span class="tx">${br(st.text)}</span>`;
        box.append(row);
      });
      el.append(box);
      caption(el, sc);
    },
    /** 캐릭터 — 자세 그림을 번갈아 보이며 통통 움직인다(그림은 내가 준 것 또는 ai.mjs 의 캐릭터 시트 · 배경은 Vision 으로 지운다) */
    character(cfg, sc, el) {
      add(el, ...heading(sc, 0.1));
      if (sc.bg) { el.classList.add('has-bg'); el.style.backgroundImage = `url("${sc.bg}")`; }   // 배경 그림(cover) — 없으면 코드의 단색 배경 그대로(2026-11-08)
      const stage = later($('div', `char ${sc.side === 'left' ? 'left' : ''} pop`), 0.3);
      const img = $('img', 'pose'); img.src = sc.poses?.[0] ?? '';
      stage.append(img);
      if (sc.bubble) stage.append(later($('div', 'bubble pop', br(sc.bubble)), 0.9));
      el.append(stage);
      caption(el, sc);
      const n = sc.poses?.length ?? 0, swap = sc.swap ?? 0.7;
      let shown = -1;
      if (n > 1) onSeek((t) => {
        const k = Math.max(0, Math.floor((t - sc.start) / swap)) % n;
        if (k === shown) return null;
        shown = k; img.src = sc.poses[k];
        return img.decode().catch(() => {});
      });
    },
    outro(cfg, sc, el) {
      const b = cfg.brand, c = cfg.contact ?? {};
      const end = cfg.ending, S = cfg.strings ?? {};
      // 2026-10-19 — H6~H21. 연락 줄(c.lines)에서 전화·주소·시간을 찾아 크게 쓰고, 없는 것은 비워 둔다(지어내지 않는다)
      const endLogo = (w, d = 0) => { if (b.logo) el.append(logo(b.logo, w, d)); };
      const lines = (c.lines ?? []).filter((r) => r !== '---').map((r) => (typeof r === 'string' ? { text: r } : r)).filter((r) => r.text);
      const find = (re) => lines.find((r) => re.test(r.text))?.text;
      const ctaEl = (x, cls = 'cta pop') => $('div', cls, `${icon(x.icon ?? 'dm', '', 'currentColor')}${br(x.label ?? x.text)}`);
      const PHONE = /\d{2,4}-\d{3,4}-\d{4}/, TIME = /\d{1,2}:\d{2}/;
      const qrBox = (d, small) => { if (!c.qr?.img) return; const q = later($('div', `qr pop${small ? ' qr--sm' : ''}`), d); q.innerHTML = `<img src="${c.qr.img}" alt="">`; el.append(q); };
      switch (end) {
        case 'contactqr': { endLogo(26); const card = later($('div', 'card rise card--sm'), 0.5); card.innerHTML = contactRows(c.lines); if (card.innerHTML) el.append(card); qrBox(0.9, true); add(el, text('sub', c.qr?.label ?? c.link, 1.2)); return; }
        case 'logoqr': { endLogo(50); qrBox(0.6, true); add(el, text('sub', c.qr?.label ?? b.tagline, 1.0)); return; }
        case 'word': { endLogo(26); add(el, text('head big', sc.head ?? c.offer?.head ?? b.tagline, 0.4, 'pop'), text('sub', sc.sub, 1.0)); return; }
        case 'social': { endLogo(26); const box = later($('div', 'social'), 0.5); lines.forEach((r, i) => box.append(later($('div', 'row rise', `${icon(r.icon ?? (/^@/.test(r.text) ? 'heart' : 'dm'), 'ico')}<span>${br(r.text)}</span>`), 0.5 + i * 0.25))); el.append(box); return; }
        case 'phone': case 'address': { endLogo(24); const t = end === 'phone' ? (find(PHONE) ?? lines[0]?.text) : (lines.find((r) => !PHONE.test(r.text) && !TIME.test(r.text))?.text ?? lines[0]?.text);
          add(el, text('kicker', sc.kicker ?? sc.head, 0.3)); const big = later($('div', 'bigline pop'), 0.5); big.innerHTML = `${icon(end === 'phone' ? 'phone' : 'pin', '', 'currentColor')}<span>${br(t ?? '')}</span>`; el.append(big); add(el, text('sub', sc.sub ?? c.cta?.text, 1.1)); return; }
        case 'next': { endLogo(22); el.append(later($('div', 'next-kicker pop', esc(sc.kicker ?? S.next ?? 'Next')), 0.3)); add(el, text('head', sc.head ?? '', 0.6, 'pop'), text('sub', sc.sub ?? b.tagline, 1.1)); return; }
        case 'icons': { endLogo(24); add(el, text('head', sc.head ?? c.offer?.head, 0.3, 'pop')); const box = later($('div', 'icons3'), 0.6);
          const items = c.icons ?? [c.cta && { icon: c.cta.icon ?? 'dm', text: c.cta.text }, find(PHONE) && { icon: 'phone', text: find(PHONE) }, lines.find((r) => r.icon === 'pin')?.text && { icon: 'pin', text: lines.find((r) => r.icon === 'pin').text }].filter(Boolean);
          items.slice(0, 3).forEach((it, i) => box.append(later($('div', 'col pop', `${icon(it.icon, '', 'var(--accent)')}<span>${br(it.text)}</span>`), 0.6 + i * 0.2))); el.append(box); return; }
        case 'follow': { endLogo(30); const big = later($('div', 'bigline pop'), 0.4); big.innerHTML = `${icon('heart', '', 'currentColor')}<span>${br(sc.head ?? c.cta?.text ?? S.follow ?? 'Follow')}</span>`; el.append(big); add(el, text('sub', sc.sub ?? b.tagline, 1.0)); return; }
        case 'offer': { endLogo(24); if (c.offer) el.append(later($('div', 'offer pop', `<div class="head">${br(c.offer.head)}</div>${c.offer.sub ? `<div class="sub">${br(c.offer.sub)}</div>` : ''}`), 0.4)); else add(el, text('head', sc.head, 0.4, 'pop'));
          if (c.cta) el.append(later(ctaEl(c.cta), 1.0)); return; }
        case 'review': { endLogo(20); add(el, text('quote', sc.text ?? sc.head ?? c.review?.text, 0.3, 'soft'), text('by', sc.by ?? c.review?.by, 0.9)); if (c.cta) el.append(later(ctaEl(c.cta), 1.3)); return; }
        case 'name': { add(el, later($('div', 'name-huge pop', br(b.name ?? '')), 0.2), text('sub', sc.sub ?? b.tagline, 0.9)); endLogo(18, 1.2); return; }
        case 'tags': { endLogo(24); add(el, text('head', sc.head ?? '', 0.3, 'pop')); const box = later($('div', 'hashtags'), 0.5); (c.tags ?? []).forEach((t, i) => box.append(later($('span', 'hashtag pop', esc(/^#/.test(t) ? t : '#' + t)), 0.5 + i * 0.12))); el.append(box); return; }
        case 'checklist': { endLogo(22); add(el, text('head', sc.head ?? '', 0.3, 'pop')); const box = later($('div', 'checks'), 0.5); lines.slice(0, 4).forEach((r, i) => box.append(later($('div', 'row rise', `<span class="box">✓</span><span>${br(r.text)}</span>`), 0.5 + i * 0.3))); el.append(box); return; }
        case 'two': { endLogo(24); add(el, text('head', sc.head ?? c.offer?.head, 0.3, 'pop')); const box = later($('div', 'two'), 0.8); if (c.cta) box.append(ctaEl(c.cta)); if (c.cta2) box.append(later(ctaEl(c.cta2, 'cta alt pop'), 0.15)); el.append(box); return; }
        case 'hours': { endLogo(22); add(el, text('head', sc.head ?? b.name, 0.3, 'pop')); const box = later($('div', 'social'), 0.6);
          lines.slice(0, 3).forEach((r, i) => box.append(later($('div', 'row rise', `${icon(r.icon ?? (TIME.test(r.text) ? 'clock' : 'pin'), 'ico')}<span>${br(r.text)}</span>`), 0.6 + i * 0.25))); el.append(box); return; }
      }
      if (end === 'cta') {
        if (b.logo) el.append(logo(b.logo, 34, 0));
        add(el, text('head big', sc.head ?? c.offer?.head, 0.4, 'pop'));   // ⚠️ cta 문구를 머리글로 쓰지 않는다 — 버튼과 같은 말이 두 번 뜬다
        if (c.cta) el.append(later($('div', 'cta pop', `${icon(c.cta.icon ?? 'dm', '', 'currentColor')}${br(c.cta.label ?? c.cta.text)}`), 1.0));
        add(el, text('sub', sc.sub, 1.4));
        return;
      }
      if (end === 'qr') {   // H5 — 찍으면 바로 연결. contact.qr.name 이면 이름을, contact.qr.lines 면 연락 줄(전화·메일)을 함께(2026-10-18)
        const full = !!(c.qr?.lines && c.lines?.length);
        if (b.logo) el.append(logo(b.logo, full ? 22 : 30, 0));
        if (c.qr?.name && b.name) add(el, text('brand-name', b.name, 0.2, 'pop'));
        add(el, text('head', sc.head ?? c.qr?.head ?? '', 0.4, 'pop'));
        if (c.qr?.img) { const q = later($('div', `qr pop${full ? ' qr--sm' : ''}`), 0.8); q.innerHTML = `<img src="${c.qr.img}" alt="">`; el.append(q); }
        add(el, text('sub', c.qr?.label ?? c.cta?.text, 1.2));
        if (full) { const card = later($('div', 'card rise card--sm'), 1.5); card.innerHTML = contactRows(c.lines); el.append(card); }
        return;
      }
      if (end === 'logo') {
        if (b.logo) el.append(logo(b.logo, 64, 0));
        add(el, text('brand-name', b.name && !b.logo ? b.name : null, 0.4, 'pop'), text('sub', sc.sub ?? b.tagline, 0.9));
        return;
      }
      // contact — 로고 · 혜택 · 정보 카드 · 연락 유도
      if (b.logo) el.append(logo(b.logo, c.offer ? 40 : 52, 0));
      if (c.offer) add(el, later($('div', 'offer pop', `<div class="head">${br(c.offer.head)}</div>${c.offer.sub ? `<div class="sub">${br(c.offer.sub)}</div>` : ''}`), 0.5));
      const card = later($('div', 'card rise'), 0.9);
      let html = contactRows(c.lines);
      if (c.cta) html += `<div class="cta">${icon(c.cta.icon ?? 'dm', '', 'currentColor')}${br(c.cta.text)}</div>`;
      card.innerHTML = html;
      if (html) el.append(card);
    },
  };

  /* ── 바탕·장식(G) ─────────────────────────── */
  function decoSparkle(W, H, { back: withBack = true, front: withFront = true, frame: withFrame = true, cls = '', count = 46 } = {}) {
    const back = document.getElementById('deco-back'), front = document.getElementById('deco-front');
    if (withBack) for (let i = 0; i < 7; i++) {
      const s = between(17, 39);
      const b = $('div', `bokeh ${cls}`);
      Object.assign(b.style, { width: `${s}vmin`, height: `${s}vmin`, left: `${between(-10, 90)}vw`, top: `${between(0, 92)}vh`, animationDelay: `${-between(0, 9)}s`, animationDuration: `${between(7, 12)}s` });
      back.append(b);
    }
    if (withFront) for (let i = 0; i < count; i++) {
      // 눈·별·꽃잎은 같은 입자에 모양만 다르다(G18~G20)
      const s = cls === 'snow' ? between(0.9, 2.2) : cls === 'star' ? between(1.2, 2) : cls === 'petal' ? between(1.6, 2.6) : between(0.5, 1.4);
      const d = $('div', `dust ${cls}`);
      Object.assign(d.style, { width: `${s}vmin`, height: `${cls === 'petal' ? s * 0.65 : s}vmin`, left: `${between(0, 100)}vw`, animationDuration: `${between(7, 14)}s`, animationDelay: `${-between(0, 14)}s` });
      d.style.setProperty('--dx', `${between(-8, 8)}vmin`);
      front.append(d);
    }
    if (!withFrame) return;
    const u = Math.min(W, H) / 100, o = 2.4 * u, r = 6 * u;
    const svg = document.getElementById('frame');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    let html = `<defs><linearGradient id="rg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="var(--line-1)"/><stop offset=".25" stop-color="var(--accent-soft)"/><stop offset=".5" stop-color="var(--line-2)"/><stop offset=".75" stop-color="var(--accent-2)"/><stop offset="1" stop-color="var(--line-1)"/></linearGradient>
      <linearGradient id="hg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--accent-soft)"/><stop offset="1" stop-color="var(--accent)"/></linearGradient>
      <filter id="glow"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
      <rect x="${o}" y="${o}" width="${W - 2 * o}" height="${H - 2 * o}" rx="${r}" fill="none" stroke="url(#rg)" stroke-width="${u}"/>
      <rect x="${o + 2 * u}" y="${o + 2 * u}" width="${W - 2 * o - 4 * u}" height="${H - 2 * o - 4 * u}" rx="${r * 0.7}" fill="none" stroke="#fff" stroke-width="${0.85 * u}" stroke-linecap="round" stroke-dasharray="0 ${2.2 * u}" opacity=".95"/>`;
    for (const delay of [0, -2.25]) html += `<rect class="glint" style="animation-delay:${delay}s" x="${o}" y="${o}" width="${W - 2 * o}" height="${H - 2 * o}" rx="${r}" fill="none" pathLength="1000" stroke="#fff" stroke-width="${1.1 * u}" stroke-linecap="round" stroke-dasharray="70 930" filter="url(#glow)"/>`;
    const hs = 0.3 * u;
    for (const [x, y] of [[o, o], [W - o, o], [o, H - o], [W - o, H - o]]) html += `<g transform="translate(${x - 12 * hs} ${y - 11 * hs}) scale(${hs})"><path class="beat" d="${HEART}" fill="url(#hg)" stroke="#fff" stroke-width="1.2"/></g>`;
    const per = 2 * (W + H - 4 * o), n = 40;
    for (let i = 0; i < n; i++) {
      let p = ((i + between(-0.3, 0.3)) / n) * per, x, y;
      const w = W - 2 * o, h = H - 2 * o;
      if (p < w) { x = o + p; y = o; } else if ((p -= w) < h) { x = W - o; y = o + p; } else if ((p -= h) < w) { x = W - o - p; y = H - o; } else { p -= w; x = o; y = H - o - p; }
      const s = between(0.12, 0.26) * u;
      html += `<g transform="translate(${x - 12 * s} ${y - 12 * s}) scale(${s})"><path class="twinkle" d="${STAR}" fill="${rnd() < 0.55 ? '#fff' : 'var(--line-1)'}" filter="url(#glow)" style="animation-delay:${-between(0, 1.8)}s;animation-duration:${between(1.4, 2.4)}s"/></g>`;
    }
    svg.innerHTML = html;
  }
  function decoLines(W, H) {
    document.getElementById('bg').append($('div', 'sheen'));
    const u = Math.min(W, H) / 100, o = 4 * u, i = 5.4 * u, k = 6.5 * u;
    const svg = document.getElementById('frame');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const corner = (x, y, sx, sy) => `<path d="M ${x} ${y + sy * k} L ${x} ${y} L ${x + sx * k} ${y}" fill="none" stroke="var(--line-2)" stroke-width="${0.28 * u}"/><circle cx="${x + sx * 1.3 * u}" cy="${y + sy * 1.3 * u}" r="${0.37 * u}" fill="var(--line-2)"/>`;
    const c = 1.3 * u;
    svg.innerHTML = `<rect class="draw-line" x="${o}" y="${o}" width="${W - 2 * o}" height="${H - 2 * o}" fill="none" stroke="var(--line-2)" stroke-width="${0.15 * u}" pathLength="1000"/>
      <rect x="${i}" y="${i}" width="${W - 2 * i}" height="${H - 2 * i}" fill="none" stroke="var(--line-1)" stroke-width="${0.1 * u}" opacity=".8"/>
      ${corner(o - c, o - c, 1, 1)}${corner(W - o + c, o - c, -1, 1)}${corner(o - c, H - o + c, 1, -1)}${corner(W - o + c, H - o + c, -1, -1)}`;
  }
  function decoGrain() {
    const f = document.getElementById('deco-front');
    f.append($('div', 'grain'), $('div', 'vignette'));
  }

  const span = (el, a, b) => { el.classList.add('on-off'); el.style.setProperty('--a', `${a}s`); el.style.setProperty('--b', `${b}s`); };

  window.Stage = { $, br, esc, later, icon, logo, media, caption, heading, onSeek, SCENES };

  window.buildStage = async (cfg) => {
    const W = innerWidth, H = innerHeight;
    cfg.ratio = W > H * 1.1 ? 'landscape' : H > W * 1.1 ? 'portrait' : 'square';
    document.body.className = [`ratio-${cfg.ratio}`, `look-${cfg.look}`, `font-${cfg.font}`, `cap-${cfg.caption}`, `tr-${cfg.transition}`, `deco-${cfg.deco}`, `end-${cfg.ending}`, `frame-${cfg.frame ?? 'card'}`, `lang-${cfg.lang ?? 'Kor'}`, cfg.safe ? 'safe-ui' : '', cfg.safeMargins ? 'safe-strict' : '', cfg.noticePos === 'bottom' ? 'notice-bottom' : '', cfg.noticePos === 'corner' ? 'notice-corner' : '', cfg.legible ? 'legible' : ''].join(' ');
    for (const [k, v] of Object.entries(cfg.tokens ?? {})) document.documentElement.style.setProperty(`--${k}`, v);
    if (cfg.deco === 'sparkle') decoSparkle(W, H);
    else if (cfg.deco === 'bokeh') decoSparkle(W, H, { front: false, frame: false });
    else if (cfg.deco === 'dust') decoSparkle(W, H, { back: false, frame: false });
    else if (cfg.deco === 'lines') decoLines(W, H);
    else if (cfg.deco === 'grain') decoGrain();
    // 2026-10-19 — G7~G24. 무늬(.pat)는 CSS 가, 입자는 decoSparkle 이 종류별로 그린다
    else if (cfg.deco === 'tape') { const f = document.getElementById('deco-front'); for (const c of ['tl', 'tr', 'bl', 'br']) f.append($('div', `tape ${c}`)); }
    else if (cfg.deco === 'stars') decoSparkle(W, H, { back: false, frame: false, cls: 'star', count: 30 });
    else if (cfg.deco === 'snow') decoSparkle(W, H, { back: false, frame: false, cls: 'snow', count: 70 });
    else if (cfg.deco === 'petals') decoSparkle(W, H, { back: false, frame: false, cls: 'petal', count: 34 });
    else if (cfg.deco === 'fog') decoSparkle(W, H, { front: false, frame: false, cls: 'fog' });
    else if (['grid', 'dots', 'stripes', 'leak', 'scan', 'paper', 'waves', 'neonframe', 'round', 'vignette', 'check', 'band', 'letterbox'].includes(cfg.deco))
      document.getElementById(['scan', 'neonframe', 'round', 'vignette', 'letterbox', 'leak'].includes(cfg.deco) ? 'deco-front' : 'deco-back').append($('div', `pat pat-${cfg.deco}`));

    const root = document.getElementById('scenes');
    for (const sc of cfg.timeline) {
      const make = SCENES[sc.type];
      if (!make) throw new Error(`장면 종류가 없다: ${sc.type} — ${Object.keys(SCENES).join('·')} 중에서 고른다`);
      const el = $('section', `scene scene-${sc.type}`);
      if (sc.tr && /^[a-zA-Z0-9]+$/.test(sc.tr)) el.classList.add(`tr-${sc.tr}`);   // 장면마다 전환(2026-11-26 사용자: 대본이 장면별 전환을 정한다) — 없으면 영상 전체 전환
      if (sc.start <= 0.01) el.classList.add('scene-open');   // 첫 화면은 0초부터 꽉 차게 — 검정에서 밝아지면 첫 3초를 잃는다(2026-12-03 사용자: 첫 3초 기준 예외 없음)
      el.style.setProperty('--s', `${sc.start}s`);
      el.style.setProperty('--e', `${sc.start + sc.dur}s`);
      el.style.setProperty('--kb', `${sc.dur}s`);
      make(cfg, sc, el);
      // 글씨 카드·꼬리표 색 — 프로젝트가 장면마다 정한다(2026-11-09 exampled 사용자 결정: 주제별 색). 없으면 엔진 기본색
      if (sc.cardBg) el.style.setProperty('--card-bg', sc.cardBg);
      if (sc.cardInk) el.style.setProperty('--card-ink', sc.cardInk);
      if (sc.tag?.bg) el.style.setProperty('--tag-bg', sc.tag.bg);
      if (sc.tag?.ink) el.style.setProperty('--tag-ink', sc.tag.ink);
      // 주제 머리 — 장면 위에 «N편 · 주제»를 박는다(시리즈·여러 편의 첫 장면 · 2026-10-18 사용자 지시 「주제가 첫 페이지에 명확히」)
      if (sc.tag) { const row = $('div', 'scene-tag-row'); row.append(later($('div', 'scene-tag pop', `${sc.tag.n ? `<span class="n">${esc(sc.tag.n)}</span>` : ''}<span class="t">${br(sc.tag.text)}</span>`), 0)); el.append(row); }
      root.append(el);
    }
    const first = cfg.timeline[0], last = cfg.timeline.at(-1);
    // 작은 로고 — 큰 로고가 없는 장면 동안만
    const badge = document.getElementById('badge');
    if (cfg.badge && cfg.brand.logoMono && cfg.timeline.length > 2) {
      badge.querySelector('img').src = cfg.brand.logoMono;
      if (cfg.badgeTextOnly) {
        // 캐릭터·사진으로 꽉 찬 장면(빈 공간이 적은 장면)에는 로고를 띄우지 않는다 — 글 장면이 이어지는 구간마다 켠다(2026-11-09 exampled 사용자 결정)
        const busy = (s) => s.full || ['image', 'clip', 'grid', 'compare', 'collage', 'split', 'screen', 'character', 'outro'].includes(s.type);
        const runs = [];
        cfg.timeline.forEach((s, i) => { if (i === 0 || busy(s)) return; const r = runs.at(-1);
          if (r && r.i === i - 1) { r.b = s.start + s.dur; r.i = i; } else runs.push({ a: s.start, b: s.start + s.dur, i }); });
        runs.forEach((r, k) => { const el = k === 0 ? badge : badge.cloneNode(true); if (k) badge.after(el); span(el, r.a + (k || r.i > 1 ? 0.3 : 0), r.b - 0.3); });
      } else span(badge, cfg.timeline[1].start, (last.type === 'outro' ? last.start : last.start + last.dur) - 0.3);
    }
    // ⚠️ 고지 — 지정 장면이 보이는 동안 반드시 켠다. 지정 장면이 없으면 멈춘다.
    const box = document.getElementById('notices');
    const spans = [], all = [];
    for (const n of cfg.notices ?? []) {
      const on = cfg.timeline.filter((s) => (n.scenes ?? ['*']).includes('*') || n.scenes.includes(s.type) || (s.id && n.scenes.includes(s.id)));
      if (!on.length) throw new Error(`고지를 띄울 장면이 없다: 「${n.text}」 (scenes: ${n.scenes})`);
      // 이어진 장면끼리만 한 덩어리 — 처음~끝을 한 줄로 켜면 사이의 글 장면에도 고지가 떴다(2026-10-18 실측)
      const runs = [];
      for (const s of on) { const last = runs.at(-1), i = cfg.timeline.indexOf(s);
        if (last && last.i === i - 1) { last.b = s.start + s.dur; last.i = i; } else runs.push({ a: s.start, b: s.start + s.dur, i }); }
      all.push({ text: n.text, runs });
      spans.push({ text: n.text, from: runs[0].a, to: runs.at(-1).b, runs: runs.map((r) => [+r.a.toFixed(2), +r.b.toFixed(2)]) });
    }
    // 층 — 함께 켜지는 고지(장면 넘김 0.6초 겹침은 빼고)는 앞 고지 위로 실제 높이만큼 올린다.
    // 다른 고지가 켜지고 꺼지는 시각에서 덩어리를 나눈다 — 안 나누면 한 장면에서 올라간 높이가 다음 장면까지 남아 자막에 붙었다(2026-10-29 실측)
    const edges = all.flatMap((x) => x.runs.flatMap((r) => [r.a, r.b]));
    for (const x of all) for (const r of x.runs) {
      const cuts = [r.a, ...[...new Set(edges)].filter((t) => t > r.a + 0.6 && t < r.b - 0.6).sort((p, q) => p - q), r.b];
      for (let k = 0; k < cuts.length - 1; k++) {
        const a = cuts[k], b = cuts[k + 1];
        const el = $('div', 'notice', esc(x.text)); span(el, a, b); box.append(el);
        const lift = Math.max(0, ...[...box.children].filter((o) => o !== el && Math.min(o._b, b) - Math.max(o._a, a) > 0.6).map((o) => o._lift + o.offsetHeight + 8));
        Object.assign(el, { _a: a, _b: b, _lift: lift }); el.style.marginBottom = `${lift}px`;
      }
    }
    const fade = document.getElementById('fade');
    if (cfg.fadeOut) fade.style.animation = `on ${cfg.fadeOut}s ease-in forwards ${cfg.total - cfg.fadeOut}s`;
    void document.body.offsetHeight;
    return { total: cfg.total, notices: spans, ratio: cfg.ratio, first: first.type };
  };

  /** 모든 움직임을 시각 t(초)로 되감아 멈춘다 — 낱장 그림을 다 그릴 때까지 기다린다 */
  window.seek = async (t) => {
    for (const a of document.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
    await Promise.all(hooks.map((h) => h(t)).filter(Boolean));
  };
})();
