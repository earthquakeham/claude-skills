#!/usr/bin/env node
// make-video-3d 엔진 — 3D 장면을 한 프레임씩 구워 mp4 로 묶는다.
//   node render3d.mjs choose <project.json>      # 어느 도구로 구울지 + 예상 시간(굽지 않는다)
//   node render3d.mjs <project.json>             # 본 굽기 → 검증(검은·멈춘 화면·길이)   0 통과 · 1 실패 · 3 모름
//   node render3d.mjs <project.json> --still 2.5 # 그 시각의 정지 그림 한 장(눈으로 확인용)
//   node render3d.mjs --selftest                 # 고르기 규칙 자체 시험
import { createServer } from 'node:http';
import { readFileSync, writeFileSync, existsSync, mkdirSync, rmSync, realpathSync } from 'node:fs';
import { spawn, execFileSync } from 'node:child_process';
import { dirname, join, resolve, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert';

const HERE = dirname(fileURLToPath(import.meta.url));

// 1080x1920 한 프레임에 걸리는 초 — 2026-12-31 이 맥(M4)에서 상자 40개 장면으로 잰 값(정밀 굽기는 64샘플).
// shortcut: 장면이 무거우면 더 걸린다, 예상이 실제와 2배 넘게 어긋나면 --still 로 다시 재서 고친다.
export const SEC_PER_FRAME = { three: 0.28, eevee: 2.0, cycles: 39 };   // cycles: 60프레임 2328초(2026-12-31 실측 · M4 · 1080x1920 · 64샘플)
const QUALITY = { three: 1, eevee: 2, cycles: 3 };   // flat=1 · soft=2 · photoreal=3 을 채우는 가장 낮은 단계

// 우선순위(2026-12-31 사용자): 적은 비용 > 높은 화질 > 빠른 시간.
// 셋 다 맥 안에서 0원이라 비용은 같다 → 필요한 화질을 채우는 도구만 남기고 → 그중 가장 빠른 것.
// 그림체가 평면(flat)이면 정밀 굽기를 해도 화질이 오르지 않으므로 «더 좋은 화질»이 아니다.
export function choose(needs = {}) {
  const need = { flat: 1, soft: 2, photoreal: 3 }[needs.look ?? 'flat'];
  if (!need) throw new Error(`needs.look 은 flat·soft·photoreal 중 하나: ${needs.look}`);
  const blenderOnly = !!(needs.physics || needs.blendFile);   // 물리 움직임·남의 3D 파일은 Blender 만 한다
  const ok = Object.keys(QUALITY).filter((e) => QUALITY[e] >= need && (!blenderOnly || e !== 'three'));
  const engine = ok.sort((a, b) => SEC_PER_FRAME[a] - SEC_PER_FRAME[b])[0];
  const why = blenderOnly ? '물리 움직임·3D 파일이 있어 Blender' : { flat: '평면 그림체 — 가장 빠른 도구', soft: '부드러운 빛·재질 — Blender 빠른 굽기', photoreal: '실사 — Blender 정밀 굽기' }[needs.look ?? 'flat'];
  return { engine, why, cost: 0 };
}

function selftest() {
  assert.equal(choose({}).engine, 'three');
  assert.equal(choose({ look: 'flat' }).engine, 'three');
  assert.equal(choose({ look: 'soft' }).engine, 'eevee');
  assert.equal(choose({ look: 'photoreal' }).engine, 'cycles');
  assert.equal(choose({ look: 'flat', physics: true }).engine, 'eevee');
  assert.equal(choose({ look: 'flat', blendFile: true }).engine, 'eevee');
  assert.equal(choose({ look: 'photoreal', physics: true }).engine, 'cycles');
  assert.throws(() => choose({ look: '예쁘게' }));
  console.log('selftest 통과(8)');
}

function load(file) {
  const p = JSON.parse(readFileSync(file, 'utf8'));
  const dir = dirname(resolve(file));
  const [width, height] = p.size ?? [1080, 1920];
  const fps = p.fps ?? 30;
  if (!(p.seconds > 0)) throw new Error('project.json 에 seconds(영상 길이·초)가 없다');
  const picked = !p.engine || p.engine === 'auto' ? choose(p.needs) : { engine: p.engine, why: '직접 지정' };
  const engine = picked.engine;
  if (!(engine in QUALITY)) throw new Error(`engine 은 auto·three·eevee·cycles 중 하나: ${p.engine}`);
  const scene = join(dir, p.scene ?? (engine === 'three' ? 'scene.mjs' : 'scene.py'));
  return { ...p, dir, width, height, fps, engine, why: picked.why, scene, frames: Math.round(p.seconds * fps), out: join(dir, 'out', `${p.name ?? 'video'}.mp4`) };
}

const encoder = (p, input) => spawn('ffmpeg', ['-loglevel', 'error', '-y', ...input, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-movflags', '+faststart', p.out], { stdio: ['pipe', 'inherit', 'inherit'] });
const done = (proc, what) => new Promise((r, j) => proc.on('close', (c) => (c === 0 ? r() : j(new Error(`${what} 실패(종료 ${c})`)))));

async function renderThree(p, still) {
  const { chromium } = await import('playwright-core');
  const three = join(HERE, 'node_modules/three/build');
  const page0 = `<!doctype html><body style="margin:0;background:#000"><canvas id="c" width="${p.width}" height="${p.height}"></canvas>
<script type="importmap">{"imports":{"three":"/three/three.module.js","three/addons/":"/addons/"}}</script>
<script type="module">
import * as THREE from 'three'; import { build } from '/scene.mjs';
const r = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), antialias: true, preserveDrawingBuffer: true });
const s = await build(THREE, { width: ${p.width}, height: ${p.height}, seconds: ${p.seconds}, renderer: r });
window.seek = (t) => { s.seek(t); r.render(s.scene, s.camera); }; window.ready = true;
</script>`;
  const types = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary' };
  const server = createServer((q, s) => {
    const u = decodeURIComponent(q.url.split('?')[0]);
    try {
      if (u === '/') { s.setHeader('content-type', 'text/html'); return s.end(page0); }
      const f = u === '/scene.mjs' ? p.scene : u.startsWith('/three/') ? join(three, u.slice(7)) : u.startsWith('/addons/') ? join(three, '../examples/jsm', u.slice(8)) : join(p.dir, u);
      s.setHeader('content-type', types[extname(f)] ?? 'application/octet-stream'); s.end(readFileSync(f));
    } catch { s.statusCode = 404; s.end(); }
  }).listen(0);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: p.width, height: p.height } });
    const errors = []; page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.waitForFunction('window.ready', null, { timeout: 30000 }).catch(() => { throw new Error(`장면이 뜨지 않았다: ${errors.join(' · ') || 'build() 가 끝나지 않음'}`); });
    const shot = async (t, type) => { await page.evaluate((x) => window.seek(x), t); return page.screenshot({ type, ...(type === 'jpeg' ? { quality: 95 } : {}) }); };
    if (still != null) return writeFileSync(still.file, await shot(still.t, 'png'));
    const enc = encoder(p, ['-f', 'image2pipe', '-framerate', String(p.fps), '-c:v', 'mjpeg', '-i', '-']);
    for (let i = 0; i < p.frames; i++) if (!enc.stdin.write(await shot(i / p.fps, 'jpeg'))) await new Promise((r) => enc.stdin.once('drain', r));
    enc.stdin.end(); await done(enc, 'ffmpeg 인코딩');
  } finally { await browser.close(); server.close(); }
}

