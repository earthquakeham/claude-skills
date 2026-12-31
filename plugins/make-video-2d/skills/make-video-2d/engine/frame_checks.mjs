// 화면 픽셀 검사 두 가지(2026-11-17, 기준 문서 p-261116-01: 테두리·다른 앱 워터마크가 든 릴스는 인스타가 덜 보인다)
//  colorBorder — 영상 장면 가장자리에 같은 색 띠가 양쪽에 고정돼 있나(검은·흰 띠 밖의 색 띠까지)
//  burnedLogo  — 실사 원본에서 모서리가 움직이는데 그 안 무늬만 멈춰 있나(화면에 그려진 워터마크)
// 자체 검사: node frame_checks.mjs --selftest
import { execFileSync } from 'node:child_process';

const W = 96;   // 줄여서 읽는 폭 — 띠·로고 판정에 충분하고 빠르다
const grab = (file, at, gray) => {
  const buf = execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-ss', String(Math.max(0, at)), '-i', file, '-frames:v', '1', '-vf', `scale=${W}:-2`, '-f', 'rawvideo', '-pix_fmt', gray ? 'gray' : 'rgb24', '-'], { maxBuffer: 1 << 24 });
  return { buf, h: buf.length / (gray ? 1 : 3) / W };
};
const dur = (file) => Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file]).toString()) || 0;

// 한 줄(행·열)이 한 색인가, 그 색은 무엇인가
const line = (f, i, row) => {
  const n = row ? W : f.h, px = [];
  for (let k = 0; k < n; k++) { const o = ((row ? i : k) * W + (row ? k : i)) * 3; px.push([f.buf[o], f.buf[o + 1], f.buf[o + 2]]); }
  const mean = [0, 1, 2].map((c) => px.reduce((s, p) => s + p[c], 0) / n);
  const sd = Math.max(...[0, 1, 2].map((c) => Math.sqrt(px.reduce((s, p) => s + (p[c] - mean[c]) ** 2, 0) / n)));
  return { mean, flat: sd < 6 };
};
const run = (f, row, fromEnd) => {   // 가장자리부터 같은 색으로 이어진 줄 수
  const N = row ? f.h : W; let first = null, c = 0;
  for (let k = 0; k < N / 3; k++) {
    const L = line(f, fromEnd ? N - 1 - k : k, row); if (!L.flat) break;
    if (first && Math.max(...first.map((v, j) => Math.abs(v - L.mean[j]))) > 12) break;
    first ??= L.mean; c++;
  }
  return { c, color: first };
};

// 장면 [start, start+len] 에서 세 장을 보고, 세 장 모두 양쪽에 같은 두께·같은 색 띠가 있으면 그 비율(0~1)
export function colorBorder(file, start, len) {
  const fr = [0.2, 0.5, 0.8].map((p) => grab(file, start + len * p, false));
  const side = (row) => {
    const per = fr.map((f) => {
      const a = run(f, row, false), b = run(f, row, true), N = row ? f.h : W;
      return a.c / N > 0.01 && b.c / N > 0.01 && Math.abs(a.c - b.c) / N < 0.02 ? { l: (a.c + b.c) / N, col: a.color } : null;
    });
    if (per.some((x) => !x)) return 0;
    const same = per.every((x) => Math.max(...x.col.map((v, j) => Math.abs(v - per[0].col[j]))) < 12);   // 띠는 장면 내내 같은 색이다
    return same ? Math.min(...per.map((x) => x.l)) : 0;
  };
  return Math.max(side(true), side(false));
}

// 실사 원본 하나: 모서리(가로 30%·세로 12%)마다, 그 칸은 움직이는데 윤곽이 뚜렷한 점이 멈춰 있는 비율. 3% 넘는 모서리 목록(null = 영상이 아님·너무 짧음)
export function burnedLogo(file) {
  const d = dur(file); if (d < 2) return null;
  const fr = Array.from({ length: 10 }, (_, k) => grab(file, d * (0.05 + 0.09 * k), true)), h = fr[0].h;
  const bw = Math.round(W * 0.3), bh = Math.round(h * 0.12), hits = [];
  for (const [name, x0, y0] of [['왼쪽 위', 0, 0], ['오른쪽 위', W - bw, 0], ['왼쪽 아래', 0, h - bh], ['오른쪽 아래', W - bw, h - bh]]) {
    let still = 0, moveSum = 0, n = 0;
    for (let y = y0 + 1; y < y0 + bh - 1; y++) for (let x = x0 + 1; x < x0 + bw - 1; x++) {
      const v = fr.map((f) => f.buf[y * W + x]), m = v.reduce((a, b) => a + b) / v.length;
      const sd = Math.sqrt(v.reduce((s, a) => s + (a - m) ** 2, 0) / v.length); moveSum += sd; n++;
      const f = fr[0], edge = Math.abs(f.buf[y * W + x + 1] - f.buf[y * W + x - 1]) + Math.abs(f.buf[(y + 1) * W + x] - f.buf[(y - 1) * W + x]);
      if (sd < 2 && edge > 40) still++;
    }
    // 카메라가 서 있는 장면은 모서리 전체가 멈춰 있다 — 그 칸이 움직일 때만 «멈춘 무늬»가 덧그린 것이다
    if (moveSum / n > 6 && still / n > 0.03) hits.push(`${name} ${(still / n * 100).toFixed(0)}%`);
  }
  return hits;
}

if (process.argv[2] === '--selftest') {
  const { mkdtempSync, rmSync } = await import('node:fs'); const { tmpdir } = await import('node:os'); const { join } = await import('node:path');
  const dir = mkdtempSync(join(tmpdir(), 'fc-'));   // 바탕은 scroll 로 화면 전체가 움직이게 흘린다(실제 촬영처럼)
  const mk = (name, vf) => { const p = join(dir, name); execFileSync('ffmpeg', ['-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=540x960:d=4:r=10', '-vf', 'scroll=h=0.013:v=0.007,' + vf, '-y', p]); return p; };
  try {
    const plain = mk('plain.mp4', 'null'), pad = mk('pad.mp4', 'scale=540:800,pad=540:960:0:80:color=0x2a7fd0');
    const logo = mk('logo.mp4', 'drawbox=x=400:y=20:w=120:h=60:color=white:t=fill,drawbox=x=420:y=35:w=80:h=30:color=red:t=fill');
    const ok = (c, msg) => { if (!c) throw new Error('자체 검사 실패: ' + msg); };
    ok(colorBorder(plain, 0, 4) === 0, '띠 없는 영상을 띠로 봄');
    ok(colorBorder(pad, 0, 4) > 0.1, '파란 띠를 못 잡음');
    ok(burnedLogo(plain).length === 0, '로고 없는 영상을 로고로 봄');
    ok(burnedLogo(logo).some((x) => x.startsWith('오른쪽 위')), '오른쪽 위 로고를 못 잡음');
    console.log('자체 검사 4건 통과');
  } finally { rmSync(dir, { recursive: true, force: true }); }
}
