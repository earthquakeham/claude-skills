// 참고 영상 분석 — 숫자와 그림만 뽑는다. 문구·그림·음원은 가져다 쓰지 않는다(모방 금지).
//
//   node tools/refscan.mjs <영상파일> --out <폴더>
//   node tools/refscan.mjs <링크> --out <폴더> --allow-download     # ★ 링크는 사용자가 내려받기를 허락한 뒤에만
//
// 결과: <폴더> 안에 report.json · frames/(장면마다 1장) · 장면 접촉 시트 그림
// 재는 것: 길이·화면비 · 장면 수·장면 길이(scdet) · 화면 글 자리·양(macOS Vision) · 말소리 유무·빠르기(whisper) · 색 경향
// ★ 말소리는 글자 수와 시간만 남긴다 — 받아쓴 문장은 파일에 남기지 않는다.
// ★ 못 잰 항목은 null + reason 으로 남긴다(«모름»). 0 으로 채우지 않는다. 글·말소리를 못 재면 종료코드 3.
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { visionBin } from '../prep.mjs';
import { contact } from './sheet.mjs';

const run = (cmd, args) => execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 1 << 28 }).toString();
const r1 = (x) => Math.round(x * 10) / 10, r2 = (x) => Math.round(x * 100) / 100;
const WHISPER_MODEL = process.env.WHISPER_MODEL ?? join(homedir(), '.cache/whisper-models/ggml-large-v3-turbo.bin');
const MAX_FRAMES = 24;
// whisper 가 음악만 있는 구간에 지어내는 흔한 문구(2026-10-29 실측 «Thank you.»)
const HALLU = /^(\s*(thank you|thanks for watching|you|시청해\s*주셔서\s*감사합니다|감사합니다|구독과\s*좋아요[^.!]*|MBC\s*뉴스[^.!]*)\s*[.!]?)+\s*$/i;
const IMG_EXT = '.jpg', SHEET = 'sheet' + '.png';

function fetchRef(url, out) {
  const dir = join(out, 'source'); mkdirSync(dir, { recursive: true });
  run('yt-dlp', ['--no-playlist', '-f', 'bv*[height<=1080]+ba/b[height<=1080]/b', '--merge-output-format', 'mp4', '-o', join(dir, 'ref.%(ext)s'), url]);
  const f = readdirSync(dir).find((x) => x.startsWith('ref.'));
  if (!f) throw new Error('내려받기 실패: ' + url);
  return join(dir, f);
}

function info(file) {
  const j = JSON.parse(run('ffprobe', ['-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height', '-of', 'json', file]));
  const v = j.streams.find((s) => s.codec_type === 'video');
  if (!v) throw new Error('영상 줄기가 없다: ' + file);
  const g = (a, b) => (b ? g(b, a % b) : a), d = g(v.width, v.height);
  return { duration: Number(j.format.duration), width: v.width, height: v.height, ratio: `${v.width / d}:${v.height / d}`, hasAudio: j.streams.some((s) => s.codec_type === 'audio') };
}

// ffmpeg 는 정상 종료해도 기록을 stderr 로 낸다 — spawnSync 로 stderr 를 늘 읽는다
function cuts(file, threshold = 8) {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-i', file, '-vf', `scdet=threshold=${threshold}`, '-an', '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 1 << 28 });
  if (r.status !== 0) throw new Error('장면 전환을 못 쟀다: ' + String(r.stderr).split('\n').slice(-3).join(' '));
  return [...r.stderr.matchAll(/lavfi\.scd\.time:\s*([\d.]+)/g)].map((m) => Number(m[1]));
}

// 부드럽게 바뀌는 모션 영상은 scdet 가 못 잡는다(2026-10-29 실측 — 눈썹연구소 브랜드 필름 42초에서 기준값 2로도 0개).
// 그때는 0.5초마다 작은 회색 그림을 뽑아 앞 그림과의 차이가 튀는 곳을 장면 경계로 본다.
function diffCuts(file, duration) {
  const W = 36, H = 64, fps = 2;
  const raw = execFileSync('ffmpeg', ['-loglevel', 'error', '-i', file, '-vf', `fps=${fps},scale=${W}:${H},format=gray`, '-f', 'rawvideo', '-'], { maxBuffer: 1 << 28 });
  const n = Math.floor(raw.length / (W * H)), d = [];
  for (let i = 1; i < n; i++) { let s = 0; for (let k = 0; k < W * H; k++) s += Math.abs(raw[i * W * H + k] - raw[(i - 1) * W * H + k]); d.push(s / (W * H)); }
  const med = [...d].sort((a, b) => a - b)[Math.floor(d.length / 2)] ?? 0, T = Math.max(4, med * 3);
  const out = [];
  d.forEach((v, i) => { const t = (i + 1) / fps; if (v > T && v >= (d[i - 1] ?? 0) && v >= (d[i + 1] ?? 0) && (!out.length || t - out.at(-1) >= 1.5) && t < duration - 0.5) out.push(t); });
  return out;
}

