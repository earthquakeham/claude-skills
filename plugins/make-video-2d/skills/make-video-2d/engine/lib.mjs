// make-video-2d 엔진 공용부 — project.json 을 읽어 장면 시간표를 세우고, 브라우저 무대를 연다.
// render.mjs(영상·그림 굽기)와 previews.mjs(선택 HTML 견본)가 함께 쓴다.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { createReadStream, existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, extname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { focusOf, cutout, prepClip, focusPath, subtitles, Unavailable } from './prep.mjs';

export const ENGINE = dirname(fileURLToPath(import.meta.url));
export const OPTIONS = JSON.parse(readFileSync(join(ENGINE, 'options.json'), 'utf8'));
export const LICENSES = JSON.parse(readFileSync(join(ENGINE, 'audio/licenses.json'), 'utf8'));
export const CACHE = join(homedir(), '.cache/make-video-2d');
/** 영상에 쓴 곡을 모아 두는 맥 음악 폴더(2026-10-17 사용자 지시) — 다음 영상의 곡 후보가 된다.
 *  ★ 곡마다 라이선스를 같은 폴더의 licenses.json 에 함께 적는다 — 파일만 있고 출처가 없으면 다시 쓸 수 없다. */
export const MUSIC_HOME = process.env.MAKE_VIDEO_MUSIC ?? join(homedir(), 'Music/make-video-2d');
export const savedLicenses = () => { const f = join(MUSIC_HOME, 'licenses.json'); return existsSync(f) ? JSON.parse(readFileSync(f, 'utf8')) : {}; };

export const RATIOS = { '9:16': [1080, 1920], '1:1': [1080, 1080], '4:5': [1080, 1350], '16:9': [1920, 1080] };
// 엔진이 스스로 띄우는 글(고지·QR 머리말·기본 단추) — 언어별 한 곳(strings.json)
const STRINGS = JSON.parse(readFileSync(join(ENGINE, 'strings.json'), 'utf8'));
export const stringsFor = (lang) => STRINGS[lang] ?? STRINGS.Eng;
const READ_CPS = 6;   // 한국어 화면 글 읽기 속도(공백 뺀 글자/초) — 쇼츠 자막은 한 번에 읽혀야 한다
// 읽기 단위 — 한글·한자·가나는 글자 하나가 1, 라틴 낱말은 낱말 하나가 2(영어 쇼츠 약 3낱말/초), 숫자·기호는 1.
// ⚠️ 글자 수로만 세면 영어 장면이 두 배로 늘어졌다(제목 5.7초 → 11.7초 · 2026-10-18 범용성 점검 실측)
const LATIN_WORD = /[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’-]*/g;
const readUnits = (s) => { const words = (s.match(LATIN_WORD) ?? []).length; return s.replace(LATIN_WORD, '').replace(/\s/g, '').length + words * 2; };
const MIN = { title: 3.4, kinetic: 2.4, image: 3.2, compare: 4.4, grid: 3.0, list: 2.4, stat: 3.6, quote: 3.8, clip: 1.0, outro: 5.5, split: 3.8, collage: 3.8, chart: 3.8, screen: 5.0, timeline: 3.0, character: 3.6 };
export const OVERLAP = 0.35, TAIL = 0.6;

/** playwright-core — 엔진 폴더에 깐 것 → 실패면 «모름»(3)으로 멈춘다 */
export async function loadChromium() {
  try { return (await import('playwright-core')).chromium; }
  catch {
    console.error(`playwright-core 가 없다 — cd ${ENGINE} && npm install`);
    process.exit(3);
  }
}

export const probe = (f, what) => execFileSync('ffprobe', ['-v', 'error', ...what, '-of', 'csv=p=0', f]).toString().trim();
export const duration = (f) => Number(probe(f, ['-show_entries', 'format=duration']));

