// 견본 굽기 공용 — 선택지 하나마다 «그것만 바꾼» 그림을 굽는다.
//   · previews.mjs(기본 견본 · samples/demo)와 picker.mjs 의 /opt(사용자 자료 견본)가 같은 규칙을 쓴다.
//   · 사용자 자료가 있으면 그 프로젝트의 실제 장면(글·사진·AI 결과)으로 굽는다 — 견본이 실제 결과와 달라 보이던 것(2026-10-29 사용자 지적)
//   · 그 장면 종류가 프로젝트에 없으면 프로젝트의 사진·글을 모아 그 종류 장면을 지어 굽는다(없는 것은 견본 자료로 채운다).
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, isAbsolute, join, resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { buildConfig, openStage, ENGINE, OPTIONS } from './lib.mjs';

export const DEMO_DIR = join(ENGINE, '../samples/demo');

/** 기본 견본 장면 — samples/demo 의 실사 사진(사람 얼굴 없음 · 2026-10-29 AI 실사로 교체)으로 찍는다 */
export const SCENE = {
  title: { type: 'title', kicker: '작은 공방의 큰 정성', head: '하나하나\n손으로 만듭니다', chip: '이번 달 신상 6종' },
  image: { type: 'image', src: 'photo-2.jpg', head: '봄 컬렉션', caption: '가벼운 색으로 골랐어요' },
  list: { type: 'list', head: '이런 점이 달라요', items: ['재료를 직접 고릅니다', '한 번 더 다듬습니다', '오래 쓰도록 만듭니다'] },
  clip: { type: 'clip', src: 'clip-1.mp4', head: '만드는 과정', caption: '손끝에서 모양이 잡혀요' },
  kinetic: { type: 'kinetic', words: ['천천히', '꼼꼼히', { text: '정성껏', hl: true }] },
  quote: { type: 'quote', text: '쓸수록 정이 가요', by: '— 단골 손님 후기' },
  character: { type: 'character', poses: ['char-pose-1.png', 'char-pose-2.png'], head: '안녕하세요!', bubble: '미나예요' },
  compare: { type: 'compare', before: 'photo-1-before.jpg', after: 'photo-1.jpg', head: '색을 입히면', labels: ['전', '후'], revealAt: 0.2 },
  stat: { type: 'stat', kicker: '지금까지', value: 5000, suffix: '개', head: '손님 손에 닿았어요' },
  aiclip: { type: 'clip', src: 'clip-1.mp4', head: 'AI 장면', caption: '찍을 수 없는 장면을 만든다', id: 'aiclip' },
  grid: { type: 'grid', head: '이번 달 신상', items: [{ src: 'photo-3.jpg', label: '봄' }, { src: 'photo-4.jpg', label: '여름' }, { src: 'photo-5.jpg' }, { src: 'photo-6.jpg' }] },
  split: { type: 'split', head: '둘 다 좋아요', left: { src: 'photo-3.jpg', label: '아침' }, right: { src: 'photo-4.jpg', label: '저녁' } },
  collage: { type: 'collage', head: '요즘 만든 것들', items: [{ src: 'photo-2.jpg' }, { src: 'photo-3.jpg' }, { src: 'photo-4.jpg' }, { src: 'photo-5.jpg' }] },
  chart: { type: 'chart', head: '손님이 고른 색', bars: [{ label: '민트', value: 48, hl: true }, { label: '살구', value: 31 }, { label: '하늘', value: 21 }], unit: '%' },
  screen: { type: 'screen', src: 'screen-1.png', head: '앱에서 바로' },
  timeline: { type: 'timeline', head: '이렇게 만들어요', steps: [{ when: '1', text: '재료 고르기' }, { when: '2', text: '모양 잡기' }, { when: '3', text: '다듬기' }] },
};

