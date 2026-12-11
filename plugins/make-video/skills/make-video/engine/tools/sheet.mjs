// 사진 고르기를 돕는 그림 두 가지 — 무료(맥 안).
//
//   node tools/sheet.mjs contact <폴더|파일...> --out <sheet.png>     # 번호 붙인 접촉 시트 + <sheet>.json(번호 → 파일)
//   node tools/sheet.mjs scenes  <project.json> --out <scenes.png> [--index <sheet.json>]
//                                                                    # 장면표: 장면 번호 · 종류 · 화면 글 · 쓰는 사진(번호)
// ★ 사용자는 번호로 말한다 — «3번 장면을 7번 사진으로». 번호는 contact 가 정하고 scenes 가 같은 번호를 쓴다.
// ★ 영상 파일은 1초 지점 한 장을 썸네일로 쓴다. 사람 얼굴이 있는 사진을 스킬 폴더로 복사하지 않는다(작업 폴더에서만).
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, extname, isAbsolute, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadChromium, textOf } from '../lib.mjs';

const IMG = new Set(['.jpg', '.jpeg', '.png', '.webp', '.heic', '.gif']);
const VID = new Set(['.mp4', '.mov', '.m4v', '.webm']);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function listMedia(args) {
  const out = [];
  for (const a of args) {
    const p = resolve(a);
    if (!existsSync(p)) continue;
    if (statSync(p).isDirectory()) for (const f of readdirSync(p).sort()) { const ext = extname(f).toLowerCase(); if ((IMG.has(ext) || VID.has(ext)) && !f.startsWith('.')) out.push(join(p, f)); }
    else out.push(p);
  }
  return out;
}

// 영상 → 썸네일 한 장(임시), HEIC → JPEG(브라우저가 못 읽는다)
function thumbOf(file) {
  const ext = extname(file).toLowerCase();
  if (!VID.has(ext) && ext !== '.heic') return file;
  const dir = join(tmpdir(), 'make-video-sheet'); mkdirSync(dir, { recursive: true });
  const out = join(dir, `${basename(file)}-${statSync(file).mtimeMs}.jpg`);
  if (!existsSync(out)) {
    if (ext === '.heic') {  // 운영체제별: 맥은 sips, 그 밖은 ffmpeg — 못 바꾸면 원본을 그대로 쓴다
      try { process.platform === 'darwin' ? execFileSync('sips', ['-s', 'format', 'jpeg', file, '--out', out], { stdio: 'ignore' }) : execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-i', file, out], { stdio: 'ignore' }); } catch { return file; }
    }
    else execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-ss', '1', '-i', file, '-frames:v', '1', '-vf', 'scale=480:-2', out]);
  }
  return out;
}

async function shot(html, out, width) {
  const chromium = await loadChromium();
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width, height: 600 }, deviceScaleFactor: 1 });
    const f = join(tmpdir(), `make-video-sheet-${process.pid}.html`);
    writeFileSync(f, html);
    await page.goto(pathToFileURL(f).href);
    await page.waitForLoadState('networkidle');
    mkdirSync(dirname(out), { recursive: true });
    await page.screenshot({ path: out, fullPage: true });
  } finally { await browser.close(); }
}

const CSS = `body{margin:0;padding:24px;background:#fff;color:#111;font:16px/1.35 -apple-system,"Apple SD Gothic Neo",sans-serif}
h1{font-size:20px;margin:0 0 16px}.g{display:grid;gap:14px}.c{border:1px solid #ddd;border-radius:8px;overflow:hidden;background:#fafafa}
.c img{display:block;width:100%;aspect-ratio:3/4;object-fit:cover;background:#eee}.n{position:relative}
.b{position:absolute;left:8px;top:8px;background:#111;color:#fff;font-weight:700;font-size:22px;padding:2px 10px;border-radius:6px}
.v{position:absolute;right:8px;top:8px;background:#c00;color:#fff;font-size:13px;padding:2px 6px;border-radius:4px}
.f{padding:6px 8px;font-size:12px;color:#555;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:10px;vertical-align:top;text-align:left}
th{font-size:13px;color:#666}.sn{font-size:22px;font-weight:700;width:48px}.ty{width:90px;color:#555}.tx{white-space:pre-line}
.th{display:flex;gap:8px;flex-wrap:wrap}.th div{position:relative;width:96px}.th img{width:96px;height:128px;object-fit:cover;border-radius:6px;display:block}
.th span{position:absolute;left:4px;top:4px;background:#111;color:#fff;font-weight:700;padding:0 6px;border-radius:4px}.none{color:#aaa}`;