// 장면마다 가운데 한 장
function frames(file, scenes, out) {
  const dir = join(out, 'frames'); rmSync(dir, { recursive: true, force: true }); mkdirSync(dir, { recursive: true });
  const step = Math.max(1, Math.ceil(scenes.length / MAX_FRAMES));
  return scenes.filter((_, i) => i % step === 0).map((s) => {
    const f = join(dir, String(s.n).padStart(2, '0') + IMG_EXT);
    run('ffmpeg', ['-loglevel', 'error', '-y', '-ss', String(r2((s.start + s.end) / 2)), '-i', file, '-frames:v', '1', '-vf', "scale='min(1080,iw)':-2", f]);
    return { n: s.n, file: f };
  });
}

function colorOf(img) {
  const b = execFileSync('ffmpeg', ['-loglevel', 'error', '-i', img, '-vf', 'scale=1:1:flags=area', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']);
  const [r, g, bl] = b, mx = Math.max(r, g, bl), mn = Math.min(r, g, bl);
  return { hex: '#' + [r, g, bl].map((x) => x.toString(16).padStart(2, '0')).join(''), light: r2((mx + mn) / 510), sat: r2(mx ? (mx - mn) / mx : 0) };
}

function textOnScreen(shots) {
  let rows;
  try { rows = run(visionBin(), ['text', ...shots.map((s) => s.file)]).trim().split('\n').map((l) => JSON.parse(l || '{}')); }
  catch (e) { return { value: null, reason: '글자 인식을 못 했다(모름): ' + e.message.split('\n')[0] }; }
  const per = rows.map((r, i) => ({ n: shots[i].n, chars: r.chars ?? 0, area: r2(r.area ?? 0), y: r.boxes?.length ? r2(r.boxes.reduce((a, b) => a + (b.y + b.h / 2) * b.t, 0) / Math.max(1, r.boxes.reduce((a, b) => a + b.t, 0))) : null }));
  const withText = per.filter((p) => p.chars >= 4);
  const ys = withText.map((p) => p.y).filter((y) => y != null);
  const band = (y) => (y < 0.34 ? '위' : y > 0.66 ? '아래' : '가운데');
  const top = (a) => Object.entries(a.reduce((m, k) => ((m[k] = (m[k] ?? 0) + 1), m), {})).sort((x, y) => y[1] - x[1])[0]?.[0] ?? null;
  return { value: {
    share: r2(withText.length / Math.max(1, per.length)),
    avgChars: Math.round(withText.reduce((a, p) => a + p.chars, 0) / Math.max(1, withText.length)),
    avgArea: r2(withText.reduce((a, p) => a + p.area, 0) / Math.max(1, withText.length)),
    position: top(ys.map(band)),
    perScene: per,
  } };
}

const DUR = { v: 0 };
function speech(file, hasAudio, out) {
  if (!hasAudio) return { value: { present: false, note: '소리 줄기 없음' } };
  if (!existsSync(WHISPER_MODEL)) return { value: null, reason: 'whisper 모델이 없다(모름): ' + WHISPER_MODEL };
  const wav = join(out, '.speech.wav'), base = join(out, '.speech');
  try {
    run('ffmpeg', ['-loglevel', 'error', '-y', '-i', file, '-vn', '-ac', '1', '-ar', '16000', wav]);
    run('whisper-cli', ['-m', WHISPER_MODEL, '-l', 'auto', '-np', '-oj', '-of', base, '-f', wav]);
    const j = JSON.parse(readFileSync(base + '.json', 'utf8'));
    const segs = (j.transcription ?? []).map((s) => ({ a: s.offsets.from / 1000, b: s.offsets.to / 1000, n: s.text.replace(/[\s.,!?…·'"()\[\]-]/g, '').length, t: s.text.trim() }))
      .filter((s) => s.n > 0 && !/^[\[(（♪].*[\])）♪]$/.test(s.t) && !HALLU.test(s.t));   // [음악]·(박수) · 음악 구간 헛받아쓰기는 말이 아니다
    const secs = segs.reduce((a, s) => a + (s.b - s.a), 0), chars = segs.reduce((a, s) => a + s.n, 0);
    const cps = secs ? chars / secs : 0;
    // 초당 2자보다 느리면 «말소리 없음(음악)» — 사람 말은 초당 4자 이상이다. 음악을 말로 잘못 받아쓴 것으로 본다
    return { value: { present: chars >= 6 && cps >= 2, language: j.result?.language ?? null, speechSeconds: r1(secs), chars, charsPerSec: secs ? r1(chars / secs) : null } };
  } catch (e) { return { value: null, reason: '받아쓰기 실패(모름): ' + String(e.message).split('\n')[0] }; }
  finally { for (const f of [wav, base + '.json']) rmSync(f, { force: true }); }
}

// 숫자 → 기획에 쓸 제안 문장(사용자가 따를 것을 고른다)
function suggest(r) {
  const s = [];
  s.push({ key: 'length', label: `길이 ${Math.round(r.duration)}초`, value: Math.round(r.duration) });
  s.push({ key: 'ratio', label: `화면비 ${r.ratio}`, value: r.ratio });
  const pace = r.scenes.count <= 1 ? '모름(장면 경계를 못 찾았다)' : r.scenes.avg < 1.5 ? '빠름' : r.scenes.avg <= 3 ? '보통' : '느림';
  s.push({ key: 'pace', label: `장면 ${r.scenes.count}개 · 평균 ${r.scenes.avg}초 → 속도 «${pace}»`, value: { count: r.scenes.count, avg: r.scenes.avg, pace } });
  const t = r.text?.value;
  if (t) s.push({ key: 'subtitle', label: t.share < 0.2 ? '화면 글 거의 없음 → 자막 적게' : `장면 ${Math.round(t.share * 100)}%에 글 · 평균 ${t.avgChars}자 · 주로 ${t.position ?? '?'} → 자막 ${t.avgChars > 25 ? '많이' : '보통'}`, value: { share: t.share, avgChars: t.avgChars, position: t.position } });
  const v = r.speech?.value;
  if (v) s.push({ key: 'narration', label: v.present ? `말소리 있음 · 초당 ${v.charsPerSec}자 → 내레이션 ${v.charsPerSec > 6 ? '빠르게' : '보통 빠르기'}` : '말소리 없음 → 음악·글 중심', value: v });
  const c = r.color;
  s.push({ key: 'color', label: `색 경향 ${c.hex} · 밝기 ${c.light} · 채도 ${c.sat} → ${c.light > 0.6 ? '밝은' : c.light < 0.35 ? '어두운' : '중간 밝기'} ${c.sat > 0.35 ? '선명한' : '차분한'} 색`, value: { hex: c.hex, light: c.light, sat: c.sat } });
  return s;
}

export async function refscan(input, out, { allowDownload = false } = {}) {
  mkdirSync(out, { recursive: true });
  const isUrl = /^https?:\/\//i.test(input);
  if (isUrl && !allowDownload) { const e = new Error('링크는 사용자 허락 뒤 --allow-download 로만 받는다'); e.code = 2; throw e; }
  const file = isUrl ? fetchRef(input, out) : resolve(input);
  const meta = info(file);
  DUR.v = meta.duration;
  let at = cuts(file), method = 'scdet';
  if (at.length < meta.duration / 12) { at = diffCuts(file, meta.duration); method = 'frame-diff'; }   // 12초에 한 번도 못 잡으면 부드러운 전환으로 본다
  const bounds = [0, ...at.filter((t) => t > 0.2 && t < meta.duration - 0.2), meta.duration];
  const list = bounds.slice(1).map((b, i) => ({ n: i + 1, start: r2(bounds[i]), end: r2(b), len: r2(b - bounds[i]) }));
  const lens = list.map((s) => s.len).sort((a, b) => a - b);
  const shots = frames(file, list, out);
  const colors = shots.map((s) => colorOf(s.file));
  const mean = (k) => colors.reduce((a, c) => a + c[k], 0) / colors.length;
  const report = {
    source: isUrl ? input : file, measuredAt: new Date().toISOString(),
    duration: r1(meta.duration), ratio: meta.ratio, size: `${meta.width}x${meta.height}`,
    scenes: { method, count: list.length, avg: r1(meta.duration / list.length), median: r1(lens[Math.floor(lens.length / 2)]), shortest: r1(lens[0]), longest: r1(lens.at(-1)), list },
    text: textOnScreen(shots),
    speech: speech(file, meta.hasAudio, out),
    color: { hex: colors[Math.floor(colors.length / 2)].hex, light: r2(mean('light')), sat: r2(mean('sat')), perScene: colors.map((c, i) => ({ n: shots[i].n, ...c })) },
  };
  report.suggestions = suggest(report);
  report.sheet = (await contact(shots.map((s) => s.file), join(out, SHEET), { cols: Math.min(6, Math.max(3, Math.ceil(Math.sqrt(shots.length)))), title: `참고 영상 장면 ${list.length}개 (${r1(meta.duration)}초)` })).out;
  writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 1));
  return report;
}

if (process.argv[1]?.endsWith('tools/refscan.mjs')) {
  const a = process.argv.slice(2);
  const oi = a.indexOf('--out'), out = oi >= 0 ? resolve(a[oi + 1]) : null;
  const input = a.find((x, i) => !x.startsWith('--') && a[i - 1] !== '--out');
  if (!input || !out) { console.error('쓰는 법: refscan.mjs <영상|링크> --out <폴더> [--allow-download]'); process.exit(1); }
  try {
    const r = await refscan(input, out, { allowDownload: a.includes('--allow-download') });
    for (const s of r.suggestions) console.log('· ' + s.label);
    for (const k of ['text', 'speech']) if (r[k]?.value === null) console.log(`? ${k}: ${r[k].reason}`);
    console.log(`→ ${join(out, 'report.json')} · ${r.sheet}`);
    process.exit(r.text?.value === null || r.speech?.value === null ? 3 : 0);
  } catch (e) { console.error('✗ ' + e.message); process.exit(e.code === 2 ? 2 : 1); }
}