/** 항목별: [바탕 코드, 장면 종류들, 찍는 방식] — 바탕 코드는 기본 견본에서만 쓴다(사용자 견본은 지금 고른 모양이 바탕) */
export function planFor(sec, k) {
  if (sec === 'A') { const base = { A2: 'C4', A3: 'C2', A6: 'C1', A7: 'C2' }[k] ?? 'C3';
    const flow = OPTIONS.A.options[k].scenes.filter((s) => s !== 'outro' && SCENE[s]).map((s) => (k === 'A7' && s === 'clip' ? 'aiclip' : s)).slice(0, 3);
    return [base, flow.length ? flow : ['title'], 'flow']; }
  return {
    B: () => ['C3-' + k, [OPTIONS.B.options[k].scene]], C: () => [k, ['title']], D: () => ['C3-' + k, ['list']], E: () => ['C3-' + k, ['title']],
    F: () => ['C3-' + k, ['image']], G: () => ['C2-D1-' + k, ['title']], H: () => ['C3-' + k, ['clip']], I: () => ['C3-H5-' + k, ['clip']],
    J: () => ['C3-' + k, ['title', 'list'], 'transition'], K: () => ['C3-' + k, ['title', 'list'], 'transition'], L: () => ['C1-' + k, ['quote', 'outro']],
  }[sec]();
}

/** 코드에서 한 항목만 바꾼다(분위기 C 는 나머지 기본값을 바꾸므로 A·B 만 남기고 바꾼다) */
export function swapCode(code, sec, key) {
  const m = Object.fromEntries((code.match(/[A-L]\d+/g) ?? []).map((x) => [x[0], x]));
  if (sec === 'C') return [m.A ?? 'A1', key, m.B].filter(Boolean).join('-');
  m[sec] = key; return Object.keys(m).sort().map((s) => m[s]).join('-');
}

/** 프로젝트에서 견본 재료를 모은다 — 장면 종류별 실제 장면 · 사진 · 글 */
export async function contentOf(projectFile) {
  const dir = dirname(resolve(projectFile)), p = JSON.parse(readFileSync(projectFile, 'utf8'));
  const { jobsOf } = await import('./ai.mjs');
  const out = Object.fromEntries((jobsOf(projectFile).jobs ?? []).map((j) => [j.where, j.out]));
  const abs = (f) => (typeof f !== 'string' ? null : f.startsWith('char:') ? out[f] ?? null : isAbsolute(f) ? f : resolve(dir, f));
  const photos = [], heads = [], lines = [];   // lines — 프로젝트의 짧은 글(머리글 첫 줄·자막·목록·인용·강점) — 견본 글 대신 쓴다
  (p.scenes ?? []).forEach((sc, i) => {
    for (const f of [sc.src, sc.before, sc.after, sc.left?.src, sc.right?.src, ...(sc.items ?? []).map((x) => x?.src)]) { const a = abs(f); if (a && /\.(jpe?g|png|webp)$/i.test(a) && existsSync(a) && !photos.includes(a)) photos.push(a); }
    if (sc.ai && sc.type !== 'clip') { const a = out[`scenes[${i}]`]; if (a && existsSync(a) && !photos.includes(a)) photos.push(a); }
    if (sc.head) heads.push(sc.head);
    for (const t of [sc.head, sc.caption, sc.text, ...(sc.items ?? []).map((x) => (typeof x === 'string' ? x : x?.text ?? x?.label)), ...(sc.steps ?? []).map((x) => x?.text)])
      if (typeof t === 'string') { const l = t.split('\n')[0].replace(/[,.·♡]+$/, '').trim(); if (l && l.length <= 16 && !lines.includes(l)) lines.push(l); }
  });
  for (const t of [...[].concat(p.plan?.answers?.emphasis ?? []).flatMap((x) => String(x).split(/\s*·\s*/)), p.plan?.answers?.message].filter(Boolean)) { const l = String(t).trim(); if (l.length <= 16 && !lines.includes(l)) lines.unshift(l); }
  for (const m of p.inboxMedia ?? []) { const a = abs(m.src ?? m); if (a && /\.(jpe?g|png|webp)$/i.test(a) && existsSync(a) && !photos.includes(a)) photos.push(a); }
  const byType = {}; for (const sc of p.scenes ?? []) if (!byType[sc.type]) byType[sc.type] = sc;
  // 숫자 + 단위(«6종»·«10년»·«98%») — 전화번호·날짜처럼 단위가 없는 숫자는 고르지 않는다
  const texts = [...(p.scenes ?? []).flatMap((sc) => [sc.head, sc.caption, sc.text, sc.chip, sc.kicker, ...(sc.items ?? []).map((x) => (typeof x === 'string' ? x : x?.text))]), ...[].concat(p.plan?.answers?.message ?? [], p.plan?.answers?.emphasis ?? [], p.plan?.answers?.topic ?? [])].filter((x) => typeof x === 'string');
  const numbers = texts.flatMap((t) => [...t.matchAll(/(\d[\d,]*(?:\.\d+)?)\s*(개|명|년|%|배|분|초|가지|곳|회|번|종|일|시간|만|천)/g)].map((m) => ({ value: Number(m[1].replace(/,/g, '')), unit: m[2] })));
  return { dir, project: p, photos, heads, lines, numbers, byType };
}