// 2026-10-19 — 글자를 묶음 순서대로 다시 매겼다. 옛 코드(codeVersion 표식 없음)는 이 표로 번역한다
const LEGACY = { A: 'A', J: 'B', B: 'C', C: 'D', D: 'E', L: 'F', G: 'G', E: 'H', I: 'I', F: 'J', K: 'K', H: 'L' };
export const migrateCode = (code = '') => String(code).replace(/\b([A-L])(\d{1,2})\b/g, (_, l, n) => LEGACY[l] + n);
export const CODE_VERSION = 2;
/** 요약 코드(「A1-B2-C3…」) → 고른 값. C(분위기)가 D~L 의 기본값을 정하고, 코드에 적힌 것이 덮는다 */
export function decodeCode(code = '') {
  const picks = Object.fromEntries((code.match(/[A-L]\d+/g) ?? []).map((k) => [k[0], k]));
  const c = OPTIONS.C.options[picks.C ?? 'C1'];
  const pick = { A: 'A1', ...c.defaults, ...picks, C: picks.C ?? 'C1' };
  for (const [sec, key] of Object.entries(pick)) if (!OPTIONS[sec]?.options[key]) throw new Error(`요약 코드에 없는 선택지: ${key}`);
  return pick;
}

export const textOf = (sc) => [sc.tag?.text, sc.kicker, sc.head, sc.sub, sc.latin, sc.chip, sc.text, sc.by, sc.caption, sc.bubble, ...(sc.words ?? []).map((w) => (typeof w === 'object' ? w.text : w)),
  ...(sc.items ?? []).map((it) => (typeof it === 'object' ? it.text ?? it.label : it)), sc.labels?.join(' '), ...(sc.steps ?? []).map((x) => `${x.when ?? ''} ${x.text}`), ...(sc.bars ?? []).map((b) => b.label), sc.left?.label, sc.right?.label].filter(Boolean).join(' ');
export const allText = (p) => p.scenes.map(textOf).join('\n');

