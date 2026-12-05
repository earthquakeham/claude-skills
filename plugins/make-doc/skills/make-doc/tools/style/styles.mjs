// 그림체 도구 — AI 없이 코드로 그림체 20가지를 그린다(2026-11-21 사용자: 문서 만들기의 모든 선택지를 AI 도움 없이 구현할 능력·도구).
// 장면은 점 목록(닫힌 도형·열린 선)으로 한 번 정의하고, 그림체마다 색·선·필터·투영만 바꾼다.
// 다른 장면을 그리려면 scene2d()·scene3d() 를 그 주제의 도형으로 바꿔 넘긴다(styles 함수는 장면을 인자로 받는다).

const W = 960, H = 540, GROUND = 430;
const f1 = n => Math.round(n * 10) / 10;
const pts = a => a.map(p => `${f1(p[0])},${f1(p[1])}`).join(' ');

// ── 2D 장면: 그라인더 · 에스프레소 머신 · 커피잔 ───────────────────────────
const R = (x, y, w, h, role, o = {}) => ({ pts: [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], closed: true, role, ...o });
const E = (cx, cy, rx, ry, role, o = {}) => ({ pts: Array.from({ length: 40 }, (_, i) => [cx + rx * Math.cos(i / 40 * 2 * Math.PI), cy + ry * Math.sin(i / 40 * 2 * Math.PI)]), closed: true, role, ...o });
const P = (p, role, o = {}) => ({ pts: p, closed: true, role, ...o });
const L = (p, role, w = 4, o = {}) => ({ pts: p, closed: false, role, w, ...o });
const quad = (a, b, c, n = 14) => Array.from({ length: n + 1 }, (_, i) => { const t = i / n, u = 1 - t; return [u * u * a[0] + 2 * u * t * b[0] + t * t * c[0], u * u * a[1] + 2 * u * t * b[1] + t * t * c[1]]; });

export function scene2d() {
  const g = [], m = [], c = [];
  // 그라인더(가운데 x=230)
  g.push(R(168, 400, 124, 30, 'dark'), R(180, 282, 100, 118, 'body'), R(203, 336, 54, 44, 'dark'), E(230, 358, 6, 6, 'accent', { detail: 1 }));
  g.push(P([[176, 186], [284, 186], [262, 282], [198, 282]], 'light'), R(172, 172, 116, 16, 'dark'));
  for (let i = 0; i < 9; i++) g.push(E(205 + (i % 5) * 12 + (i > 4 ? 6 : 0), 248 + (i > 4 ? 14 : 0), 5, 3.5, 'coffee', { detail: 1 }));
  g.push(L([[230, 172], [230, 146], [284, 136]], 'dark', 8), E(290, 134, 11, 11, 'accent'));
  // 머신(x=480)
  m.push(R(358, 204, 244, 16, 'dark'), R(370, 220, 220, 210, 'body'), R(390, 238, 180, 58, 'light'));
  m.push(E(436, 267, 19, 19, 'dark'), L([[436, 267], [446, 256]], 'accent', 3, { detail: 1 }));
  [494, 524, 554].forEach(x => m.push(E(x, 267, 8, 8, 'accent')));
  m.push(R(452, 300, 56, 22, 'dark'), R(436, 322, 88, 14, 'dark'), L([[524, 329], [600, 342]], 'dark', 12));
  m.push(L([[588, 300], [600, 340], [612, 382]], 'dark', 6), R(396, 400, 168, 18, 'dark'));
  m.push(L([[470, 336], [470, 360]], 'coffee', 4, { detail: 1 }), L([[490, 336], [490, 360]], 'coffee', 4, { detail: 1 }));
  m.push(P([...quad([458, 364], [480, 400], [502, 364], 8)], 'light'));
  // 커피잔(x=760)
  c.push(E(760, 426, 82, 13, 'dark'));
  const cup = [[700, 330], ...quad([700, 330], [702, 392], [722, 404], 8).slice(1), ...quad([722, 404], [760, 432], [798, 404], 10).slice(1), ...quad([798, 404], [818, 392], [820, 330], 8).slice(1)];
  c.push(L(quad([816, 350], [872, 352], [810, 398], 14), 'body', 12), P(cup, 'body'), E(760, 331, 60, 8, 'coffee'));
  for (let i = 0; i < 3; i++) c.push(L(Array.from({ length: 16 }, (_, k) => [735 + 25 * i + 7 * Math.sin(k / 2.2 + i), 312 - k * 4.4]), 'steam', 4));
  return [{ name: '분쇄', cx: 230, shapes: g }, { name: '추출', cx: 480, shapes: m }, { name: '완성', cx: 760, shapes: c }];
}