/** 그 종류 장면 하나 — 프로젝트에 있으면 그 장면, 없으면 프로젝트 사진·글로 짓고, 그래도 없으면 견본 */
export function sceneFor(type, C) {
  const demo = (t) => { const s = structuredClone(SCENE[t] ?? SCENE.title); for (const k of ['src', 'before', 'after']) if (s[k]) s[k] = join(DEMO_DIR, s[k]);
    for (const x of [...(s.items ?? []), s.left, s.right].filter((o) => o?.src)) x.src = join(DEMO_DIR, x.src); if (s.poses) s.poses = s.poses.map((f) => join(DEMO_DIR, f)); return s; };
  if (!C) return demo(type);
  if (type !== 'aiclip' && C.byType[type]) { const s = structuredClone(C.byType[type]); delete s.dur; return s; }
  const P = C.photos, h = C.heads, s = demo(type === 'aiclip' ? 'clip' : type);
  const ph = (i) => P[i % Math.max(1, P.length)];
  // ★ 견본 가게의 글(«작은 공방의 큰 정성»·«재료를 직접 고릅니다»)이 사용자 견본에 섞이지 않게 — 글은 프로젝트 글로만 채우고, 없으면 그 칸을 비운다(2026-10-29 실측)
  const L = C.lines.length ? C.lines : h.map((x) => x.split('\n')[0]);
  const ln = (i) => L[i % Math.max(1, L.length)] ?? '';
  for (const k of ['kicker', 'chip', 'caption', 'by', 'bubble']) delete s[k];
  if (s.head) s.head = h[0] ?? ln(0);
  if (type === 'title' && !s.head) s.head = ln(0);
  if (type === 'list') s.items = [1, 2, 3].map(ln).filter(Boolean);
  if (type === 'timeline') s.steps = s.steps.map((x, i) => ({ ...x, text: ln(i + 1) }));
  if (type === 'chart') s.bars = s.bars.map((x, i) => ({ ...x, label: ln(i + 1).slice(0, 6) }));
  if (type === 'kinetic') { const w = (h[0] ?? ln(0)).split(/\s+/).filter(Boolean).slice(0, 3); s.words = w.length ? [...w.slice(0, -1), { text: w.at(-1), hl: true }] : s.words; }
  if (type === 'quote') s.text = ln(0);
  if (type === 'stat') {   // 프로젝트 글에서 «숫자 + 단위»를 찾는다 — 없으면 예시 숫자라고 밝힌다(가짜 숫자를 사실처럼 보이지 않게 · 2026-10-29)
    const n = C.numbers[0];
    if (n) { s.value = n.value; s.suffix = n.unit; } else { s.value = 3; s.suffix = ''; s.kicker = '예시 숫자'; }
  }
  for (const it of [...(s.items ?? []), s.left, s.right].filter((x) => x && typeof x === 'object')) delete it.label;
  if (!P.length) return s;
  if (type === 'image') s.src = ph(0);
  if (type === 'compare') { s.before = ph(0); s.after = ph(1); }
  if (type === 'grid' || type === 'collage') s.items = s.items.map((it, i) => ({ ...it, src: ph(i) }));
  if (type === 'split') { s.left.src = ph(0); s.right.src = ph(1); }
  if (type === 'clip' || type === 'aiclip') { const c = Object.values(C.project.scenes ?? []).find((x) => x.type === 'clip'); if (c) return { ...structuredClone(c), dur: undefined }; return { type: 'image', src: ph(0), head: s.head, caption: s.caption }; }
  return s;
}

/**
 * 견본 한 장 굽기.
 * @param {object} o — sec·key(선택지) · out(jpg) · projectFile(사용자 자료 · 없으면 견본) · baseCode(사용자 견본의 바탕 코드)
 */