/** project.json → 무대 설정(cfg) + 서버가 내줄 파일 목록 */
export async function buildConfig(projectFile, { narrate, code, ratio } = {}) {
  const dir = dirname(resolve(projectFile));
  const p = JSON.parse(readFileSync(projectFile, 'utf8'));
  if (code) p.code = code;
  else if (p.code && p.codeVersion !== CODE_VERSION) { p.code = migrateCode(p.code); console.warn(`옛 모양 코드를 번역했다 → ${p.code} (project.json 에 "codeVersion": ${CODE_VERSION} 를 적으면 그대로 쓴다)`); }
  if (ratio) p.ratio = ratio;
  const pick = decodeCode(p.code);
  const A = OPTIONS.A.options[pick.A], LOOK = OPTIONS.C.options[pick.C];
  const [W, H] = RATIOS[p.ratio ?? '9:16'] ?? (() => { throw new Error(`비율은 ${Object.keys(RATIOS).join('·')} 중 하나: ${p.ratio}`); })();
  const fps = p.fps ?? 30;
  const output = p.output ?? A.output;
  const allow = new Set([ENGINE]);
  const asset = (rel) => {
    if (!rel) return rel;
    const abs = isAbsolute(rel) ? rel : resolve(dir, rel);
    if (!existsSync(abs)) throw new Error(`파일이 없다: ${rel}`);
    allow.add(abs);
    return '/@fs' + abs.split('/').map(encodeURIComponent).join('/');
  };

  const scenes = structuredClone(p.scenes ?? []);

  // ── 과금 AI 결과 잇기 — 결과 파일이 없으면 멈춘다(승인 없이 과금하지 않는다 · ai.mjs plan → 승인 → run) ──
  const { jobsOf, CATALOG } = await import('./ai.mjs');
  const aiJobs = Object.fromEntries(jobsOf(projectFile).jobs.map((j) => [j.where, j]));
  const need = (where) => {
    const j = aiJobs[where];
    if (!j?.out || !existsSync(j.out)) throw new Error(`AI 결과가 없다(${where}) — node ai.mjs plan 으로 비용을 보이고 승인받은 뒤 run 한다`);
    return j.out;
  };
  const charRef = (v) => (typeof v === 'string' && v.startsWith('char:') ? need(v) : v);
  scenes.forEach((sc, i) => {
    if (sc.ai) { sc.src = need(`scenes[${i}]`); sc.aiGenerated = true; }
    (sc.items ?? []).forEach((it, j) => { if (it?.ai) { it.src = need(`scenes[${i}].items[${j}]`); sc.aiGenerated = true; } if (typeof it?.src === 'string' && it.src.startsWith('char:')) { it.src = charRef(it.src); sc.aiGenerated = true; } });
    for (const k of ['left', 'right']) if (sc[k]?.ai) { sc[k].src = need(`scenes[${i}].${k}`); sc.aiGenerated = true; }
    for (const k of ['src', 'before', 'after']) if (typeof sc[k] === 'string' && sc[k].startsWith('char:')) { sc[k] = charRef(sc[k]); sc.aiGenerated = true; }
    if (sc.poses) { sc.poses = sc.poses.map(charRef); if (sc.poses.some((x, n) => x !== p.scenes[i].poses[n])) sc.aiGenerated = true; }
  });
  if (p.music?.ai) {
    const j = aiJobs.music;
    p.music = { file: need('music'), start: p.music.start ?? 0, title: 'AI 생성곡', author: j.model, license: CATALOG.models[j.model]?.license ?? 'AI 생성물 — 제공사 약관' };
  }
  const approved = existsSync(join(dir, 'ai/approved.json')) ? JSON.parse(readFileSync(join(dir, 'ai/approved.json'), 'utf8')) : null;
  const ending = OPTIONS.L.options[pick.L].ending;
  if (ending === 'none') { if (scenes.at(-1)?.type === 'outro') scenes.pop(); }
  else if (scenes.at(-1)?.type !== 'outro' && output !== 'still') scenes.push({ type: 'outro' });   // 카드뉴스도 마지막 장은 끝화면

  // 내레이션(선택) — 켜져 있을 때만 TTS 를 부른다(유료)
  const narration = narrate ?? p.narration ?? false;
  // ⚠️ 목소리(TTS)는 과금이다 — ai.mjs 승인 기록에 목소리가 들어 있어야 부른다
  if (narration && !approved?.voice) throw new Error('내레이션(유료 TTS) 승인이 없다 — node ai.mjs plan → 사용자 승인 → run 을 먼저 한다');
  if (narration) {
    const { synth, langCode } = await import('./tools/tts.mjs');
    const { pickModel } = await import('./ai.mjs');
    const voiceModel = pickModel('voice', { model: p.voice?.model, tier: p.voice?.tier }, p, dir).model;   // ai.mjs 계획과 같은 모델(등급)
    const vstats = { hit: 0, made: [] };
    for (const sc of scenes) if (sc.say) {
      // 장면 voice: {name, pitch} 가 있으면 그 목소리(캐릭터마다 다른 목소리 · 2026-11-08 exampled 원장·손님). 없으면 프로젝트 목소리
      sc.voiceFile = await synth(sc.say, { voice: sc.voice?.name ?? p.voice?.name, pitch: sc.voice?.pitch ?? p.voice?.pitch, mustHear: p.voice?.mustHear, cacheDir: join(CACHE, 'voice'), model: voiceModel, stats: vstats, lang: langCode(p.lang) });
      sc.voiceDur = duration(sc.voiceFile);
    }
    // 목소리 장부 — 2026-11-27 까지 엔진이 적지 않아 손으로 적었다(캐시 재사용이면 장부가 비어 verify «과금 보고» 실패). 굽기마다 한 줄: 새로 만든 초·원, 재사용 수
    if (vstats.hit + vstats.made.length) {
      const { CATALOG } = await import('./ai.mjs'); const price = CATALOG.models[voiceModel]?.price?.usd ?? 0, fx = CATALOG.fx?.KRW_per_USD ?? 1400;
      const secs = +vstats.made.reduce((a, f) => a + (existsSync(f) ? duration(f) : 0), 0).toFixed(1), lf = join(dir, 'ai/ledger.json');
      const led = existsSync(lf) ? JSON.parse(readFileSync(lf, 'utf8')) : [], sig = `narration ${vstats.made.length}줄 생성 · ${vstats.hit}줄 재사용`;
      if (vstats.made.length || !led.some((x) => x.kind === 'voice')) {   // 재사용만인 다시 굽기는 한 줄만 남긴다
        led.push({ at: new Date().toISOString(), code: approved?.code ?? null, where: sig, kind: 'voice', model: voiceModel, units: secs, unit: 'second', usd: +(secs * price).toFixed(4), krw: Math.round(secs * price * fx), out: '~/.cache/make-video-2d/voice', reused: vstats.hit });
        mkdirSync(join(dir, 'ai'), { recursive: true }); writeFileSync(lf, JSON.stringify(led, null, 2)); }
    }
  }

  // 무료 손질에서 못 한 것 — 조용히 넘기지 않고 기록에 남긴다(manifest.warnings · verify 가 «모름»으로 본다)
  const warnings = [];
  const soft = (what, fn, fallback) => { try { return fn(); } catch (e) { if (e instanceof Unavailable) { warnings.push(`${what}: ${e.message}`); return fallback; } throw e; } };
  const abs = (rel) => (isAbsolute(rel) ? rel : resolve(dir, rel));

  // 실사 클립 — 손질(보정·무음 자르기) → 낱장으로 뽑기(되감기가 정확하려면 영상 태그가 아니라 그림이어야 한다)
  for (const sc of scenes.filter((s) => s.type === 'clip')) {
    const orig = abs(sc.src);
    if (!existsSync(orig)) throw new Error(`클립이 없다: ${sc.src}`);
    sc.orig = orig;   // verify 「다른 앱 흔적」이 원본 태그를 본다(2026-11-17)
    const src = prepClip(orig, { stabilize: sc.stabilize, cutSilence: sc.cutSilence });
    const from = sc.from ?? 0, to = sc.to ?? from + Math.min(duration(src) - from, sc.cutSilence ? 60 : sc.ai ? sc.ai.seconds ?? 60 : sc.dur ?? 6);   // 끝 시각 없는 클립은 장면 길이만큼(옛 6초 고정 — 10초 장면의 뒤 4초가 멈춘 화면, 2026-12-03 ExampleC E05)   // AI 클립은 만든 길이 그대로(6초로 잘려 아바타 말이 끊겼다 · 2026-10-29)
    // 피사체 따라 자르기 — 영상 비율이 화면과 다르면(가로 영상 → 세로 화면) 기본으로 켠다
    const [vw, vh] = probe(src, ['-select_streams', 'v:0', '-show_entries', 'stream=width,height']).split(',').map(Number);
    const wider = vw / vh > W / H;
    const reframe = sc.reframe ?? Math.abs(Math.log((vw / vh) / (W / H))) > 0.15;
    const vf = reframe ? `fps=${fps},scale=${wider ? `-2:${H}` : `${W}:-2`}` : `fps=${fps},scale=${W}:${H}:force_original_aspect_ratio=increase,crop=${W}:${H}`;
    const key = createHash('sha1').update([src, statSync(src).mtimeMs, from, to, W, H, fps, reframe].join('|')).digest('hex').slice(0, 16);
    const out = join(CACHE, 'frames', key);
    if (!existsSync(join(out, 'done'))) {
      mkdirSync(out, { recursive: true });
      execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-ss', String(from), '-to', String(to), '-i', src, '-vf', vf, '-q:v', '3', join(out, '%05d.jpg')]);
      execFileSync('touch', [join(out, 'done')]);
    }
    const frames = readdirSync(out).filter((f) => f.endsWith('.jpg')).sort();
    allow.add(out);
    sc.frames = { base: '/@fs' + out.split('/').map(encodeURIComponent).join('/'), count: frames.length, fps };
    if (reframe) {
      // 초점 경로 → object-position(%) — 보이는 폭 v 일 때 초점 fx 를 가운데 두는 위치 = (fx - v/2) / (1 - v)
      const path = soft('피사체 따라 자르기', () => focusPath(frames.map((f) => join(out, f)), fps), null);
      const vis = wider ? (W / H) / (vw / vh) : 1, visH = wider ? 1 : (vw / vh) / (W / H);
      const pos = (f, v) => (v >= 0.999 ? 50 : Math.min(100, Math.max(0, ((f - v / 2) / (1 - v)) * 100)));
      sc.frames.pos = (path ?? frames.map(() => [0.5, 0.5])).map(([x, y]) => [+pos(x, vis).toFixed(1), +pos(y, visH).toFixed(1)]);
    }
    // 말소리 자막 — whisper(맥 안 · 무료). 클립 구간 안의 조각만, 클립 시작 기준 시각으로
    if (sc.subtitles) {
      const subs = soft('자동 자막', () => subtitles(src, { lang: sc.lang ?? stringsFor(p.lang ?? 'Kor').whisper }), []);
      sc.subs = subs.filter((c) => c.to > from && c.from < to).map((c) => ({ from: c.from - from, to: c.to - from, text: c.text, words: c.words.map((w) => ({ from: w.from - from, to: w.to - from, w: w.w })) }));
    }
    sc.clipFile = src; sc.clipFrom = from;
    sc.dur ??= to - from;
  }

  // 사진 — 초점이 안 적혀 있으면 얼굴 → 주목 영역 순으로 찾는다 · cutout:true 면 배경을 지운다
  for (const sc of scenes) {
    for (const k of ['src', 'before'].filter((k) => sc[k] && sc.type !== 'clip')) {
      if (!sc.focus) { const f = soft('초점 찾기', () => focusOf(abs(sc[k])), null); if (f) sc.focus = { x: +f.x.toFixed(3), y: +f.y.toFixed(3), auto: f.by }; }
    }
    if (sc.type === 'character' && sc.cutout !== false) {
      const before = sc.poses ?? [];
      sc.poses = before.map((f) => {
        const a = abs(f), dst = join(CACHE, 'cutout', createHash('sha1').update(a + statSync(a).mtimeMs).digest('hex').slice(0, 16) + '.png');
        mkdirSync(dirname(dst), { recursive: true });
        return existsSync(dst) || soft('배경 지우기', () => cutout(a, dst), null) ? dst : a;
      });
      // bg(배경 그림) 위에 흰 배경 그림이 그대로 올라가면 흰 상자가 보인다 — 배경을 못 지웠으면 «모름»으로 남긴다(2026-11-08)
      if (sc.bg && sc.poses.some((f, k) => f === abs(before[k]))) warnings.push('배경 그림(bg)이 있는데 캐릭터 그림의 배경을 못 지웠다 — 흰 상자가 보일 수 있다(Vision 필요)');
    }
    if (sc.cutout && sc.src) {
      const dst = join(CACHE, 'cutout', createHash('sha1').update(abs(sc.src) + statSync(abs(sc.src)).mtimeMs).digest('hex').slice(0, 16) + '.png');
      mkdirSync(dirname(dst), { recursive: true });
      if (existsSync(dst) || soft('배경 지우기', () => cutout(abs(sc.src), dst), null)) { sc.src = dst; sc.fit = 'contain'; }
    }
    if (sc.type === 'grid' || sc.type === 'collage') for (const it of sc.items ?? []) if (!it.focus && it.src) { const f = soft('초점 찾기', () => focusOf(abs(it.src)), null); if (f) it.focus = { x: f.x, y: f.y }; }
  }

  const Kopt = OPTIONS.K.options[pick.K] ?? {};
  const speed = Kopt.speed ?? 1;
  // K 리듬 곡선(2026-10-19 · K8~K11·K16·K17·K20) — 장면 번호에 따라 배수가 달라진다. 끝화면은 세지 않는다
  const bodyN = scenes.filter((s) => s.type !== 'outro').length;
  const factorAt = (i) => { const c = Kopt.curve, last = bodyN - 1, p = last > 0 ? i / last : 0; if (!c || scenes[i].type === 'outro') return 1;
    return c === 'hookFast' ? (i === 0 ? 0.7 : 1) : c === 'hookSlow' ? (i === 0 ? 1.4 : 1) : c === 'tailSlow' ? (i === last ? 1.3 : 1) : c === 'midSlow' ? (i === Math.floor(last / 2) && bodyN > 2 ? 1.3 : 1)
      : c === 'accel' ? 1.2 - 0.4 * p : c === 'decel' ? 0.8 + 0.4 * p : c === 'alternate' ? (i % 2 === 0 ? 0.85 : 1.15) : 1; };
  // 시간표 — 장면 길이는 «화면 글을 읽는 시간»(또는 말 길이)이 정한다. 문구를 바꾸면 길이가 따라간다.
  const fadeOut = output === 'video' ? (p.fadeOut ?? 1.2) : 0;
  let t = 0;
  for (const [idx, sc] of scenes.entries()) {
    const n = readUnits(textOf(sc)), sp = speed * factorAt(idx);
    const extra = sc.type === 'timeline' ? 0.5 * (sc.steps?.length ?? 0) : sc.type === 'chart' ? 0.3 * (sc.bars?.length ?? 0) : sc.type === 'list' ? 0.5 * (sc.items?.length ?? 0) : sc.type === 'grid' ? 0.22 * (sc.items?.length ?? 0) : sc.type === 'kinetic' ? 0.4 * (sc.words?.length ?? 0) : 0;
    const read = n ? 0.8 + n / READ_CPS + TAIL : 0;
    sc.start = Math.max(0, t);
    // K 속도 — 글 읽는 시간·최소 길이에 곱한다(말 길이는 곱하지 않는다 — 말이 잘린다)
    sc.dur = sc.dur ?? Math.max((MIN[sc.type] ?? 3) * sp, (read + extra) * sp, sc.voiceDur ? 0.6 + sc.voiceDur + TAIL : 0);
    if (sc === scenes.at(-1)) sc.dur += fadeOut;
    t = sc.start + sc.dur - (sc.overlap ?? Kopt.overlap ?? OVERLAP);   // K12·K13… 겹침은 K 가 정한다(장면에 적은 것이 먼저)
  }
  const total = scenes.length ? scenes.at(-1).start + scenes.at(-1).dur : 0;

  // 그림 경로를 서버 주소로
  for (const sc of scenes) {
    for (const k of ['src', 'before', 'after']) if (sc[k] && sc.type !== 'clip') sc[k] = asset(sc[k]);
    if (sc.type === 'grid' || sc.type === 'collage') for (const it of sc.items ?? []) it.src = asset(it.src);
    if (sc.type === 'split') for (const side of [sc.left, sc.right]) if (side?.src) side.src = asset(side.src);
    if (sc.type === 'character') { sc.poses = (sc.poses ?? []).map((f) => asset(f)); if (sc.bg) sc.bg = asset(sc.bg); }   // bg — 캐릭터 장면 뒤에 깔 배경 그림(2026-11-08)
  }
  // AI 고지 — AI 로 만든 것이 보이는 장면에는 끌 수 없는 고지를 붙인다(장면 id 로 지정)
  const aiScenes = scenes.filter((sc) => sc.aiGenerated);
  aiScenes.forEach((sc, k) => { sc.id ??= `ai${k}`; });
  // 모든 장면('*')에 켜지는 고지가 이미 있으면 그 고지가 AI 장면도 덮는다 — 자동 고지를 또 붙이면 두 줄로 겹친다(2026-11-09 exampled 4편 실측).
  // 이미 있는 고지는 그 프로젝트가 적은 AI 고지다(편 변환 도구가 시리즈 disclosure 를 넣는다). 없으면 지금처럼 자동 고지를 붙인다
  const allCovered = (p.notices ?? []).some((n) => (n.scenes ?? ['*']).includes('*'));
  if (aiScenes.length && !allCovered) (p.notices ??= []).push({ text: stringsFor(p.lang ?? 'Kor').aiNotice, scenes: aiScenes.map((sc) => sc.id) });
  // H5 QR — contact.link 를 QR 그림으로(qrencode · 맥 안 · 무료)
  if (/qr/.test(OPTIONS.L.options[pick.L].ending)) {   // L5 · L6 연락처+QR · L7 로고+QR
    const link = p.contact?.link;
    if (!link) throw new Error('QR 끝화면인데 contact.link(연결할 주소)가 없다');
    const qf = join(CACHE, 'qr', createHash('sha1').update(link).digest('hex').slice(0, 16) + '.png');
    mkdirSync(dirname(qf), { recursive: true });
    if (!existsSync(qf)) { try { execFileSync('qrencode', ['-o', qf, '-s', '16', '-m', '1', link], { stdio: 'pipe' }); }
      catch (e) { throw new Error(e.code === 'ENOENT' ? 'QR 끝화면에는 qrencode 가 필요하다 — brew install qrencode (또는 QR 없는 끝화면을 고른다)' : 'QR 을 못 만들었다: ' + e.message); } }
    p.contact = { ...p.contact, qr: { ...(p.contact.qr ?? {}), img: asset(qf), label: p.contact.qr?.label ?? link.replace(/^https?:\/\//, ''), head: p.contact.qr?.head ?? stringsFor(p.lang ?? 'Kor').qrHead } };
  }
  const tokens = { 't-scene': `${(0.55 * speed).toFixed(2)}s`, ...OPTIONS.D.options[pick.D].tokens, ...OPTIONS.E.options[pick.E].tokens, ...OPTIONS.I.options[pick.I].tokens, ...(pick.D === 'D6' && p.palette ? p.palette : {})   /* 브랜드 색은 D6 을 골랐을 때만 — 전에는 palette 가 있으면 다른 색 선택을 덮었다(2026-10-18) */ };
  const cfg = {
    look: LOOK.look, font: pick.E, caption: OPTIONS.H.options[pick.H].caption, transition: OPTIONS.J.options[pick.J].transition,
    deco: OPTIONS.G.options[pick.G].deco, frame: OPTIONS.F.options[pick.F].frame, speed, ending, tokens, lang: p.lang ?? 'Kor', strings: stringsFor(p.lang ?? 'Kor'), badge: p.badge ?? true, safe: p.safe ?? (output === 'video'), safeMargins: !!p.safeMargins, noticePos: p.noticePos ?? '', legible: !!p.legible, badgeTextOnly: !!p.badgeTextOnly,   // badgeTextOnly — 작은 로고를 글 장면에만(2026-11-09 exampled)
      // legible — 배경과 상관없이 글이 읽히게(2026-11-09 exampled 사용자 결정)
      // noticePos 'bottom' — 고지를 화면 맨 아래 한 줄로 고정(2026-11-09 exampled 사용자 결정)
      // safeMargins — 세로 안전 여백(위 16%·아래 18% — 검사 기준, CSS 는 여유를 두어 위 20vh)을 엄격히(글 위치 조정 + 위반이면 render 배치 검사 실패)
    brand: { ...p.brand, logo: asset(p.brand?.logo), logoMono: asset(p.brand?.logoMono ?? p.brand?.logo) },
    contact: p.contact ?? {}, notices: p.notices ?? [],
    timeline: scenes.map(({ voiceFile, clipFile, ...s }) => s), total, fadeOut,
  };
  return { p, dir, pick, W, H, fps, output, cfg, scenes, allow, narration, warnings };
}

/** 무대를 연다 — 엔진 폴더(/)와 허락된 파일(/@fs/절대경로)만 내준다 */
export async function openStage({ W, H, cfg, allow }) {
  const MIME = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.ttf': 'font/ttf', '.webp': 'image/webp', '.svg': 'image/svg+xml' };
  const ok = (f) => [...allow].some((a) => f === a || f.startsWith(a + '/'));
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const f = path.startsWith('/@fs/') ? path.slice(4) : resolve(ENGINE, '.' + path);
    if (!ok(f) || !existsSync(f) || !statSync(f).isFile()) { res.writeHead(404).end(); return; }
    res.writeHead(200, { 'content-type': MIME[extname(f).toLowerCase()] ?? 'application/octet-stream' });
    createReadStream(f).pipe(res);
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const chromium = await loadChromium();
  const browser = await chromium.launch();
  const close = async () => { await browser.close(); server.close(); };
  // ★ 무대를 세우다 실패해도 브라우저·작은 서버를 닫는다 — 안 닫으면 쌓여서, 기획 화면 서버가 카드 6장 뒤 멈췄다(2026-10-29 실측)
  try {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${server.address().port}/index.html`);
  const info = await page.evaluate(async (c) => {
    const r = await window.buildStage(c);
    const imgs = [...document.querySelectorAll('img')].map((i) => i.src).filter(Boolean);
    const bgs = [...document.querySelectorAll('.layer,.img')].map((e) => (e.style.backgroundImage.match(/url\("(.+)"\)/) ?? [])[1]).filter(Boolean);
    await Promise.all([...imgs, ...bgs].map((s) => new Promise((ok, no) => { const i = new Image(); i.onload = ok; i.onerror = () => no(new Error('그림을 못 읽었다: ' + s)); i.src = s; })));
    await document.fonts.ready;
    return r;
  }, cfg);
  if (errors.length) throw new Error('무대 오류: ' + errors.join(' / '));
  return { page, info, close };
  } catch (e) { await close(); throw e; }
}

export async function shoot(page, t, opts = {}) {
  await page.evaluate((s) => window.seek(s), t);
  return page.screenshot(opts);
}