const bbox = shapes => { let a = [1e9, 1e9, -1e9, -1e9]; shapes.forEach(s => s.pts.forEach(([x, y]) => { a = [Math.min(a[0], x), Math.min(a[1], y), Math.max(a[2], x), Math.max(a[3], y)]; })); return a; };

// 도형 하나 → SVG. pal(role) 가 {fill, stroke, sw} 를 준다(없으면 그리지 않음)
function draw(groups, pal, opt = {}) {
  let out = '';
  for (const gr of groups) for (const s of gr.shapes) {
    if (s.detail && opt.noDetail) continue;
    const st = pal(s.role, s, gr); if (!st) continue;
    const p = opt.jitter ? s.pts.map(([x, y], i) => [x + opt.jitter * Math.sin(i * 2.3 + x), y + opt.jitter * Math.cos(i * 1.7 + y)]) : s.pts;
    const a = `${st.filter ? ` filter="url(#${st.filter})"` : ''}${st.op != null ? ` opacity="${st.op}"` : ''}`;
    if (s.closed) out += `<polygon points="${pts(p)}" fill="${st.fill || 'none'}" stroke="${st.stroke || 'none'}" stroke-width="${st.sw || 0}" stroke-linejoin="round"${a}/>`;
    else out += `<polyline points="${pts(p)}" fill="none" stroke="${st.line || st.stroke || st.fill}" stroke-width="${st.lw || s.w}" stroke-linecap="round" stroke-linejoin="round"${a}/>`;
  }
  return out;
}