export async function shootPreview({ sec, key, out, projectFile, baseCode, width = 300 }) {
  const [base, types, mode] = planFor(sec, key);
  const C = projectFile ? await contentOf(projectFile) : null;
  const src = C ? C.project : JSON.parse(readFileSync(join(DEMO_DIR, 'project.json'), 'utf8'));
  const proj = structuredClone(src);
  proj.code = C && baseCode ? swapCode(baseCode, sec, key) : `A1-${base}${base.includes(key) ? '' : '-' + key}`;
  proj.codeVersion = 2; proj.plan = { ...(proj.plan ?? {}), scenesConfirmed: true };
  proj.scenes = types.filter((s) => s !== 'outro').map((t) => sceneFor(t, C));
  // 사용자 자료의 고지는 미리보기에 실제로 든 장면에만 남긴다 — 그 장면이 없으면 무대가 «고지를 띄울 장면이 없다»로 멈췄다(2026-10-29)
  if (C) { const ids = new Set(proj.scenes.flatMap((x) => [x.type, x.id].filter(Boolean)));
    proj.notices = (proj.notices ?? []).map((n) => (n.scenes ? { ...n, scenes: n.scenes.filter((x) => ids.has(x)) } : n)).filter((n) => !n.scenes || n.scenes.length); }
  if (!C) proj.notices = key === 'A7' ? [{ text: '※ AI로 생성한 이미지·영상이 포함되어 있습니다', scenes: ['aiclip'] }] : [];
  if (!C && sec === 'D' && key === 'D6') proj.palette = { 'bg-1': '#e8f0ea', 'bg-2': '#f6faf7', 'bg-3': '#e8f0ea', accent: '#2f6b4f', 'accent-2': '#4f9a74', 'accent-soft': '#cfe5d8', 'line-1': '#cfe5d8', 'line-2': '#2f6b4f', ink: '#1f3a2c', 'ink-soft': '#5b7566', card: '#ffffff', 'on-accent': '#ffffff' };
  if (!C) { proj.brand = { ...proj.brand, logo: proj.brand?.logo && join(DEMO_DIR, proj.brand.logo) }; }
  // 같은 폴더에 둬야 AI 결과(ai/…)·상대 경로가 그대로 풀린다
  const dir = C ? C.dir : DEMO_DIR;
  const tmp = join(dir, `.preview-${createHash('sha1').update(out).digest('hex').slice(0, 10)}.json`);
  writeFileSync(tmp, JSON.stringify(proj));
  const files = [];
  try {
    const B = await buildConfig(tmp, { narrate: false });
    if (key === 'A4' || key === 'A5') B.cfg.fadeOut = 0;
    const stage = await openStage(B);
    try {
      const sc = B.scenes;
      const settle = (s) => s.start + Math.max(0.6, s.dur - 1.2 - (s === sc.at(-1) ? B.cfg.fadeOut : 0));
      const shots = [];
      if (mode === 'transition') { const t = sc[1].start; shots.push(t + 0.08, t + 0.22, t + 0.42); }
      else if (mode === 'flow') {   // 끝화면은 빼고 장면 셋 — 모자라면 그 장면 안의 시각을 고르게 나눠 셋을 채운다
        const body = sc.filter((s) => s.type !== 'outro'); const n = body.length;
        if (n >= 3) shots.push(...body.slice(0, 3).map(settle));
        else for (let i = 0; i < 3; i++) { const s = body[Math.min(n - 1, Math.floor(i * n / 3))]; const k = n === 1 ? i : (i % Math.ceil(3 / n)); const steps = n === 1 ? 3 : Math.ceil(3 / n); shots.push(s.start + 0.5 + (Math.max(0.6, s.dur - 1.4) * (k + 0.5)) / steps); }
      } else shots.push(settle(sec === 'L' && key !== 'L4' ? sc.at(-1) : sc[0]));
      // 글꼴·자막은 «글이 실제로 있는 자리»를 재서 자른다
      const FOCUS = { E: '.scene-title .head, .scene .head', H: '.scene-clip .caption span, .caption span', I: '.scene-clip .caption span, .caption span' }[sec];
      for (const [i, t] of shots.entries()) {
        const f = `${out}.${i}.png`;
        await stage.page.evaluate((s) => window.seek(s), t);
        let clip;
        if (FOCUS) {
          const r = await stage.page.evaluate((sel) => { const e = [...document.querySelectorAll(sel)].find((x) => x.getBoundingClientRect().height > 0 && getComputedStyle(x).opacity !== '0'); if (!e) return null; const b = e.getBoundingClientRect(); return { y: b.y, h: b.height }; }, FOCUS);
          if (r) { const pad = 50, y = Math.max(0, r.y - pad), h = Math.min(B.H - y, r.h + pad * 2); clip = { x: 0, y, width: B.W, height: h }; }
        }
        await stage.page.screenshot({ path: f, ...(clip ? { clip } : {}) });
        files.push(f);
      }
    } finally { await stage.close(); }
    const ins = files.flatMap((f) => ['-i', f]);
    const vf = 'EHI'.includes(sec) ? 'scale=420:-1' : files.length > 1 ? `${files.map((_, i) => `[${i}]`).join('')}hstack=${files.length},scale=${width * files.length}:-1` : `scale=${width}:-1`;
    execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...ins, '-filter_complex', vf, '-q:v', '4', out]);
    return out;
  } finally { rmSync(tmp, { force: true }); for (const f of files) rmSync(f, { force: true }); }
}

