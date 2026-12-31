// 무료 손질 — 맥 안의 도구(ffmpeg · whisper · macOS Vision)만 쓴다. 과금 0.
//
// lib.mjs 가 장면 설정을 보고 부른다(직접 부를 수도 있다):
//   node prep.mjs focus <그림>                       초점 상자(얼굴 → 주목 영역 → 가운데)
//   node prep.mjs cutout <그림> <출력.png>           배경 지우기(피사체 오려내기)
//   node prep.mjs clip <영상> [--stabilize] [--cut-silence]   손질한 사본 경로를 찍는다
//   node prep.mjs subs <영상> [--lang ko]           말소리 → 자막 조각(JSON)
// ★ 결과는 전부 ~/.cache/make-video-2d 에 해시 이름으로 둔다 — 같은 입력이면 다시 계산하지 않는다.
// ★ 못 하는 환경이면(Vision 컴파일 실패·whisper 없음) 종료코드 3(모름)으로 알린다 — 조용히 건너뛰지 않는다.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync, realpathSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const CACHE = join(homedir(), '.cache/make-video-2d');
const BIN = join(CACHE, 'bin/vision');
export class Unavailable extends Error {}

const key = (...parts) => createHash('sha1').update(parts.join('|')).digest('hex').slice(0, 16);
const fileKey = (f) => `${f}|${statSync(f).mtimeMs}|${statSync(f).size}`;
const run = (cmd, args, opts = {}) => execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 1 << 28, ...opts }).toString();
const has = (bin) => { try { run('which', [bin]); return true; } catch { return false; } };
const dur = (f) => Number(run('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]));

/** macOS Vision 도구 — 처음 한 번 컴파일한다(소스가 바뀌면 다시) */
export function visionBin() {
  const src = join(HERE, 'tools/vision.swift');
  if (existsSync(BIN) && statSync(BIN).mtimeMs > statSync(src).mtimeMs) return BIN;
  if (process.platform !== 'darwin' || !has('swiftc')) throw new Unavailable('macOS Vision 을 쓸 수 없다(맥·swiftc 필요)');
  mkdirSync(dirname(BIN), { recursive: true });
  run('swiftc', ['-O', src, '-o', BIN]);
  return BIN;
}

export function focusOf(img) {
  const f = join(CACHE, 'focus', key(fileKey(img)) + '.json');
  if (existsSync(f)) return JSON.parse(readFileSync(f, 'utf8'));
  const r = JSON.parse(run(visionBin(), ['focus', img]));
  mkdirSync(dirname(f), { recursive: true });
  writeFileSync(f, JSON.stringify(r));
  return r;
}

export function cutout(img, out) {
  try { run(visionBin(), ['cutout', img, out]); return out; }
  catch (e) { if (e.status === 3) throw new Unavailable('이 맥에서는 배경 지우기를 못 한다(macOS 14 이상 필요)'); throw e; }
}

/** 영상 손질 사본 — 흔들림 보정(vidstab 두 번) · 말 없는 구간 잘라내기. 둘 다 원본은 건드리지 않는다. */
export function prepClip(src, { stabilize = false, cutSilence = false } = {}) {
  if (!stabilize && !cutSilence) return src;
  const out = join(CACHE, 'clips', key(fileKey(src), stabilize, cutSilence) + '.mp4');
  if (existsSync(out)) return out;
  mkdirSync(dirname(out), { recursive: true });
  let cur = src;
  if (cutSilence) {
    // 0.6초 넘는 무음(-32dB 아래)을 찾아 그 사이만 남긴다 — 말 앞뒤로 0.15초씩 여유
    const log = (() => { try { return run('sh', ['-c', 'ffmpeg -hide_banner -nostats -i "$0" -af silencedetect=n=-32dB:d=0.6 -f null - 2>&1', cur]); } catch (e) { return String(e.stdout ?? ''); } })();
    const starts = [...log.matchAll(/silence_start: ([\d.]+)/g)].map((m) => +m[1]);
    const ends = [...log.matchAll(/silence_end: ([\d.]+)/g)].map((m) => +m[1]);
    const total = dur(cur), keep = [];
    let t = 0;
    starts.forEach((s, i) => { if (s - t > 0.2) keep.push([Math.max(0, t - 0.15), s + 0.15]); t = ends[i] ?? total; });
    if (total - t > 0.2) keep.push([Math.max(0, t - 0.15), total]);
    if (keep.length && keep.length < 200) {
      // ⚠️ select/aselect 로 거르면 소리가 안 줄어 영상과 어긋났다(2026-10-17 실측 6.9s 대 8.3s) — 구간마다 함께 잘라 잇는다
      const parts = keep.map(([a, b], i) => `[0:v]trim=${a.toFixed(3)}:${b.toFixed(3)},setpts=PTS-STARTPTS[v${i}];[0:a]atrim=${a.toFixed(3)}:${b.toFixed(3)},asetpts=PTS-STARTPTS[a${i}]`);
      const fc = `${parts.join(';')};${keep.map((_, i) => `[v${i}][a${i}]`).join('')}concat=n=${keep.length}:v=1:a=1[v][a]`;
      const tmp = out.replace('.mp4', '.cut.mp4');
      run('ffmpeg', ['-loglevel', 'error', '-y', '-i', cur, '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', tmp]);
      cur = tmp;
    }
  }
  if (stabilize) {
    // vidstab 필터는 기본 ffmpeg 에 없다 — 옆에 깔린 전체 판(brew ffmpeg-full · 경로에 안 잡힌다)을 찾아 쓰고, 그것도 없으면 «모름»(2026-12-31 실측)
    const has = (bin) => { try { return /vidstabdetect/.test(run(bin, ['-hide_banner', '-filters'])); } catch { return false; } };
    const ff = [process.env.FFMPEG_FULL, 'ffmpeg', '/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg', '/usr/local/opt/ffmpeg-full/bin/ffmpeg'].find((x) => x && has(x));
    if (!ff) throw new Unavailable('vidstab 필터가 든 ffmpeg 가 없다 — 흔들림 보정을 못 한다(brew install ffmpeg-full)');
    const trf = out.replace('.mp4', '.trf');
    run(ff, ['-loglevel', 'error', '-y', '-i', cur, '-vf', `vidstabdetect=shakiness=6:result=${trf}`, '-f', 'null', '-']);
    run(ff, ['-loglevel', 'error', '-y', '-i', cur, '-vf', `vidstabtransform=input=${trf}:smoothing=20:zoom=4,unsharp=5:5:0.6`, '-c:v', 'libx264', '-crf', '18', '-c:a', 'copy', out]);
    rmSync(trf, { force: true });
  } else run('ffmpeg', ['-loglevel', 'error', '-y', '-i', cur, '-c', 'copy', out]);
  if (cur !== src) rmSync(cur, { force: true });
  return out;
}

/** 프레임 묶음의 초점 경로 — 1초에 두 장만 재고 사이를 잇는다, 흔들리지 않게 이동 평균 */
export function focusPath(frames, fps) {
  const step = Math.max(1, Math.round(fps / 2));
  const picks = frames.filter((_, i) => i % step === 0);
  const out = [];
  for (let i = 0; i < picks.length; i += 40) out.push(...run(visionBin(), ['boxes', ...picks.slice(i, i + 40)]).trim().split('\n').map((l) => JSON.parse(l || '{}')));
  const xs = out.map((b) => b.x ?? 0.5), ys = out.map((b) => b.y ?? 0.5);
  const smooth = (a) => a.map((_, i) => { const w = a.slice(Math.max(0, i - 3), i + 4); return w.reduce((s, v) => s + v, 0) / w.length; });
  const sx = smooth(xs), sy = smooth(ys);
  return frames.map((_, i) => { const k = Math.min(sx.length - 1, i / step), a = Math.floor(k), b = Math.min(sx.length - 1, a + 1), f = k - a; return [sx[a] + (sx[b] - sx[a]) * f, sy[a] + (sy[b] - sy[a]) * f]; });
}

/** 말소리 → 자막 조각 [{from,to,text,words:[{from,to,w}]}] — whisper.cpp(맥 안 · 무료) */
export function subtitles(src, { lang = 'ko', maxChars = 12 } = {}) {   // 한 번에 12자 — 세로 화면 한 줄에 읽히는 양
  const model = process.env.WHISPER_MODEL ?? join(homedir(), '.cache/whisper-models/ggml-large-v3-turbo.bin');
  if (!has('whisper-cli') || !existsSync(model)) throw new Unavailable('whisper-cli 또는 모델이 없다 — 자동 자막을 못 만든다');
  const out = join(CACHE, 'subs', key(fileKey(src), lang, maxChars));
  if (existsSync(out + '.json')) return JSON.parse(readFileSync(out + '.json', 'utf8'));
  mkdirSync(dirname(out), { recursive: true });
  const wav = out + '.wav';
  run('ffmpeg', ['-loglevel', 'error', '-y', '-i', src, '-vn', '-ac', '1', '-ar', '16000', '-af', 'afftdn', wav]);
  run('whisper-cli', ['-m', model, '-l', lang, '-ml', '1', '-sow', '-oj', '-of', out + '.w', '-np', wav]);
  const words = JSON.parse(readFileSync(out + '.w.json', 'utf8')).transcription
    .map((s) => ({ from: s.offsets.from / 1000, to: s.offsets.to / 1000, w: s.text })).filter((x) => x.w.trim());
  const chunks = [];
  let cur = null;
  for (const w of words) {
    const gap = cur ? w.from - cur.to : 0;
    const text = cur ? (cur.text + w.w).trim() : w.w.trim();
    if (!cur || gap > 0.6 || text.replace(/\s/g, '').length > maxChars || /[.?!。]$/.test(cur.text)) { cur = { from: w.from, to: w.to, text: w.w.trim(), words: [] }; chunks.push(cur); }
    else { cur.text = text; cur.to = w.to; }
    cur.words.push(w);
  }
  rmSync(wav, { force: true }); rmSync(out + '.w.json', { force: true });
  writeFileSync(out + '.json', JSON.stringify(chunks));
  return chunks;
}

// ── 직접 부르기 ──────────────────────────────
// 직접 실행 판정 — 스킬 폴더가 심볼릭 링크(~/.claude/skills → dotfiles)면 argv[1] 과 import.meta.url 이 달라 명령이 «조용히» 아무 일도 안 했다(종료코드 0 · 2026-10-19 실측). 실제 경로로 견준다
if (realpathSync(process.argv[1] ?? '') === realpathSync(fileURLToPath(import.meta.url))) {
  const [cmd, a, b] = process.argv.slice(2);
  const flag = (k) => process.argv.includes(k);
  try {
    if (cmd === 'focus') console.log(JSON.stringify(focusOf(a)));
    else if (cmd === 'cutout') console.log(cutout(a, b));
    else if (cmd === 'clip') console.log(prepClip(a, { stabilize: flag('--stabilize'), cutSilence: flag('--cut-silence') }));
    else if (cmd === 'subs') console.log(JSON.stringify(subtitles(a, { lang: process.argv.includes('--lang') ? process.argv[process.argv.indexOf('--lang') + 1] : 'ko' }), null, 1));
    else { console.error('쓰는 법: node prep.mjs focus|cutout|clip|subs …'); process.exit(1); }
  } catch (e) { console.error(e.message); process.exit(e instanceof Unavailable ? 3 : 1); }
}