async function renderBlender(p, still) {
  const tmp = join(p.dir, 'out', '.frames'); rmSync(tmp, { recursive: true, force: true }); mkdirSync(tmp, { recursive: true });
  const cfg = JSON.stringify({ ...p, tmp, still: still ?? null });
  const b = spawn('blender', ['-b', '--factory-startup', '-P', join(HERE, 'blender_run.py'), '--', cfg], { stdio: ['ignore', 'pipe', 'inherit'] });
  b.stdout.on('data', (d) => { const m = String(d).match(/^(Error|Traceback).*$/m); if (m) console.error(m[0]); });
  await done(b, 'Blender 굽기');
  if (still == null) { await done(encoder(p, ['-framerate', String(p.fps), '-start_number', '1', '-i', join(tmp, '%05d.png')]), 'ffmpeg 인코딩'); rmSync(tmp, { recursive: true, force: true }); }
}

// 검증 — 2D 엔진과 같은 선: 0.5초 넘는 검은 화면 · 1.5초 넘는 멈춘 화면 · 길이 ±0.3초 · 해상도.
function verify(p) {
  let probe, log;
  try {
    probe = JSON.parse(execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', p.out]));
    log = execFileSync('sh', ['-c', `ffmpeg -hide_banner -nostats -i "${p.out}" -vf blackdetect=d=0.5,freezedetect=d=1.5 -an -f null - 2>&1`]).toString();
  } catch (e) { console.log(`? 검증을 돌리지 못했다 — ${e.message.split('\n')[0]}`); return 3; }
  const { width, height } = probe.streams[0], dur = +probe.format.duration;
  const checks = [
    [`해상도 ${width}x${height}`, width === p.width && height === p.height],
    [`길이 ${dur.toFixed(2)}초(목표 ${p.seconds})`, Math.abs(dur - p.seconds) <= 0.3],
    ['검은 화면 0.5초 넘는 구간 없음', !/black_start/.test(log)],
    ['멈춘 화면 1.5초 넘는 구간 없음', !/freeze_start/.test(log)],
  ];
  for (const [name, ok] of checks) console.log(`${ok ? '✓' : '✗'} ${name}`);
  return checks.every(([, ok]) => ok) ? 0 : 1;
}

async function main() {
  const a = process.argv.slice(2);
  if (a[0] === '--selftest') return selftest();
  const chooseOnly = a[0] === 'choose'; if (chooseOnly) a.shift();
  if (!a[0]) { console.error('쓰는 법: node render3d.mjs [choose] <project.json> [--still <초>]'); process.exit(2); }
  const p = load(a[0]);
  const est = p.frames * SEC_PER_FRAME[p.engine];
  console.log(`도구: ${p.engine} (${p.why}) · 비용 0원 · ${p.frames}프레임 · 예상 ${est < 90 ? Math.round(est) + '초' : (est / 60).toFixed(1) + '분'}`);
  if (chooseOnly) return;
  if (!existsSync(p.scene)) { console.error(`장면 파일이 없다: ${p.scene} (${p.engine === 'three' ? 'scene.mjs' : 'scene.py'} 를 쓴다)`); process.exit(2); }
  mkdirSync(dirname(p.out), { recursive: true });
  const i = a.indexOf('--still');
  const still = i > 0 ? { t: +a[i + 1] || 0, file: join(p.dir, 'out', `still-${a[i + 1] || 0}.png`) } : null;
  const t0 = Date.now();
  await (p.engine === 'three' ? renderThree : renderBlender)(p, still);
  const took = ((Date.now() - t0) / 1000).toFixed(0);
  if (still) return console.log(`정지 그림: ${still.file} (${took}초)`);
  console.log(`영상: ${p.out} (굽는 데 ${took}초)`);
  process.exit(verify(p));
}

// 링크(~/.claude/skills/…)로 불러도 돌게 실제 경로로 견준다 — 글자로 견주면 아무것도 안 하고 종료 0 이 된다(2026-12-31 실측)
if (process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) main().catch((e) => { console.error(`✗ ${e.message}`); process.exit(1); });