/**
 * 템플릿 카드 한 장 — 전개의 앞 장면 넷을 2×2 로(왼→오, 위→아래 · 9:16 비율 그대로).
 * 첫 장면 한 장만 보이면 첫 장면 종류가 같은 템플릿끼리 카드가 똑같아 전개를 견줄 수 없었다(2026-10-29 실측).
 * @param {object} o — tpl(templates.json 한 항목) · out(jpg) · projectFile(사용자 자료 · 없으면 견본) · width(한 칸 폭)
 */
export async function shootTemplate({ tpl, out, projectFile, width = 270 }) {
  const C = projectFile ? await contentOf(projectFile) : null;
  const src = C ? C.project : JSON.parse(readFileSync(join(DEMO_DIR, 'project.json'), 'utf8'));
  const proj = structuredClone(src);
  proj.code = tpl.code; proj.codeVersion = 2; proj.plan = { ...(proj.plan ?? {}), scenesConfirmed: true };
  proj.scenes = tpl.skeleton.filter((s) => s.type !== 'outro').slice(0, 4).map((s) => sceneFor(s.type, C));
  if (C) { const ids = new Set(proj.scenes.flatMap((x) => [x.type, x.id].filter(Boolean)));
    proj.notices = (proj.notices ?? []).map((n) => (n.scenes ? { ...n, scenes: n.scenes.filter((x) => ids.has(x)) } : n)).filter((n) => !n.scenes || n.scenes.length); }
  else { proj.notices = []; proj.brand = { ...proj.brand, logo: proj.brand?.logo && join(DEMO_DIR, proj.brand.logo) }; }
  const dir = C ? C.dir : DEMO_DIR;
  const tmp = join(dir, `.preview-${createHash('sha1').update(out).digest('hex').slice(0, 10)}.json`);
  writeFileSync(tmp, JSON.stringify(proj));
  const files = [];
  try {
    const B = await buildConfig(tmp, { narrate: false });
    const stage = await openStage(B);
    try {
      const sc = B.scenes.slice(0, 4);   // 장면이 넷보다 적으면 끝화면이 넷째 칸을 채운다
      for (const [i, s] of sc.entries()) {
        const f = `${out}.${i}.png`;
        await stage.page.evaluate((t) => window.seek(t), s.start + Math.max(0.6, s.dur - 1.2 - (s === B.scenes.at(-1) ? B.cfg.fadeOut : 0)));
        await stage.page.screenshot({ path: f }); files.push(f);
      }
    } finally { await stage.close(); }
    while (files.length < 4) files.push(files.at(-1));
    const ins = files.flatMap((f) => ['-i', f]);
    const vf = files.map((_, i) => `[${i}:v]scale=${width}:-2,pad=iw+6:ih+6:3:3:color=white[v${i}]`).join(';') + `;[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0`;
    execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...ins, '-filter_complex', vf, '-q:v', '4', out]);
    return out;
  } finally { rmSync(tmp, { force: true }); for (const f of new Set(files)) rmSync(f, { force: true }); }
}
