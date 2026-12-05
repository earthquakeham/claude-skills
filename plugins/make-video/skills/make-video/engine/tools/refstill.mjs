// 참고 사진·사이트 분석 — 숫자와 그림만 뽑는다. 문구·그림은 가져다 쓰지 않는다(모방 금지).
//
//   node tools/refstill.mjs <사진…|사진 폴더> --out <폴더>
//   node tools/refstill.mjs <사이트 링크> --out <폴더> --allow-visit     # ★ 사이트는 사용자가 «열어 봐도 된다»고 한 뒤에만
//
// 영상은 refscan.mjs 가 맡는다. 이 도구는 «멈춘 그림»(사진·사이트 화면)만 본다.
// 재는 것: 색 묶음(대표 5색) · 화면 글 양·자리(macOS Vision) · 피사체 자리·크기·얼굴 수(Vision) · 화면비 ·
//          (사이트) 제목·본문 글꼴 계열 · 바탕색 · 단추색 · 그림 비중
// 제안: 가장 가까운 색(D) 선택지 · 글꼴(E) 계열 · 자막 양 · 구도(클로즈업·가운데 제품·넓은 공간)
// ★ 못 잰 항목은 null + reason(«모름»). 글을 못 재면 종료코드 3.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { visionBin } from '../prep.mjs';
import { loadChromium } from '../lib.mjs';
import { contact } from './sheet.mjs';

const ENGINE = join(dirname(fileURLToPath(import.meta.url)), '..');
const OPTIONS = JSON.parse(readFileSync(join(ENGINE, 'options.json'), 'utf8'));
const IMG = new Set(['.jpg', '.jpeg', '.png', '.webp', '.heic', '.gif']);
const SHEET = 'sheet' + '.png';
const r2 = (x) => Math.round(x * 100) / 100;
const run = (cmd, args) => execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 1 << 28 }).toString();

