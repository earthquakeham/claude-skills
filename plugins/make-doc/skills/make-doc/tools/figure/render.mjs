import { createRequire } from 'module';
import { fileURLToPath } from 'url';
import { dirname, resolve } from 'path';
/* playwright 는 프로젝트의 node_modules 에 있다.
   PW_ROOT 로 지정하거나, 현재 작업 디렉터리에서 찾는다. */
const __here = dirname(fileURLToPath(import.meta.url));
const pwRoot = process.env.PW_ROOT || process.cwd();
const req = createRequire(resolve(pwRoot, 'package.json'));
// playwright 가 없으면 playwright-core + 설치된 Chrome(2026-11-21: make-video-2d 엔진은 core 만 둔다)
const { chromium } = (() => { try { return req('playwright'); } catch { return req('playwright-core'); } })();
import { readdirSync, existsSync, mkdirSync } from 'fs';
import { basename, join } from 'path';
const here = __here;
const dir = process.argv[2] || join(here, 'src');
const out = process.argv[3] || join(here, 'out');
const only = process.argv[4];
const absDir = resolve(process.cwd(), dir), absOut = resolve(process.cwd(), out);
if (!existsSync(absOut)) mkdirSync(absOut, { recursive: true });
const files = readdirSync(absDir).filter(f => f.endsWith('.html') && (!only || f.includes(only)));
const b = await chromium.launch(process.env.PW_CHANNEL === 'none' ? {} : { channel: 'chrome' });
const p = await b.newPage({ deviceScaleFactor: 2 });
let bad = 0;
for (const f of files.sort()) {
  await p.goto('file://' + join(absDir, f));
  await p.waitForTimeout(350);

  const chk = await p.evaluate(() => {
    const err = { over: [], lap: [], out: [], tofu: [], img: [] };

    /* 1) 상자 넘침 — 가로·세로 둘 다.
       ⚠ 세로는 2026-09-04 에 더했다. 도해는 높이가 자동이라 세로로 넘칠 일이 없지만
         **표지(.cover)는 16:9 가 규격이라 높이가 고정**이다. 제목이 길면 조용히
         넘쳐 잘리는데, 가로만 보던 종전 검사로는 한 건도 안 걸린다. */
    document.querySelectorAll('*').forEach(el => {
      if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0)
        err.over.push(`${el.className || el.tagName} 가로+${el.scrollWidth - el.clientWidth}px`);
      if (el.scrollHeight > el.clientHeight + 1 && el.clientHeight > 0
          && getComputedStyle(el).overflow !== 'visible')
        err.over.push(`${el.className || el.tagName} 세로+${el.scrollHeight - el.clientHeight}px`);
    });

    /* 2) 글자끼리 겹침 — 자기 글자를 직접 가진 노드만 모아 쌍으로 비교 */
    const nodes = [];
    document.querySelectorAll('*').forEach(el => {
      const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      if (!own) return;
      /* 인라인 요소가 줄바꿈되면 경계 상자가 여러 줄을 통째로 감싼다.
         그대로 비교하면 같은 문단의 <b> 끼리 겹친 것으로 오판하므로 줄별 상자를 쓴다. */
      const rects = [...el.getClientRects()].filter(r => r.width >= 1 && r.height >= 1);
      if (!rects.length) return;
      nodes.push({ el, rects, t: el.textContent.trim().replace(/\s+/g, ' ').slice(0, 16) });
    });
    for (let i = 0; i < nodes.length; i++)
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], c = nodes[j];
        if (a.el.contains(c.el) || c.el.contains(a.el)) continue;
        let worst = 0;
        for (const ra of a.rects) for (const rc of c.rects) {
          const w = Math.min(ra.right, rc.right) - Math.max(ra.left, rc.left);
          const h = Math.min(ra.bottom, rc.bottom) - Math.max(ra.top, rc.top);
          if (w <= 1 || h <= 3) continue;                     // 살짝 스치는 건 통과
          worst = Math.max(worst, (w * h) / Math.min(ra.width * ra.height, rc.width * rc.height));
        }
        if (worst > 0.15) err.lap.push(`"${a.t}" ✕ "${c.t}" ${Math.round(worst * 100)}%`);
      }

    /* 3) SVG 밖으로 나간 글자 */
    document.querySelectorAll('svg').forEach(svg => {
      const s = svg.getBoundingClientRect();
      svg.querySelectorAll('text').forEach(t => {
        const r = t.getBoundingClientRect();
        if (r.width < 1) return;
        if (r.left < s.left - 1 || r.right > s.right + 1 || r.top < s.top - 1 || r.bottom > s.bottom + 1)
          err.out.push(`"${t.textContent.trim().slice(0, 14)}"`);
      });
    });

    /* 4) 못 불러온 이미지 — 표지는 도해를 배경으로 깔므로 경로가 틀리면 통째로 빈다.
       ⚠ 2026-09-04: 상대경로를 한 단계 잘못 세어 표지 20장이 전부 그림 없이 나왔는데
         넘침·겹침·SVG밖·두부 어디에도 안 걸려 **「✔ 문제 없음」으로 저장**됐다. */
    document.querySelectorAll('img').forEach(im => {
      if (!im.complete || im.naturalWidth === 0)
        err.img.push(im.getAttribute('src') || '(src 없음)');
    });

    /* 5) 두부 글자 */
    for (const ch of document.body.innerText) if (/[�□⊠]/.test(ch)) err.tofu.push(ch);
    return err;
  });

  const el = await p.$('.fig');
  const name = basename(f, '.html') + '.jpg';
  await el.screenshot({ path: join(absOut, name), type: 'jpeg', quality: 92 });
  const box = await el.boundingBox();
  const msg = [];
  if (chk.over.length) msg.push(`넘침 ${chk.over.length}: ${chk.over[0]}`);
  if (chk.lap.length)  msg.push(`겹침 ${chk.lap.length}: ${chk.lap[0]}`);
  if (chk.out.length)  msg.push(`SVG밖 ${chk.out.length}: ${chk.out[0]}`);
  if (chk.img.length)  msg.push(`이미지 못불러옴 ${chk.img.length}: ${chk.img[0]}`);
  if (chk.tofu.length) msg.push(`두부 ${chk.tofu.length}`);
  if (msg.length) bad++;
  console.log(`  ${name.padEnd(32)} ${Math.round(box.width)}×${Math.round(box.height)}` +
              (msg.length ? `   ⚠ ${msg.join(' / ')}` : ''));
}
console.log(bad ? `\n  ⚠ ${bad}/${files.length}장에 문제` : `\n  ✔ ${files.length}장 · 넘침·겹침·SVG밖·두부·이미지 이상 없음`);
await b.close();
