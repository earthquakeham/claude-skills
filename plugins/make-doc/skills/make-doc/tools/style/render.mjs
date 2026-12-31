// 그림체 굽기: node render.mjs <출력 폴더> [--only 이름] [--image 파일] [--sheet] · node render.mjs --selftest
// playwright 는 PW_ROOT(없으면 make-video-2d 엔진)에서 찾고, 설치된 Chrome 으로 굽는다.
import { createRequire } from 'module';
import { fileURLToPath } from 'url';
import { dirname, join, resolve } from 'path';
import { mkdirSync, writeFileSync, readFileSync, statSync, mkdtempSync } from 'fs';
import { tmpdir } from 'os';
import { STYLES, NEEDS_IMAGE, W, H } from './styles.mjs';
const here = dirname(fileURLToPath(import.meta.url));
const req = createRequire(resolve(process.env.PW_ROOT || join(here, '../../../make-video-2d/engine'), 'package.json'));
const { chromium } = (() => { try { return req('playwright'); } catch { return req('playwright-core'); } })();

const PIXEL = `<script>(async()=>{const s=document.querySelector('template').innerHTML;const im=new Image();im.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(s);await im.decode();
const a=document.createElement('canvas');a.width=120;a.height=68;const x=a.getContext('2d');x.drawImage(im,0,0,120,68);const d=x.getImageData(0,0,120,68),P=[[255,255,255],[38,30,24],[86,58,40],[150,104,70],[200,150,105],[240,226,210],[250,248,244],[140,146,154],[90,96,104],[217,101,75],[111,160,106],[222,236,244],[197,138,92]];
for(let i=0;i<d.data.length;i+=4){let b=P[0],bd=1e9;for(const p of P){const e=(p[0]-d.data[i])**2+(p[1]-d.data[i+1])**2+(p[2]-d.data[i+2])**2;if(e<bd){bd=e;b=p}}d.data[i]=b[0];d.data[i+1]=b[1];d.data[i+2]=b[2]}x.putImageData(d,0,0);
const c=document.getElementById('c');c.width=${W};c.height=${H};const y=c.getContext('2d');y.imageSmoothingEnabled=false;y.drawImage(a,0,0,${W},${H});document.body.dataset.done=1})()</script>`;
const page = v => typeof v === 'object' ? `<!doctype html><meta charset=utf8><body style="margin:0"><canvas id=c></canvas><template>${v.pixel}</template>${PIXEL}` : `<!doctype html><meta charset=utf8><body style="margin:0" data-done=1>${v}`;

export async function renderAll(out, { only, image } = {}) {
  mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ channel: 'chrome' }), pg = await b.newPage({ viewport: { width: W, height: H } }), res = [];
  const img = image ? `data:image/${image.endsWith('.png') ? 'png' : 'jpeg'};base64,${readFileSync(image).toString('base64')}` : null;
  for (const [name, fn] of Object.entries(STYLES)) {
    if (only && name !== only) continue;
    const v = fn(img); if (!v) { res.push({ name, skip: '실물(사진·화면) 필요 — --image 로 넣는다' }); continue; }
    await pg.setContent(page(v)); await pg.waitForSelector('body[data-done]'); await pg.evaluate(() => document.fonts.ready);
    const f = join(out, `${name}.jpg`); await pg.screenshot({ path: f, type: 'jpeg', quality: 82 }); res.push({ name, file: f, kb: Math.round(statSync(f).size / 1024) });
  }
  await b.close(); return res;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const a = process.argv.slice(2), opt = k => { const i = a.indexOf(k); return i >= 0 ? a[i + 1] : undefined; };
  if (a[0] === '--selftest') {   // 화면 선택지의 모든 그림체에 그리는 함수가 있고, 구운 그림이 비어 있지 않은가
    const looks = Object.keys(JSON.parse(readFileSync(join(here, '../../presets.json'), 'utf8')).criteria.look);
    const miss = looks.filter(l => !STYLES[l]); const out = mkdtempSync(join(tmpdir(), 'style-'));
    const r = await renderAll(out); const blank = r.filter(x => x.file && x.kb < 8);
    r.forEach(x => console.log((x.skip ? '  - ' : x.kb < 8 ? '  ✕ ' : '  ✓ ') + x.name.padEnd(10) + (x.skip || `${x.kb}KB`)));
    // 흰 바탕(2026-11-21 사용자: 모든 문서는 출력을 고려해 흰 바탕) — 화면 전체를 덮는 사각형은 흰색·옅은 격자만
    const dark = Object.entries(STYLES).filter(([, fn]) => { const v = fn(null); const t = typeof v === 'object' && v ? v.pixel : v || '';
      return [...t.matchAll(new RegExp(`<rect width="${W}" height="${H}" fill="([^"]+)"`, 'g'))].some(m => !['#fff', '#ffffff', 'url(#gr)'].includes(m[1])); }).map(([n]) => n);
    if (dark.length) console.log('[위반] 흰 바탕 아님:', dark.join(' · '));
    if (miss.length) console.log('[위반] 그리는 함수 없음:', miss.join(' · '));
    if (blank.length) console.log('[위반] 빈 그림(8KB 미만):', blank.map(x => x.name).join(' · '));
    console.log(miss.length || blank.length || dark.length ? '실패' : `통과 — ${r.filter(x => x.file).length}가지 구움, 실물 필요 ${r.filter(x => x.skip).length}가지`);
    process.exit(miss.length || blank.length || dark.length ? 1 : 0);
  }
  const out = a[0] && !a[0].startsWith('--') ? a[0] : 'style-out';
  const r = await renderAll(out, { only: opt('--only'), image: opt('--image') });
  r.forEach(x => console.log(x.name, x.skip || x.file));
  if (a.includes('--sheet')) writeFileSync(join(out, 'sheet.html'), `<!doctype html><meta charset=utf8><title>그림체 시험지</title><body style="font-family:'Gothic A1';margin:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px">` + r.map(x => `<figure style="margin:0"><img src="${x.file ? x.name + '.jpg' : ''}" style="width:100%;border:1px solid #ccc">${''}<figcaption><b>${x.name}</b> ${x.skip || ''}</figcaption></figure>`).join(''));
}