const svg = (body, bg = '#fff', defs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><defs>${defs}</defs><rect width="${W}" height="${H}" fill="${bg}"/>${body}</svg>`;
const noise = (id, freq = .9, op = .12, oct = 2) => `<filter id="${id}" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="${freq}" numOctaves="${oct}" seed="3"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 ${op} 0"/></filter>`;
const grain = (id, op) => `<rect width="${W}" height="${H}" filter="url(#${id})" opacity="1"/>`;
const shadow = (id, dx = 2, dy = 4, b = 3, op = .3) => `<filter id="${id}" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="${dx}" dy="${dy}" stdDeviation="${b}" flood-opacity="${op}"/></filter>`;
const text = (x, y, t, size, o = '') => `<text x="${x}" y="${y}" font-size="${size}" text-anchor="middle" ${o}>${t}</text>`;

// ── 3D · 아이소메트릭: 작은 투영 엔진(면 단위 화가 알고리즘 + 람베르트 음영) ──────
const box = (x, y, z, w, h, d, col) => { const X = [x - w / 2, x + w / 2], Y = [y, y + h], Z = [z - d / 2, z + d / 2]; const v = (i, j, k) => [X[i], Y[j], Z[k]];
  return [[v(0,0,1),v(1,0,1),v(1,1,1),v(0,1,1)], [v(1,0,0),v(0,0,0),v(0,1,0),v(1,1,0)], [v(0,0,0),v(0,0,1),v(0,1,1),v(0,1,0)], [v(1,0,1),v(1,0,0),v(1,1,0),v(1,1,1)], [v(0,1,1),v(1,1,1),v(1,1,0),v(0,1,0)], [v(0,0,0),v(1,0,0),v(1,0,1),v(0,0,1)]].map(f => ({ f, col })); };
const cyl = (x, y, z, r1, r2, h, col, n = 28, axis = 'y') => { const F = []; const P = (a, r, t) => axis == 'y' ? [x + r * Math.cos(a), y + t, z + r * Math.sin(a)] : [x + r * Math.cos(a), y + r * Math.sin(a), z + t];
  for (let i = 0; i < n; i++) { const a = i / n * 2 * Math.PI, b = (i + 1) / n * 2 * Math.PI; F.push({ f: axis == 'y' ? [P(a, r1, 0), P(b, r1, 0), P(b, r2, h), P(a, r2, h)].reverse() : [P(a, r1, 0), P(b, r1, 0), P(b, r2, h), P(a, r2, h)], col }); }
  const top = Array.from({ length: n }, (_, i) => P(i / n * 2 * Math.PI, r2, h)), bot = Array.from({ length: n }, (_, i) => P(i / n * 2 * Math.PI, r1, 0));
  F.push({ f: axis == 'y' ? top.reverse() : top, col }, { f: axis == 'y' ? bot : bot.reverse(), col }); return F; };

export function scene3d(c) {
  const F = [];
  const gx = -310; F.push(...box(gx, 0, 0, 120, 28, 120, c.dark), ...box(gx, 28, 0, 100, 112, 100, c.body), ...box(gx, 46, 54, 56, 40, 10, c.dark), ...cyl(gx, 140, 0, 34, 56, 78, c.light), ...cyl(gx, 218, 0, 58, 58, 12, c.dark), ...box(gx + 20, 230, 0, 70, 8, 8, c.dark), ...cyl(gx + 56, 238, 0, 9, 9, 18, c.accent));
  const mx = 0; F.push(...box(mx, 0, 0, 270, 26, 200, c.dark), ...box(mx, 26, -58, 270, 160, 84, c.body), ...box(mx, 186, 0, 270, 44, 200, c.body), ...box(mx, 230, 0, 280, 10, 210, c.dark));
  F.push(...cyl(mx, 152, 40, 30, 30, 34, c.dark), ...box(mx, 140, 40, 80, 14, 60, c.dark), ...box(mx + 80, 142, 70, 110, 12, 14, c.dark), ...cyl(mx - 70, 200, 100, 15, 15, 6, c.light, 24, 'z'), ...[30, 60, 90].flatMap(dx => cyl(mx + dx - 10, 205, 100, 6, 6, 5, c.accent, 16, 'z')));
  F.push(...cyl(mx, 26, 40, 22, 28, 40, c.light), ...cyl(mx, 64, 40, 25, 25, 2, c.coffee));
  const cx = 320; F.push(...cyl(cx, 0, 0, 80, 80, 7, c.light), ...cyl(cx, 7, 0, 36, 52, 76, c.light), ...cyl(cx, 80, 0, 47, 47, 2, c.coffee), ...box(cx + 56, 38, 0, 18, 10, 10, c.light), ...box(cx + 66, 30, 0, 10, 38, 10, c.light), ...box(cx + 56, 60, 0, 18, 10, 10, c.light));
  return F;
}

function render3d(F, o) {
  const rad = d => d * Math.PI / 180, [cy, sy] = [Math.cos(rad(o.yaw)), Math.sin(rad(o.yaw))], [cp, sp] = [Math.cos(rad(o.pitch)), Math.sin(rad(o.pitch))];
  const cam = ([x, y, z]) => { const x1 = x * cy + z * sy, z1 = -x * sy + z * cy; return [x1, y * cp - z1 * sp, y * sp + z1 * cp]; };
  const proj = p => { const [x, y, z] = cam(p); return o.ortho ? [o.cx + x * o.s, o.cy - y * o.s, z] : [o.cx + o.f * x / (o.D - z), o.cy - o.f * y / (o.D - z), z]; };
  const Lw = [-0.45, 0.8, 0.55], ln = Math.hypot(...Lw), Ld = Lw.map(v => v / ln);
  const faces = [];
  for (const { f, col } of F) {
    const [a, b, c2] = f, u = b.map((v, i) => v - a[i]), v = c2.map((w, i) => w - a[i]);
    let n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; const nl = Math.hypot(...n) || 1; n = n.map(x => x / nl);
    const nc = cam(n.map((x, i) => x + 0) ), ctr = cam(f.reduce((s, p) => s.map((x, i) => x + p[i] / f.length), [0, 0, 0]));
    if (o.ortho ? nc[2] <= 0 : nc[0] * ctr[0] + nc[1] * ctr[1] + nc[2] * (ctr[2] - o.D) >= 0) continue;   // 뒷면(카메라는 +z 앞)
    let k = Math.max(0, n[0] * Ld[0] + n[1] * Ld[1] + n[2] * Ld[2]);
    if (o.levels) k = Math.round(k * (o.levels - 1)) / (o.levels - 1);
    faces.push({ p: f.map(proj), z: ctr[2], shade: o.amb + (1 - o.amb) * k, col });
  }
  faces.sort((a, b) => a.z - b.z);
  const sh = (hex, k) => { const n = parseInt(hex.slice(1), 16); return `rgb(${[(n >> 16) & 255, (n >> 8) & 255, n & 255].map(x => Math.round(Math.min(255, x * k))).join(',')})`; };
  return faces.map(q => `<polygon points="${pts(q.p)}" fill="${sh(q.col, q.shade)}" stroke="${o.edge || sh(q.col, q.shade)}" stroke-width="${o.edge ? o.ew : .6}" stroke-linejoin="round"/>`).join('');
}

// ── 만화 캐릭터 ───────────────────────────────────────────────────────────
function chibi(x, y, s, mood) {
  const T = (a, b) => `translate(${x},${y}) scale(${s})`;
  const mouth = mood == 'smile' ? 'M-14 22 Q0 36 14 22' : mood == 'o' ? 'M-6 24 Q0 34 6 24 Q0 18 -6 24' : 'M-12 26 Q0 30 12 26';
  return `<g transform="${T()}"><path d="M-46 150 Q-50 82 0 78 Q50 82 46 150 Z" fill="#3d6fb4" stroke="#222" stroke-width="3"/><path d="M-24 92 L24 92 L30 150 L-30 150 Z" fill="#f4f1ea" stroke="#222" stroke-width="3"/>
<circle cx="0" cy="0" r="62" fill="#f6d3b5" stroke="#222" stroke-width="3"/><path d="M-66 6 Q-70 -70 0 -70 Q70 -70 66 6 Q52 -30 30 -36 Q18 -14 -6 -30 Q-24 -12 -50 -24 Q-60 -10 -66 6Z" fill="#6b3f22" stroke="#222" stroke-width="3"/>
<ellipse cx="-22" cy="8" rx="10" ry="14" fill="#2a1a12"/><ellipse cx="22" cy="8" rx="10" ry="14" fill="#2a1a12"/><circle cx="-18" cy="2" r="4" fill="#fff"/><circle cx="26" cy="2" r="4" fill="#fff"/>
<ellipse cx="-38" cy="26" rx="9" ry="5" fill="#f2a1a1" opacity=".7"/><ellipse cx="38" cy="26" rx="9" ry="5" fill="#f2a1a1" opacity=".7"/><path d="${mouth}" fill="${mood == 'o' ? '#a33' : 'none'}" stroke="#222" stroke-width="3" stroke-linecap="round"/></g>`;
}

// ── 그림체 ────────────────────────────────────────────────────────────────
const SC = scene2d();
const roleCol = c => r => c[r];
const arrows = (col, w = 5) => [[300, 352], [618, 678]].map(([a, b]) => `<line x1="${a}" y1="300" x2="${b - 14}" y2="300" stroke="${col}" stroke-width="${w}"/><polygon points="${b},300 ${b - 18},290 ${b - 18},310" fill="${col}"/>`).join('');

export const STYLES = {
  '도식': () => svg(draw(SC, r => r == 'steam' ? { line: '#1F3A68', lw: 4 } : { fill: { body: '#1F3A68', dark: '#14284a', light: '#4C6FA5', accent: '#ffffff', coffee: '#ffffff' }[r] }, { noDetail: 1 }) + arrows('#1F3A68') + SC.map(g => text(g.cx, 478, g.name, 26, 'font-family="Gothic A1" font-weight="700" fill="#1F3A68"')).join('')),
  '도면': () => {
    const grid = `<pattern id="gr" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#dfe8f5" stroke-width=".8"/></pattern>`;
    let dim = ''; SC.forEach(g => { const [x0, y0, x1, y1] = bbox(g.shapes); dim += `<g stroke="#5a7bb0" stroke-width="1.2" fill="#5a7bb0" font-family="Gothic A1" font-size="15"><line x1="${x0}" y1="${GROUND + 26}" x2="${x1}" y2="${GROUND + 26}"/><line x1="${x0}" y1="${GROUND + 16}" x2="${x0}" y2="${GROUND + 36}"/><line x1="${x1}" y1="${GROUND + 16}" x2="${x1}" y2="${GROUND + 36}"/><text x="${(x0 + x1) / 2}" y="${GROUND + 54}" text-anchor="middle" stroke="none">${Math.round((x1 - x0) * 1.5)}</text><line x1="${x0 - 18}" y1="${y0}" x2="${x0 - 18}" y2="${y1}"/><line x1="${x0 - 26}" y1="${y0}" x2="${x0 - 10}" y2="${y0}"/><line x1="${x0 - 26}" y1="${y1}" x2="${x0 - 10}" y2="${y1}"/><line x1="${g.cx}" y1="${y0 - 16}" x2="${g.cx}" y2="${y1 + 8}" stroke-dasharray="10 4 2 4" stroke-width=".8"/></g>`; });
    return svg(`<rect width="${W}" height="${H}" fill="url(#gr)"/>` + draw(SC, () => ({ stroke: '#1F3A68', sw: 1.8, line: '#1F3A68', lw: 1.8 })) + dim, '#fff', grid);
  },
  '아이콘': () => svg(draw(SC, r => ({ body: { fill: '#1d1d1f' }, dark: { fill: '#1d1d1f' }, light: { fill: '#ffffff', stroke: '#1d1d1f', sw: 6 }, accent: { fill: '#E8912D' }, coffee: { fill: '#E8912D' }, steam: { line: '#E8912D', lw: 6 } })[r], { noDetail: 1 })),
  '일러스트': () => {
    const c = { body: '#b5835a', dark: '#6e4a33', light: '#efe6da', accent: '#d9654b', coffee: '#4a2c1d' };
    const mach = { body: '#e9e2d8', dark: '#8b8f96', light: '#fbf8f3', accent: '#d9654b', coffee: '#4a2c1d' };
    const bgs = `<rect x="60" y="${GROUND}" width="${W - 120}" height="34" rx="6" fill="#c58a5c"/><rect x="60" y="${GROUND}" width="${W - 120}" height="8" fill="#a8704a"/>
<path d="M870 430 L862 380 L906 380 L898 430Z" fill="#c76a4e"/>${[[884, 340, 18, 40, -20], [866, 356, 14, 34, -40], [900, 352, 14, 34, 30], [884, 316, 12, 30, 0]].map(([x, y, a, b, r]) => `<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="#6fa06a" transform="rotate(${r} ${x} ${y})"/>`).join('')}`;
    return svg(bgs + draw(SC, (r, s, g) => r == 'steam' ? { line: '#c9b8a6', lw: 5, op: .8 } : { fill: (g.name == '추출' ? mach : g.name == '완성' ? { ...mach, body: '#ffffff', dark: '#e8ddd0' } : c)[r], filter: 'ds' }), '#fff', shadow('ds', 3, 6, 4, .22));
  },
  '손그림': () => {
    const hatch = `<pattern id="h" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(40)"><line x1="0" y1="0" x2="0" y2="7" stroke="#555" stroke-width="1.1"/></pattern>`;
    const pen = (j, op) => draw(SC, r => r == 'steam' ? { line: '#444', lw: 1.6, op } : { fill: j == 2 && (r == 'dark' || r == 'coffee') ? 'url(#h)' : 'none', stroke: '#2b2b2b', sw: 1.7, line: '#2b2b2b', lw: 1.7, op }, { jitter: j });
    const frames = [70, 340, 630].map((x, i) => `<path d="M${x} 110 L${x + 270} 106 L${x + 274} 470 L${x - 4} 474Z" fill="none" stroke="#6b6b6b" stroke-width="1.2"/>`).join('');
    return svg(frames + pen(2, 1) + pen(-1.4, .55), '#fff', hatch);
  },
  '3D': () => {
    const c = { body: '#f3d9c4', dark: '#e2b89c', light: '#f7f2ee', accent: '#e7a58d', coffee: '#5a3a28' };
    const floor = `<defs><radialGradient id="sh"><stop offset="0" stop-color="#a99" stop-opacity=".35"/><stop offset="1" stop-color="#b98" stop-opacity="0"/></radialGradient><linearGradient id="bg3" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7d6d6"/><stop offset="1" stop-color="#fbece6"/></linearGradient></defs>` + [190, 480, 770].map(x => `<ellipse cx="${x}" cy="452" rx="150" ry="30" fill="url(#sh)"/>`).join('');
    return svg(floor + render3d(scene3d(c), { yaw: -22, pitch: 16, f: 1250, D: 1500, cx: 480, cy: 452, amb: .62 }));
  },
  '만화·캐릭터': () => {
    const dots = `<pattern id="dt" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="6" cy="6" r="2.2" fill="#f3e3d3"/></pattern>`;
    const mini = (g, dx, dy, s) => `<g transform="translate(${dx},${dy}) scale(${s}) translate(${-g.cx},-300)">${draw([g], r => r == 'steam' ? { line: '#999', lw: 4 } : { fill: { body: '#c8312c', dark: '#3a3a3a', light: '#eeeeee', accent: '#f0b429', coffee: '#4a2c1d' }[r], stroke: '#222', sw: 3 })}</g>`;
    const P3 = [0, 1, 2].map(i => { const x = 16 + i * 312; return `<rect x="${x}" y="16" width="300" height="508" fill="url(#dt)" opacity=".7"/>${chibi(x + 105, 250, .95, ['smile', 'o', 'smile'][i])}${mini(SC[i], x + 220, 380, .62)}<rect x="${x}" y="16" width="300" height="508" fill="none" stroke="#1a1a1a" stroke-width="5"/>`; }).join('');
    return svg(P3, '#ffffff', dots);
  },
  '글자 중심': () => svg(text(480, 250, '커피', 210, 'font-family="BM Dohyeon" fill="#151515"') + text(480, 382, '한 잔의 커피', 28, 'font-family="Gothic A1" font-weight="700" fill="#444"') + `<g transform="translate(480,462) scale(.2) translate(-480,-320)">${draw(SC, r => r == 'steam' ? null : { fill: 'none', stroke: '#151515', sw: 10, line: '#151515', lw: 10 }, { noDetail: 1 })}</g>`),
  '아이소메트릭': () => {
    const c = { body: '#f0c9a8', dark: '#9aa8b8', light: '#f8f8f8', accent: '#e8935f', coffee: '#5a3a28' };
    const plate = render3d(box(0, -40, 0, 880, 40, 300, '#cfe6f3'), { yaw: -45, pitch: 30, ortho: 1, s: .62, cx: 480, cy: 330, amb: .7, levels: 3 });
    return svg(plate + render3d(scene3d(c), { yaw: -45, pitch: 30, ortho: 1, s: .62, cx: 480, cy: 330, amb: .6, levels: 3, edge: '#ffffff', ew: .8 }));
  },
  '수채화': () => {
    const defs = `<filter id="wc" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="3" seed="7"/><feDisplacementMap in="SourceGraphic" scale="14"/><feGaussianBlur stdDeviation="1.4"/></filter><filter id="wc2" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="2" seed="11"/><feDisplacementMap in="SourceGraphic" scale="8"/></filter>` + noise('pp', .7, .08, 3);
    const c = { body: '#c98b5f', dark: '#7d5640', light: '#e8d9c2', accent: '#d96b52', coffee: '#5b3826' }, m = { body: '#9fb3c4', dark: '#6d7f90', light: '#e3ebf1', accent: '#d96b52', coffee: '#5b3826' };
    const blobs = `<ellipse cx="480" cy="${GROUND + 6}" rx="400" ry="26" fill="#e9dccb" opacity=".6" filter="url(#wc)"/>`;
    const wash = (op, f) => draw(SC, (r, s, g) => r == 'steam' ? { line: '#b9a99a', lw: 5, op: .5, filter: f } : { fill: (g.name == '분쇄' ? c : m)[r], op, filter: f, stroke: (g.name == '분쇄' ? c : m)[r], sw: 2 });
    return svg(blobs + wash(.5, 'wc') + wash(.35, 'wc2') + draw(SC, () => ({ stroke: '#5b4a3e', sw: .9, line: '#5b4a3e', lw: .9, op: .45 }), { jitter: 1.2 }), '#fff', defs);
  },
  '라인 아트': () => svg(`<path d="M40 ${GROUND} H920" stroke="#1e1e1e" stroke-width="3" fill="none"/><path d="M280 ${GROUND} C310 ${GROUND} 320 360 360 360 M600 ${GROUND - 40} C640 ${GROUND - 40} 650 ${GROUND} 690 ${GROUND}" stroke="#1e1e1e" stroke-width="3" fill="none"/>` + draw(SC, r => ({ fill: '#fff', stroke: '#1e1e1e', sw: 3, line: '#1e1e1e', lw: 3 }), { noDetail: 1 })),
  '페이퍼 컷': () => {
    const bg = [['#f6dccd', 400], ['#eec2ab', 440]].map(([c, y], i) => `<path d="M0 ${y + 40} Q240 ${y - 10} 480 ${y + 30} T960 ${y + 10} V540 H0Z" fill="${c}" filter="url(#ds)"/>`).join('');
    const c = { body: '#f7efe4', dark: '#8c6a54', light: '#ffffff', accent: '#e6765a', coffee: '#6b4430' };
    return svg(bg + draw(SC, r => r == 'steam' ? { line: '#d8b9a6', lw: 7, filter: 'ds' } : { fill: c[r], filter: 'ds' }, { noDetail: 1 }), '#fff', shadow('ds', 2, 4, 3, .35));
  },
  '빈티지 포스터': () => {
    const half = `<pattern id="ht" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r="1.6" fill="#2b2a28" opacity=".55"/></pattern>`;
    const rays = Array.from({ length: 18 }, (_, i) => { const a = (i / 18) * Math.PI - Math.PI, b = a + Math.PI / 36; return `<polygon points="480,330 ${480 + 900 * Math.cos(a)},${330 + 900 * Math.sin(a)} ${480 + 900 * Math.cos(b)},${330 + 900 * Math.sin(b)}" fill="#f3e9d6"/>`; }).join('');
    const c = { body: '#b5482f', dark: '#2b2a28', light: '#2f6b6a', accent: '#d9a441', coffee: '#2b2a28' };
    return svg(rays + draw(SC, r => r == 'steam' ? { line: '#2b2a28', lw: 5 } : { fill: c[r] }, { noDetail: 1 }) + draw(SC, r => r == 'body' ? { fill: 'url(#ht)' } : null) + text(480, 92, '커피 하우스', 62, 'font-family="AppleMyungjo" font-weight="700" fill="#2b2a28" letter-spacing="8"') + `<rect x="14" y="14" width="${W - 28}" height="${H - 28}" fill="none" stroke="#2b2a28" stroke-width="6"/>`, '#fff', half);
  },
  '픽셀 아트': () => ({ pixel: STYLES['일러스트']() }),
  '실루엣': () => svg(`<circle cx="480" cy="250" r="200" fill="#f6b37f"/><line x1="40" y1="${GROUND}" x2="920" y2="${GROUND}" stroke="#151515" stroke-width="4"/>` + draw(SC, r => r == 'steam' ? null : { fill: '#151515', stroke: '#151515', sw: 2, line: '#151515' }, { noDetail: 1 })),
  '콜라주': () => {
    const lines = Array.from({ length: 40 }, (_, i) => `<rect x="${20 + (i % 2) * 470}" y="${18 + Math.floor(i / 2) * 26}" width="${420 - (i * 37) % 120}" height="7" fill="#e6e2da"/>`).join('');
    const torn = `<filter id="tn" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".09" numOctaves="2" seed="4"/><feDisplacementMap in="SourceGraphic" scale="12"/><feDropShadow dx="2" dy="4" stdDeviation="3" flood-opacity=".35"/></filter>`;
    const dots = `<pattern id="hd" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r="1.3" fill="#111" opacity=".45"/></pattern>`;
    const pieces = SC.map((g, i) => { const [x0, y0, x1, y1] = bbox(g.shapes); return `<rect x="${x0 - 30}" y="${y0 - 26}" width="${x1 - x0 + 60}" height="${y1 - y0 + 50}" fill="${['#efe7d6', '#fffdf8', '#d8c3a0'][i]}" filter="url(#tn)" transform="rotate(${[-3, 2, -2][i]} ${g.cx} 300)"/>`; }).join('');
    const tape = [[200, 150, -20], [520, 180, 15], [790, 270, -10]].map(([x, y, r]) => `<rect x="${x}" y="${y}" width="90" height="26" fill="#f3e08a" opacity=".75" transform="rotate(${r} ${x} ${y})"/>`).join('');
    return svg(lines + pieces + draw(SC, r => r == 'steam' ? { line: '#555', lw: 4 } : { fill: { body: '#8d8d8d', dark: '#3b3b3b', light: '#d7d7d7', accent: '#c0392b', coffee: '#2b2b2b' }[r] }) + draw(SC, r => r == 'body' || r == 'dark' ? { fill: 'url(#hd)' } : null) + tape, '#fff', torn + dots);
  },
  '네온': () => {
    const glow = `<filter id="gl" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3" result="a"/><feGaussianBlur stdDeviation="10" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="a"/><feMergeNode in="SourceGraphic"/></feMerge></filter><pattern id="bk" width="80" height="40" patternUnits="userSpaceOnUse"><rect width="80" height="40" fill="#17141f"/><path d="M0 0H80M0 20H80M20 0V20M60 20V40" stroke="#241f30" stroke-width="2"/></pattern>`;
    const col = ['#12b5e8', '#e83ec4', '#f2a900'];
    return svg(SC.map((g, i) => draw([g], () => ({ stroke: col[i], sw: 3, line: col[i], lw: 3, filter: 'gl' }), { noDetail: 1 })).join(''), '#fff', glow);
  },
  '판화': () => {
    const H1 = `<pattern id="d1" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="6" height="6" fill="#ffffff"/><line x1="0" y1="0" x2="0" y2="6" stroke="#111" stroke-width="2"/></pattern><pattern id="d2" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-30)"><rect width="5" height="5" fill="#111"/><line x1="0" y1="0" x2="0" y2="5" stroke="#ffffff" stroke-width="1"/></pattern><pattern id="d3" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(80)"><rect width="9" height="9" fill="#ffffff"/><line x1="0" y1="0" x2="0" y2="9" stroke="#111" stroke-width="1"/></pattern>`;
    return svg(`<ellipse cx="480" cy="${GROUND + 8}" rx="420" ry="22" fill="url(#d1)"/>` + draw(SC, r => r == 'steam' ? { line: '#111', lw: 4 } : { fill: { body: 'url(#d1)', dark: 'url(#d2)', light: 'url(#d3)', accent: '#111', coffee: '#111' }[r], stroke: '#111', sw: 4 }, { jitter: .8 }), '#fff', H1);
  },
  '목업': img => { const sc = img || null; return svg(`<rect x="380" y="40" width="200" height="420" rx="30" fill="#1c1c1e"/><rect x="392" y="62" width="176" height="376" rx="14" fill="#fff"/>` + (sc ? `<image href="${sc}" x="392" y="62" width="176" height="376" preserveAspectRatio="xMidYMid slice"/>` : `<g transform="translate(350,180) scale(.25)">${draw(SC, r => r == 'steam' ? { line: '#E8912D', lw: 6 } : { fill: { body: '#1F3A68', dark: '#14284a', light: '#4C6FA5', accent: '#E8912D', coffee: '#E8912D' }[r] }, { noDetail: 1 })}</g>`) + `<rect x="450" y="48" width="60" height="8" rx="4" fill="#333"/>`); },
  '사진·캡처': img => img ? svg(`<image href="${img}" x="0" y="0" width="${W}" height="${H}" preserveAspectRatio="xMidYMid slice"/>`) : null,
};

// 실물이 있어야 그리는 그림체(사진·회사 자료 소재) — 견본은 실물을 넣어야 나온다
export const NEEDS_IMAGE = ['사진·캡처'];
export { W, H, chibi, draw, render3d, box, cyl };
