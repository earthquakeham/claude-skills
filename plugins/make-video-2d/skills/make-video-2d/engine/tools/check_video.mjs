#!/usr/bin/env node
// 다 만든 영상 파일 하나를 검사한다 — make-video-avatar · make-video-edit 이 함께 쓴다(엔진 검증 verify.mjs 는 2D 프로젝트 전용).
//   node check_video.mjs <영상> [--size 1080x1920] [--seconds 12.5] [--audio]
//   종료코드: 0 통과 · 1 실패 · 3 모름(검사를 돌리지 못함)
// 선은 2D 기본 규칙표와 같다: 길이 ±0.3초 · 0.5초 넘는 검은 화면 · 1.5초 넘는 멈춘 화면.
import { execFileSync, spawnSync } from 'node:child_process';
import { realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export function checkVideo(file, { width, height, seconds, audio = false } = {}) {
  let probe, log;
  try {
    probe = JSON.parse(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'stream=codec_type,width,height:format=duration', '-of', 'json', file]));
    const r = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', file, '-vf', 'blackdetect=d=0.5,freezedetect=d=1.5', '-an', '-f', 'null', '-'], { maxBuffer: 1 << 26 });
    if (r.status !== 0) throw new Error(`ffmpeg 종료 ${r.status}`);
    log = String(r.stderr);   // 검출 결과는 표준 오류로 나온다
  } catch (e) { console.log(`? 검사를 돌리지 못했다 — ${String(e.message).split('\n')[0]}`); return 3; }
  const v = probe.streams.find((s) => s.codec_type === 'video'), dur = +probe.format.duration;
  if (!v) { console.log('✗ 영상 줄기가 없다'); return 1; }
  const checks = [
    ...(width ? [[`해상도 ${v.width}x${v.height}(목표 ${width}x${height})`, v.width === width && v.height === height]] : []),
    ...(seconds ? [[`길이 ${dur.toFixed(2)}초(목표 ${seconds})`, Math.abs(dur - seconds) <= 0.3]] : []),
    ...(audio ? [['소리 줄기 있음', probe.streams.some((s) => s.codec_type === 'audio')]] : []),
    ['검은 화면 0.5초 넘는 구간 없음', !/black_start/.test(log)],
    ['멈춘 화면 1.5초 넘는 구간 없음', !/freeze_start/.test(log)],
  ];
  for (const [name, ok] of checks) console.log(`${ok ? '✓' : '✗'} ${name}`);
  return checks.every(([, ok]) => ok) ? 0 : 1;
}

if (realpathSync(process.argv[1] ?? '') === realpathSync(fileURLToPath(import.meta.url))) {
  const a = process.argv.slice(2), opt = (k) => (a.includes(k) ? a[a.indexOf(k) + 1] : null);
  if (!a[0]) { console.error('쓰는 법: node check_video.mjs <영상> [--size 1080x1920] [--seconds 초] [--audio]'); process.exit(2); }
  const [width, height] = (opt('--size') ?? '').split('x').map(Number);
  process.exit(checkVideo(a[0], { width, height, seconds: +opt('--seconds') || undefined, audio: a.includes('--audio') }));
}
