#!/usr/bin/env node
// make-video-edit 엔진 — 찍은 영상을 자르고 · 손질하고 · 이어 mp4 한 편으로 낸다. 맥 안의 ffmpeg 만 쓴다(0원).
//   node edit.mjs <edit.json>            # 굽기 → 검사   0 통과 · 1 실패 · 3 모름
//   node edit.mjs <edit.json> --plan     # 굽지 않고 구간표와 전체 길이만
//   node edit.mjs --selftest             # 구간 계산 자체 시험
// 흔들림 보정·무음 자르기와 결과 검사는 make-video-2d 엔진의 것을 빌려 쓴다(같은 일을 다시 만들지 않는다).
import { execFileSync } from 'node:child_process';
import { readFileSync, mkdirSync, existsSync, realpathSync } from 'node:fs';
import { dirname, join, resolve, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir } from 'node:os';
import assert from 'node:assert';

// make-video-2d 엔진 자리 — 환경변수 → 옆 폴더 → 설치된 스킬 순으로 찾는다(공개 사본은 폴더 짜임이 달라 옆에 없다)
const D2 = [process.env.MAKE_VIDEO_ENGINE, join(dirname(fileURLToPath(import.meta.url)), '../../make-video-2d/engine'), join(homedir(), '.claude/skills/make-video-2d/engine')].find((d) => d && existsSync(join(d, 'prep.mjs')));
if (!D2) { console.error('? make-video-2d 엔진을 찾지 못했다 — 그 스킬을 함께 설치하거나 MAKE_VIDEO_ENGINE 에 engine 폴더를 적는다'); process.exit(3); }
const probe = (f) => JSON.parse(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'stream=codec_type:format=duration', '-of', 'json', f]));

// 한 조각이 실제로 쓰는 구간 — in·out 은 (손질한) 영상의 초, 없으면 처음·끝
export function span(clip, total) {
  const a = Math.max(0, clip.in ?? 0), b = Math.min(total, clip.out ?? total);
  if (!(b - a > 0.1)) throw new Error(`구간이 비었다: ${clip.src} in=${clip.in ?? 0} out=${clip.out ?? total}(영상 길이 ${total.toFixed(2)}초)`);
  return [a, b];
}

function selftest() {
  assert.deepEqual(span({ src: 'a' }, 10), [0, 10]);
  assert.deepEqual(span({ src: 'a', in: 2, out: 5 }, 10), [2, 5]);
  assert.deepEqual(span({ src: 'a', in: 2, out: 50 }, 10), [2, 10]);   // 끝을 넘으면 영상 끝까지
  assert.throws(() => span({ src: 'a', in: 9, out: 3 }, 10));
  assert.throws(() => span({ src: 'a', in: 12 }, 10));
  console.log('selftest 통과(5)');
}

async function main() {
  const args = process.argv.slice(2);
  if (args[0] === '--selftest') return selftest();
  if (!args[0]) { console.error('쓰는 법: node edit.mjs <edit.json> [--plan]'); process.exit(2); }
  const dir = dirname(resolve(args[0])), p = JSON.parse(readFileSync(args[0], 'utf8'));
  const at = (f) => (isAbsolute(f) ? f : join(dir, f));
  if (!p.clips?.length) throw new Error('edit.json 에 clips 가 없다');
  const [W, H] = p.size ?? [1080, 1920], fps = p.fps ?? 30;
  const { prepClip } = await import(join(D2, 'prep.mjs'));

  const parts = p.clips.map((c) => {
    if (!existsSync(at(c.src))) throw new Error(`영상이 없다: ${at(c.src)}`);
    const file = prepClip(at(c.src), { stabilize: !!c.stabilize, cutSilence: !!c.cutSilence });
    const info = probe(file), [a, b] = span(c, +info.format.duration);
    return { file, a, b, len: b - a, sound: !c.mute && info.streams.some((s) => s.codec_type === 'audio'), src: c.src };
  });
  const total = parts.reduce((s, x) => s + x.len, 0);
  parts.forEach((x, i) => console.log(`${i + 1}. ${x.src} ${x.a.toFixed(2)}~${x.b.toFixed(2)}초 (${x.len.toFixed(2)}초)${x.sound ? '' : ' · 소리 없음'}`));
  console.log(`전체 ${total.toFixed(2)}초 · ${W}x${H} · 초당 ${fps}장 · 비용 0원`);
  if (args.includes('--plan')) return;

  // 조각마다 화면을 채워 자르고(비율이 다르면 가운데를 남긴다) 소리는 스테레오로 맞춰 잇는다. 소리 없는 조각은 무음을 채운다.
  const input = [], fc = [];
  parts.forEach((x, i) => {
    input.push('-ss', x.a.toFixed(3), '-t', x.len.toFixed(3), '-i', x.file);
    if (!x.sound) input.push('-f', 'lavfi', '-t', x.len.toFixed(3), '-i', 'anullsrc=r=44100:cl=stereo');
  });
  let n = 0;
  parts.forEach((x, i) => {
    const vi = n++, ai = x.sound ? vi : n++;
    fc.push(`[${vi}:v]scale=${W}:${H}:force_original_aspect_ratio=increase,crop=${W}:${H},fps=${fps},setsar=1,format=yuv420p[v${i}]`);
    fc.push(`[${ai}:a]aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:${x.len.toFixed(3)}[a${i}]`);
  });
  fc.push(`${parts.map((_, i) => `[v${i}][a${i}]`).join('')}concat=n=${parts.length}:v=1:a=1[v][talk]`);
  let mix = '[talk]';
  if (p.music?.src) {
    if (!existsSync(at(p.music.src))) throw new Error(`음악이 없다: ${at(p.music.src)}`);
    input.push('-stream_loop', '-1', '-i', at(p.music.src));
    fc.push(`[${n}:a]aresample=44100,aformat=channel_layouts=stereo,volume=${p.music.volume ?? 0.15},atrim=0:${total.toFixed(3)}[bg]`, `[talk][bg]amix=inputs=2:duration=first:normalize=0[mixed]`);
    mix = '[mixed]';
  }
  fc.push(`${mix}loudnorm=I=${p.loudness ?? -14}:TP=-1.5:LRA=11[a]`);   // 유튜브·인스타 기준 음량
  const out = join(dir, 'out', `${p.name ?? 'edit'}.mp4`);
  mkdirSync(dirname(out), { recursive: true });
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...input, '-filter_complex', fc.join(';'), '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-t', total.toFixed(3), '-movflags', '+faststart', out], { stdio: 'inherit' });
  console.log(`영상: ${out}`);
  const { checkVideo } = await import(join(D2, 'tools/check_video.mjs'));
  process.exit(checkVideo(out, { width: W, height: H, seconds: +total.toFixed(2), audio: true }));
}

// 링크(~/.claude/skills/…)로 불러도 돌게 실제 경로로 견준다 — 글자로 견주면 아무것도 안 하고 종료 0 이 된다(2026-12-31 실측)
if (process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) main().catch((e) => { const unknown = e.constructor?.name === 'Unavailable'; console.error(`${unknown ? '?' : '✗'} ${e.message}`); process.exit(unknown ? 3 : 1); });