// ── 색 ── 64×64 로 줄여 k-평균 5색(밝기 순이 아니라 차지한 넓이 순)
const hex = (c) => '#' + c.map((x) => Math.round(x).toString(16).padStart(2, '0')).join('');
const rgb = (h) => { const m = String(h).match(/^#?([0-9a-f]{6})$/i); return m ? [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)) : null; };
const lum = ([r, g, b]) => (0.299 * r + 0.587 * g + 0.114 * b) / 255;
const sat = (c) => { const mx = Math.max(...c), mn = Math.min(...c); return mx ? (mx - mn) / mx : 0; };
const dist = (a, b) => Math.hypot(...a.map((x, i) => (x - b[i]) * [0.3, 0.59, 0.11][i] * 3));
function palette(img, k = 5) {
  const b = execFileSync('ffmpeg', ['-loglevel', 'error', '-i', img, '-vf', 'scale=64:64:flags=area', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']);
  const px = []; for (let i = 0; i + 2 < b.length; i += 3) px.push([b[i], b[i + 1], b[i + 2]]);
  let cs = Array.from({ length: k }, (_, i) => px[Math.floor((i + 0.5) * px.length / k)]);
  let n = [];
  for (let it = 0; it < 12; it++) {
    const sum = cs.map(() => [0, 0, 0]); n = cs.map(() => 0);
    for (const p of px) { let bi = 0, bd = Infinity; cs.forEach((c, j) => { const d = dist(p, c); if (d < bd) { bd = d; bi = j; } }); n[bi]++; p.forEach((x, q) => (sum[bi][q] += x)); }
    cs = cs.map((c, j) => (n[j] ? sum[j].map((x) => x / n[j]) : c));
  }
  return cs.map((c, j) => ({ hex: hex(c), share: r2(n[j] / px.length), light: r2(lum(c)), sat: r2(sat(c)) })).sort((a, b) => b.share - a.share);
}
// 대표 5색 → 바탕(가장 넓은 색) · 강조(가장 선명한 색) · 글(바탕과 밝기 차이가 가장 큰 색)
function roles(pal, bgHex) {
  const bg = bgHex ? { hex: bgHex, light: lum(rgb(bgHex)) } : pal[0], far = (c) => dist(rgb(c.hex), rgb(bg.hex)) > 40;   // 바탕과 눈에 띄게 다른 색만 강조·글 후보
  const cand = pal.filter((c) => c.share >= 0.01 && far(c));
  const accent = [...cand].sort((a, b) => b.sat * Math.sqrt(b.share) - a.sat * Math.sqrt(a.share))[0] ?? bg;
  const ink = [...cand].sort((a, b) => Math.abs(b.light - bg.light) - Math.abs(a.light - bg.light))[0] ?? { hex: bg.light > 0.5 ? '#222222' : '#ffffff' };
  return { bg: bg.hex, accent: accent.hex, ink: ink.hex };
}
// 색(D) 선택지 중 가장 가까운 셋 — 바탕·강조·글 세 칸을 견준다(브랜드 색 직접 D6 는 뺀다)
function nearestD(r) {
  return Object.entries(OPTIONS.D.options).filter(([k, o]) => o.tokens && k !== 'D6').map(([k, o]) => {
    const t = o.tokens, pick = (x) => rgb(x) ?? [255, 255, 255];
    const d = dist(rgb(r.bg), pick(t['bg-1'])) * 1.2 + dist(rgb(r.accent), pick(t.accent)) + dist(rgb(r.ink), pick(t.ink)) * 0.6;
    return { key: k, label: o.label, d: Math.round(d) };
  }).sort((a, b) => a.d - b.d).slice(0, 3);
}

// ── 글꼴 계열 → E 선택지 ──
const FAMILY = [
  ['명조', /(?<!sans-)serif|myeongjo|명조|batang|바탕|playfair|georgia|times|garamond|hahmlet|diphylleia|mincho/i, ['E2', 'E7', 'E12']],
  ['손글씨', /pen|hand|script|brush|붓|gaegu|singleday|poorstory|cursive|caveat|dancing/i, ['E4', 'E8', 'E20']],
  ['둥근 글씨', /jua|rounded|dodum|dohyeon|dongle|cute|nunito|quicksand|bagel/i, ['E1', 'E6', 'E18']],
  ['굵은 고딕', /black|heavy|blackhan|anton|bebas|impact|extra ?bold/i, ['E5', 'E10']],
  ['고딕', /./, ['E3', 'E9', 'E11']],
];
const familyOf = (f, weight) => { const s = String(f ?? ''); const hit = FAMILY.find(([n, re]) => (n === '굵은 고딕' ? re.test(s) || +weight >= 800 : re.test(s))); return { family: hit[0], options: hit[2] }; };

// ── 화면 글·피사체(Vision) ──
function visionRows(cmd, files) {
  try { return run(visionBin(), [cmd, ...files]).trim().split('\n').map((l) => JSON.parse(l || '{}')); }
  catch (e) { return { error: '사진 인식을 못 했다(모름): ' + e.message.split('\n')[0] }; }
}
function compose(f) {
  if (!f || f.x == null) return null;
  const size = r2(f.w * f.h), side = f.x < 0.4 ? '왼쪽' : f.x > 0.6 ? '오른쪽' : '가운데';
  const kind = f.by === 'face' ? (size > 0.12 ? '얼굴 클로즈업' : '사람이 있는 장면') : f.by === 'subject' ? (size > 0.35 ? '대상 크게(제품·음식 클로즈업)' : '대상 작게(넓은 공간)') : '뚜렷한 대상 없음(배경·글 위주)';
  return { kind, side, size, faces: f.count ?? 0 };
}
const top = (a) => Object.entries(a.reduce((m, k) => ((m[k] = (m[k] ?? 0) + 1), m), {})).sort((x, y) => y[1] - x[1])[0]?.[0] ?? null;

// ── 사이트 — 휴대폰 화면 크기로 열어 화면 셋을 찍고, 글꼴·색만 잰다(글은 남기지 않는다) ──
async function visit(url, out) {
  const chromium = await loadChromium();
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
    const style = await page.evaluate(() => {
      const cs = (el) => (el ? getComputedStyle(el) : null);
      const h = document.querySelector('h1') ?? document.querySelector('h2'), b = document.querySelector('p') ?? document.body;
      const btns = [...document.querySelectorAll('button, a[class*=btn], a[class*=button], [role=button]')].map((e) => cs(e).backgroundColor).filter((c) => c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c));
      const area = (sel) => [...document.querySelectorAll(sel)].reduce((a, e) => { const r = e.getBoundingClientRect(); return a + Math.max(0, r.width) * Math.max(0, r.height); }, 0);
      const page = document.documentElement.scrollWidth * document.documentElement.scrollHeight;
      return { head: h ? { family: cs(h).fontFamily, weight: cs(h).fontWeight, size: parseFloat(cs(h).fontSize) } : null,
        body: { family: cs(b).fontFamily, weight: cs(b).fontWeight, size: parseFloat(cs(b).fontSize) },
        bg: cs(document.body).backgroundColor, button: btns[0] ?? null,
        imageShare: Math.min(1, area('img, picture, video, [style*="background-image"]') / Math.max(1, page)), height: document.documentElement.scrollHeight };
    });
    const shots = [];
    for (let i = 0; i < 3 && i * 844 < style.height; i++) {
      await page.evaluate((y) => scrollTo(0, y), i * 844); await page.waitForTimeout(400);
      const f = join(out, 'frames', `screen-${i + 1}.png`); await page.screenshot({ path: f }); shots.push(f);
    }
    return { shots, style };
  } finally { await browser.close(); }
}
const css2hex = (c) => { const m = String(c ?? '').match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/); return m ? hex([+m[1], +m[2], +m[3]]) : null; };

function suggest(r) {
  const s = [];
  s.push({ key: 'color', label: `색 — 바탕 ${r.color.roles.bg} · 강조 ${r.color.roles.accent} · 글 ${r.color.roles.ink} → 가장 가까운 색 ${r.color.nearest.map((x) => `${x.key} ${x.label}`).join(' / ')}`, value: { roles: r.color.roles, options: r.color.nearest.map((x) => x.key) } });
  s.push({ key: 'palette', label: `색을 그대로 쓰기(D6 브랜드 색) — ${r.color.roles.bg} · ${r.color.roles.accent} · ${r.color.roles.ink}`, value: r.color.roles });
  if (r.font) s.push({ key: 'font', label: `글꼴 — 제목 ${r.font.head?.family ?? '?'} 계열 → ${r.font.head?.options.join('·') ?? '?'}`, value: r.font });
  const t = r.text?.value;
  if (t) s.push({ key: 'subtitle', label: t.share < 0.3 ? '글 거의 없음 → 자막 적게 · 큰 글 한 줄' : `그림 ${Math.round(t.share * 100)}%에 글 · 평균 ${t.avgChars}자 · 주로 ${t.position ?? '?'} → 자막 ${t.avgChars > 25 ? '많이' : '보통'}`, value: { share: t.share, avgChars: t.avgChars, position: t.position } });
  const c = r.composition?.value;
  if (c) s.push({ key: 'layout', label: `구도 — 주로 «${c.kind}» · 피사체 ${c.side} → ${c.kind.startsWith('얼굴') ? '얼굴이 크게 보이는 장면(사진 크게 F2 · 첫 장면 사진 꽉 채움 B18)' : c.kind.startsWith('대상 크게') ? '제품을 가운데 크게(사진 크게 F2 · 둥근 카드 F1)' : c.kind.startsWith('대상 작게') ? '공간이 보이는 넓은 사진(사진 꽉 채움 B18)' : '글 중심 장면(큰 제목 B16 · 낱말 쾅 B17)'}`, value: c });
  if (r.ratio) s.push({ key: 'ratio', label: `화면비 — 주로 ${r.ratio}`, value: r.ratio });
  return s;
}

export async function refstill(inputs, out, { allowVisit = false } = {}) {
  mkdirSync(join(out, 'frames'), { recursive: true });
  const isUrl = inputs.length === 1 && /^https?:\/\//i.test(inputs[0]);
  if (isUrl && !allowVisit) { const e = new Error('사이트는 사용자 허락 뒤 --allow-visit 로만 연다'); e.code = 2; throw e; }
  let files, site = null;
  if (isUrl) { const v = await visit(inputs[0], out); files = v.shots; site = v.style; }
  else files = inputs.flatMap((p) => (statSync(p).isDirectory() ? readdirSync(p).filter((f) => !f.startsWith('.')).map((f) => join(p, f)) : [p])).filter((f) => IMG.has(extname(f).toLowerCase())).map((f) => resolve(f)).slice(0, 24);
  if (!files.length) throw new Error('그림이 없다: ' + inputs.join(' '));
  // HEIC·GIF 는 jpg 로 바꿔 잰다(원본은 두고)
  const work = files.map((f, i) => { const x = extname(f).toLowerCase(); if (x !== '.heic' && x !== '.gif') return f; const o = join(out, 'frames', `conv-${i + 1}.jpg`); run('ffmpeg', ['-loglevel', 'error', '-y', '-i', f, '-frames:v', '1', o]); return o; });
  const pals = work.map((f) => palette(f));
  // 전체 색 = 그림마다 대표색을 넓이로 합쳐 다시 묶는다
  const all = pals.flat().map((c) => ({ ...c, share: c.share / pals.length })).sort((a, b) => b.share - a.share); const merged = all.slice(0, 5);
  const siteBg = css2hex(site?.bg), siteBtn = css2hex(site?.button);
  const rl0 = roles(all, siteBg && !/rgba\(0, 0, 0, 0\)/.test(site?.bg ?? '') ? siteBg : null);
  const rl = siteBtn && siteBtn !== rl0.bg ? { ...rl0, accent: siteBtn } : rl0;   // 사이트는 실제 바탕·단추 색을 믿는다
  const tx = visionRows('text', work), fc = visionRows('boxes', work);
  const text = tx.error ? { value: null, reason: tx.error } : (() => {
    const per = tx.map((t, i) => ({ n: i + 1, chars: t.chars ?? 0, area: r2(t.area ?? 0), y: t.boxes?.length ? r2(t.boxes.reduce((a, b) => a + (b.y + b.h / 2) * b.t, 0) / Math.max(1, t.boxes.reduce((a, b) => a + b.t, 0))) : null }));
    const w = per.filter((p) => p.chars >= 4), band = (y) => (y < 0.34 ? '위' : y > 0.66 ? '아래' : '가운데');
    return { value: { share: r2(w.length / per.length), avgChars: Math.round(w.reduce((a, p) => a + p.chars, 0) / Math.max(1, w.length)), position: top(w.map((p) => p.y).filter((y) => y != null).map(band)), perImage: per } };
  })();
  const comps = fc.error ? null : fc.map(compose);
  const composition = !comps ? { value: null, reason: fc.error } : { value: { kind: top(comps.filter(Boolean).map((c) => c.kind)), side: top(comps.filter(Boolean).map((c) => c.side)), faces: comps.reduce((a, c) => a + (c?.faces ?? 0), 0), perImage: comps } };
  const ratios = work.map((f) => { const [w, h] = run('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f]).trim().split(',').map(Number); const q = w / h; return q < 0.65 ? '9:16' : q < 0.9 ? '4:5·3:4' : q < 1.15 ? '1:1' : '가로'; });
  const report = {
    source: isUrl ? inputs[0] : files, kind: isUrl ? 'site' : 'photo', measuredAt: new Date().toISOString(), count: files.length,
    ratio: isUrl ? null : top(ratios),
    color: { palette: merged, roles: rl, nearest: nearestD(rl), perImage: pals.map((p, i) => ({ n: i + 1, top: p.slice(0, 3).map((c) => c.hex) })) },
    font: site ? { head: site.head ? { ...familyOf(site.head.family, site.head.weight), size: site.head.size } : null, body: { ...familyOf(site.body.family, site.body.weight), size: site.body.size } } : null,
    site: site ? { imageShare: r2(site.imageShare), screens: files.length } : null,
    text, composition,
  };
  report.suggestions = suggest(report);
  report.sheet = (await contact(work, join(out, SHEET), { cols: Math.min(4, work.length), title: isUrl ? `참고 사이트 화면 ${work.length}장` : `참고 사진 ${work.length}장` })).out;
  writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 1));
  return report;
}

if (process.argv[1]?.endsWith('tools/refstill.mjs')) {
  const a = process.argv.slice(2);
  const oi = a.indexOf('--out'), out = oi >= 0 ? resolve(a[oi + 1]) : null;
  const inputs = a.filter((x, i) => !x.startsWith('--') && a[i - 1] !== '--out');
  if (!inputs.length || !out) { console.error('쓰는 법: refstill.mjs <사진…|폴더|사이트 링크> --out <폴더> [--allow-visit]'); process.exit(1); }
  try {
    const r = await refstill(inputs, out, { allowVisit: a.includes('--allow-visit') });
    for (const s of r.suggestions) console.log('· ' + s.label);
    for (const k of ['text', 'composition']) if (r[k]?.value === null) console.log(`? ${k}: ${r[k].reason}`);
    console.log(`→ ${join(out, 'report.json')} · ${r.sheet}`);
    process.exit(r.text?.value === null ? 3 : 0);
  } catch (e) { console.error('✗ ' + e.message); process.exit(e.code === 2 ? 2 : 1); }
}