export async function contact(inputs, out, { cols = 4, title } = {}) {
  const files = listMedia(inputs);
  if (!files.length) throw new Error('사진·영상이 없다: ' + inputs.join(' '));
  const index = files.map((f, i) => ({ n: i + 1, file: f, kind: VID.has(extname(f).toLowerCase()) ? 'video' : 'image' }));
  const cards = index.map((x) => `<div class="c"><div class="n"><img src="${pathToFileURL(thumbOf(x.file)).href}"><span class="b">${x.n}</span>${x.kind === 'video' ? '<span class="v">영상</span>' : ''}</div><div class="f">${esc(basename(x.file))}</div></div>`).join('');
  await shot(`<!doctype html><meta charset="utf-8"><style>${CSS}.g{grid-template-columns:repeat(${cols},1fr)}</style><h1>${esc(title ?? `자료 ${files.length}개 — 번호로 불러 주세요`)}</h1><div class="g">${cards}</div>`, out, 240 * cols + 48);
  const json = out.replace(/\.png$/, '') + '.json';
  writeFileSync(json, JSON.stringify(index, null, 1));
  return { out, json, count: files.length };
}

// 장면이 쓰는 자료 경로들(src·before·after·items[].src·left/right.src)
// AI 자료(char:… · 장면 ai)는 ai.mjs 가 정한 출력 경로로 바꾼다 — 아직 안 만들었으면 «AI로 만듦»으로 둔다
const mediaOf = (sc, i, aiOut) => [sc.src, sc.before, sc.after, ...(sc.items ?? []).map((x) => (typeof x === 'object' ? x?.src : null)), sc.left?.src, sc.right?.src]
  .filter((x) => typeof x === 'string').map((x) => (x.startsWith('char:') ? aiOut[x] : x))
  .concat(sc.ai ? [aiOut[`scenes[${i}]`]] : []).filter((x) => typeof x === 'string');

export async function scenes(projectFile, out, { index } = {}) {
  const dir = dirname(resolve(projectFile));
  const p = JSON.parse(readFileSync(projectFile, 'utf8'));
  const idx = index && existsSync(index) ? JSON.parse(readFileSync(index, 'utf8')) : [];
  const numOf = (f) => idx.find((x) => x.file === f)?.n;
  const jobs = await import('../ai.mjs').then((m) => { const r = m.jobsOf(projectFile); return r.jobs ?? r; }).catch(() => []);
  const aiOut = Object.fromEntries(jobs.map((j) => [j.where, j.out]));
  const aiFiles = new Set(Object.values(aiOut));
  const rows = (p.scenes ?? []).map((sc, i) => {
    const media = mediaOf(sc, i, aiOut).map((m) => (isAbsolute(m) ? m : resolve(dir, m))).filter((m) => !aiFiles.has(m) || existsSync(m));
    const thumbs = media.length ? `<div class="th">${media.map((m) => (existsSync(m) ? `<div><img src="${pathToFileURL(thumbOf(m)).href}"><span>${aiFiles.has(m) ? 'AI' : numOf(m) ?? '?'}</span></div>` : `<div class="none">없음: ${esc(basename(m))}</div>`)).join('')}</div>`
      : `<span class="none">${sc.ai ? 'AI로 만듦(' + esc(sc.ai.kind ?? '') + ')' : '사진 없음'}</span>`;
    return `<tr><td class="sn">${i + 1}</td><td class="ty">${esc(sc.type)}</td><td class="tx">${esc(textOf(sc).replace(/\n{2,}/g, '\n').trim()) || '<span class="none">(글 없음)</span>'}${sc.say ? `<div class="none">말: ${esc(sc.say)}</div>` : ''}</td><td>${thumbs}</td></tr>`;
  }).join('');
  await shot(`<!doctype html><meta charset="utf-8"><style>${CSS}</style><h1>장면표 — 바꿀 장면 번호와 사진 번호를 알려 주세요</h1><table><tr><th>장면</th><th>종류</th><th>화면 글</th><th>쓰는 자료(사진 번호)</th></tr>${rows}</table>`, out, 1000);
  return { out, scenes: p.scenes?.length ?? 0 };
}

if (resolve(process.argv[1] ?? '') === resolve(new URL(import.meta.url).pathname) || process.argv[1]?.endsWith('tools/sheet.mjs')) {
  const [cmd, ...rest] = process.argv.slice(2);
  const opt = (k) => { const i = rest.indexOf(k); if (i < 0) return null; const v = rest[i + 1]; rest.splice(i, 2); return v; };
  const out = opt('--out'), indexF = opt('--index'), cols = Number(opt('--cols') ?? 4);
  if (!out || !['contact', 'scenes'].includes(cmd)) { console.error('쓰는 법: sheet.mjs contact <폴더|파일...> --out <png> | scenes <project.json> --out <png> [--index <json>]'); process.exit(1); }
  const r = cmd === 'contact' ? await contact(rest, resolve(out), { cols }) : await scenes(rest[0], resolve(out), { index: indexF && resolve(indexF) });
  console.log(JSON.stringify(r));
}
