// make-video-2d 렌더러 — project.json → 영상(mp4) · 그림 여러 장(png) · 그림 한 장(png) + 기록(manifest.json)
//
// 쓰는 법:
//   node render.mjs <project.json>                  # 형식(A)대로 굽는다
//   node render.mjs <project.json> --still 4.5      # 그 시각 한 장만(모양 확인용 · 소리 없음)
//   node render.mjs <project.json> --out <폴더>     # 내보낼 곳(기본: project.json 옆 out/)
//   --preview                                       # 반 해상도 빠른 미리보기(검증 대상 아님)
//   --code A1-B2-…  --ratio 16:9                    # project.json 을 고치지 않고 덮어써 본다
//
// 순서: ① 설정·시간표(lib.buildConfig) ② 무대 열기 ③ 프레임 되감아 찍기 ④ 소리 섞기 ⑤ 합치기 ⑥ 기록
// ★ 기록(<이름>.manifest.json)은 verify.mjs 의 입력이다 — 시간표·고지 구간·화면 글·음원 라이선스가 들어 있다.
import { spawn, execFileSync } from 'node:child_process';
import { renameSync, copyFileSync, existsSync, mkdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, isAbsolute, join, resolve } from 'node:path';
import { buildConfig, openStage, shoot, allText, textOf, duration, ENGINE, LICENSES, MUSIC_HOME, savedLicenses } from './lib.mjs';

const args = process.argv.slice(2);
const arg = (k) => (args.includes(k) ? args[args.indexOf(k) + 1] : null);
const projectFile = resolve(args[0] ?? 'project.json');
const stillAt = arg('--still') != null ? Number(arg('--still')) : null;
const B = await buildConfig(projectFile, { code: arg('--code'), ratio: arg('--ratio') });
// --preview — 반 해상도 · 초당 15장 · 음악 폴더에 남기지 않는다(제안끼리 견줄 때 · 굽는 시간 약 1/8)
const preview = args.includes('--preview');
// 기획 확인 문 — 본 굽기는 기획 질문(필수)이 전부 확인되고 장면 구성표를 확인받은 뒤에만(--still·--preview 는 시안이라 통과)
// 2026-10-17 사용자 지시 「질문이 너무 간단해졌다」 — 묻지 않고 건너뛴 질문이 있으면 여기서 멈춘다
if (!preview && !args.includes('--still') && !args.includes('--no-plan')) {
  const Q = JSON.parse((await import('node:fs')).readFileSync(join(ENGINE, 'questions.json'), 'utf8'));
  const plan = B.p.plan;
  // q.since — 그 날 생긴 필수 질문은 그 전에 기획한 프로젝트에 묻지 않는다(2026-10-29 «영상 종류» 추가 때 진행 중이던 프로젝트가 막히지 않게)
  const miss = plan ? Q.questions.filter((q) => q.required && !(q.since && String(plan.appliedAt ?? '') < q.since) && !plan.status?.[q.id]).map((q) => q.q) : ['(기획 없음)'];
  if (miss.length || !plan?.scenesConfirmed) {
    console.error(`기획 확인이 끝나지 않았다 — ${miss.length ? '확인 전 질문: ' + miss.join(' · ') : ''}${plan && !plan.scenesConfirmed ? ' · 장면 구성표 확인 전(plan.scenesConfirmed)' : ''}\n기획서 HTML(picker.mjs) → apply_plan.mjs → 장면 구성표 확인 순서로 한다. 견본·시험은 --no-plan.`);
    process.exit(1);
  }
}
if (preview) { B.W = Math.round(B.W / 2); B.H = Math.round(B.H / 2); B.fps = 15; }
const { p, dir, W, H, fps, output, cfg, scenes } = B;
// 파일 이름 — R_Project_Structure H1.6.5 틀 `YYMMDD-<자료명>_<언어>`. name 이 이미 날짜로 시작하면 그대로 쓴다
const yymmdd = new Date().toLocaleDateString('sv-SE').slice(2).replaceAll('-', '');
const raw = (p.name ?? basename(dir)).replace(/\s+/g, '-');
const name = (p.nameAsIs ? p.name : /^\d{6}-/.test(raw) ? raw : `${yymmdd}-${raw}_${p.lang ?? 'Kor'}`) + (preview ? '-preview' : '');
const outDir = resolve(arg('--out') ?? join(dir, 'out'));
mkdirSync(outDir, { recursive: true });
for (const w of B.warnings) console.warn('⚠ 손질 못 함 —', w);
console.log(`[${name}] ${W}×${H} · ${output} · 코드 ${Object.values(B.pick).join('-')} · 장면:`, scenes.map((s) => `${s.type} ${s.start.toFixed(1)}+${s.dur.toFixed(1)}`).join(' · '), `= ${cfg.total.toFixed(1)}s`);

const stage = await openStage(B);
const { page, info } = stage;
// 배치 검사 — 장면마다 자리 잡은 순간에 글이 화면 밖으로 나가거나 작은 로고·고지와 겹치는지 잰다(2026-10-17 실측: perspective 로 모든 장면이 위로 쏠린 것을 아무 검사도 못 잡았다)
async function layoutCheck() {
  const out = [], hints = [];   // 위 16%(2026-11-08: 12% 는 인스타 상단 띠에 걸렸다)·아래 18% // hints — 안전 여백 경고(safeMargins 가 꺼진 옛 프로젝트는 실패로 세지 않는다 · 2026-11-08)
  for (const [i, sc] of scenes.entries()) {
    const t = sc.start + Math.max(0.6, sc.dur - 0.55 - 0.3 - (sc === scenes.at(-1) ? cfg.fadeOut : 0));
    await page.evaluate((x) => window.seek(x), t);
    const { res: bad, safe } = await page.evaluate((idx) => {
      const sc = document.querySelectorAll('#scenes > .scene')[idx]; if (!sc) return { res: [], safe: [] };
      const W = innerWidth, H = innerHeight, r = (e) => e.getBoundingClientRect();
      const vis = (e) => { const s = getComputedStyle(e); return s.opacity !== '0' && s.visibility !== 'hidden' && r(e).width > 0; };
      const texts = [...sc.querySelectorAll('.head, .kicker, .sub, .caption span, .item, .stat, .quote, .w, .chip, .card, .bar, .step, .offer, .bubble, .scene-tag')].filter(vis);
      const notices = [...document.querySelectorAll('#notices .notice')].filter((e) => getComputedStyle(e).opacity !== '0');
      const guards = [...document.querySelectorAll('#badge'), ...notices].filter((e) => getComputedStyle(e).opacity !== '0').map(r);
      const hit = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
      const res = [], safe = [];
      const label = (e) => (e.className || e.tagName) + ' 「' + e.textContent.trim().slice(0, 12) + '」';
      for (const e of texts) {
        const b = r(e), name = label(e);
        // 말풍선·주제 머리는 2026-11-08 에 검사에 들어왔다 — 옛 프로젝트의 판정이 바뀌지 않게 safeMargins 프로젝트에서만 실패로 센다
        const into = e.classList.contains('bubble') || e.classList.contains('scene-tag') ? safe : res;
        if (b.top < -2 || b.left < -2 || b.bottom > H + 2 || b.right > W + 2) into.push(name + ' 화면 밖');
        else if (guards.some((g) => hit(b, g))) into.push(name + ' 작은 로고·고지와 겹침');
      }
      // 말풍선이 머리글·자막 같은 다른 글을 덮으면 둘 다 못 읽는다(2026-11-08 시험) — safeMargins 프로젝트는 실패, 옛 프로젝트는 경고
      for (const e of texts.filter((x) => x.classList.contains('bubble'))) for (const o of texts) if (o !== e && !o.contains(e) && !e.contains(o) && hit(r(e), r(o))) safe.push(label(e) + ' 이(가) ' + label(o) + ' 을(를) 덮음');
      // 세로 안전 여백 — 인스타·릴스 UI 띠(위 16% · 아래 18%)에 글(화면 글·말풍선·자막·고지)이 들어가면 가려진다(2026-11-08 실측: 1편 머리글이 상단 UI 에 가렸다)
      const nb = document.body.classList.contains('notice-bottom') || document.body.classList.contains('notice-corner');   // 고지 맨 아래(사용자 선택) — 앱 UI 에 가려질 수 있음을 경고로만 남긴다
      if (H > W * 1.1) for (const e of [...texts, ...(nb ? [] : notices)]) { const b = r(e); if (b.height > 0 && (b.top < H * 0.16 || b.bottom > H * 0.82)) safe.push(label(e) + ` 안전 여백 안(위 ${Math.round(b.top / H * 100)}%~아래 ${Math.round(b.bottom / H * 100)}%)`); }
      // 가운데 — 세로 영상의 머리글·사진·자막·큰 숫자는 화면 가운데(2026-11-27 사용자: 왼쪽으로 치우쳐 보였다). 나란히 놓는 틀(splitbox·캐릭터)은 뺀다
      if (H > W * 1.1) for (const e of [...sc.querySelectorAll('.head, .stat, .caption span, .media')].filter(vis)) {
        if (e.closest('.splitbox, .char, .list, .steps')) continue;
        const b = r(e), off = (b.left + b.right) / 2 - W / 2;
        if (b.width > 0 && Math.abs(off) > W * 0.025) safe.push(label(e) + ` 가운데에서 ${off > 0 ? '오른쪽' : '왼쪽'}으로 ${Math.round(Math.abs(off) / W * 100)}% 벗어남`);
      }
      return { res, safe };
    }, i);
    for (const b of bad) out.push(`${i + 1}번째 장면(${sc.type}) — ${b}`);
    for (const b of safe) (p.safeMargins ? out : hints).push(`${i + 1}번째 장면(${sc.type}) — ${b}`);
  }
  return { out, hints };
}
const { out: layoutIssues, hints: safeHints } = await layoutCheck();
for (const x of layoutIssues) console.warn('⚠ 배치 —', x);
for (const x of safeHints) console.warn('⚠ 안전 여백(경고 · project.json 에 "safeMargins": true 를 적으면 실패로 잡는다) —', x);
const settled = (sc) => sc.start + Math.max(0.6, sc.dur - 0.55 - 0.3 - (sc === scenes.at(-1) ? cfg.fadeOut : 0));
// 가독성 검사(2026-11-09 사용자 지시: 배경에 글씨가 묻히지 않게 — 눈이 아니라 기계가 잰다)
//   대비   — 글 상자 아래 배경(글자만 투명하게 한 화면)과 글자색의 WCAG 대비. 배경은 가장 나쁜 10% 로 본다. 큰 글 3.0 · 보통 4.5 미만이면 실패
//   크기   — 글자 높이가 화면 높이의 2.2%(고지 1.6%) 미만이면 실패
//   얼굴   — 캐릭터(.char) 그림 위쪽 40%(얼굴 자리)를 다른 글·말풍선이 덮으면 실패(자기 말풍선 포함 — 말풍선은 얼굴 옆에 둔다)
async function legibilityCheck() {
  const out = [], unk = [];
  for (const [i, sc] of scenes.entries()) {
    await page.evaluate((x) => window.seek(x), settled(sc));
    const items = await page.evaluate((idx) => {
      const sc = document.querySelectorAll('#scenes > .scene')[idx]; if (!sc) return [];
      const r = (e) => e.getBoundingClientRect();
      const vis = (e) => { const s = getComputedStyle(e); let o = 1, x = e; while (x && x.nodeType === 1) { o *= Number(getComputedStyle(x).opacity); x = x.parentElement; } return s.visibility !== 'hidden' && o > 0.05 && r(e).width > 0 && e.textContent.trim(); };
      const sel = '.head, .kicker, .sub, .caption span, .item, .stat, .quote, .w, .chip, .card, .bar, .step, .offer, .bubble, .scene-tag .t, .scene-tag';
      const els = [...sc.querySelectorAll(sel)].filter(vis).filter((e, _, all) => !all.some((o) => o !== e && e.contains(o) && o.textContent.trim() === e.textContent.trim()));
      const notices = [...document.querySelectorAll('#notices .notice')].filter(vis);
      const rgba = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const v = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [v[0], v[1], v[2], v[3] ?? 1]; };
      const chars = [...sc.querySelectorAll('.char')].filter((e) => r(e).width > 0).map((e) => { const b = r(e); return { l: b.left, t: b.top, r: b.right, b: b.top + b.height * 0.4 }; });
      const keeps = [...sc.querySelectorAll('.keep')].map((e) => { const b = r(e); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; });   // 가리면 안 되는 자리(core.js keepZone)
      document.querySelectorAll('[data-lg]').forEach((e) => e.removeAttribute('data-lg'));
      return [...els.map((e) => [e, false]), ...notices.map((e) => [e, true])].map(([e, notice], k) => {
        e.setAttribute('data-lg', k);
        // 실제 글자가 든 요소(글자 노드의 부모) 중 가장 큰 글자의 색·크기를 쓴다 — 바깥 상자의 값은 안쪽 글과 다르다
        const tw = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let inner = e, best = 0;
        for (let n = tw.nextNode(); n; n = tw.nextNode()) if (n.textContent.trim()) { const f = parseFloat(getComputedStyle(n.parentElement).fontSize); if (f > best) { best = f; inner = n.parentElement; } }
        const s = getComputedStyle(inner), b = r(e.classList.contains('card') ? inner : e);   // 카드 안 단추 글은 카드가 아니라 단추 바탕과 견준다(2026-12-11 — 흰 카드·검은 단추를 «묻힘»으로 오판)
        const clipText = /text/.test(s.backgroundClip || s.webkitBackgroundClip || '');
        const fill = rgba(s.webkitTextFillColor || '');
        const ink = fill && fill[3] > 0 ? fill : rgba(s.color);
        const sh = (s.textShadow.match(/rgba?\([^)]+\)/) || [])[0];
        const stroke = parseFloat(s.webkitTextStrokeWidth || '0') > 0 ? rgba(s.webkitTextStrokeColor) : null;
        const face = chars.some((c) => b.left < c.r && b.right > c.l && b.top < c.b && b.bottom > c.t);
        return { k, notice, name: (e.className || e.tagName) + ' 「' + e.textContent.trim().slice(0, 12) + '」', box: [b.left, b.top, b.width, b.height], color: clipText ? null : ink, fs: parseFloat(s.fontSize), fw: Number(s.fontWeight) || 400, halo: stroke || (sh ? rgba(sh) : null), face: face && !e.closest('.char') ? true : face && e.classList.contains('bubble'), keep: !notice && keeps.some((c) => b.left < c.r && b.right > c.l && b.top < c.b && b.bottom > c.t) };
      });
    }, i);
    if (!items.length) continue;
    await page.evaluate(() => { const st = document.createElement('style'); st.id = '__lg'; st.textContent = '[data-lg], [data-lg] * { color: transparent !important; -webkit-text-fill-color: transparent !important; -webkit-text-stroke-color: transparent !important; text-shadow: none !important; }'; document.head.append(st); });
    const png = (await page.screenshot({ type: 'png' })).toString('base64');
    await page.evaluate(() => document.getElementById('__lg')?.remove());
    const res = await page.evaluate(async ({ png, items }) => {
      const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
      const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0);
      const k = img.width / innerWidth;
      const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
      const L = (r, gg, b) => 0.2126 * lin(r) + 0.7152 * lin(gg) + 0.0722 * lin(b);
      const ratio = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      return items.map((it) => {
        if (!it.color) return { ...it, ratio: null };
        const [x, y, w, h] = it.box.map((v) => Math.round(v * k));
        const X = Math.max(0, x), Y = Math.max(0, y), W2 = Math.min(c.width, x + w) - X, H2 = Math.min(c.height, y + h) - Y;
        if (W2 < 2 || H2 < 2) return { ...it, ratio: null };
        const d = g.getImageData(X, Y, W2, H2).data, step = Math.max(1, Math.round(Math.min(W2, H2) / 24));
        const rs = [];
        for (let yy = 0; yy < H2; yy += step) for (let xx = 0; xx < W2; xx += step) {
          const o = (yy * W2 + xx) * 4, a = it.color[3];
          const tr = it.color[0] * a + d[o] * (1 - a), tg = it.color[1] * a + d[o + 1] * (1 - a), tb = it.color[2] * a + d[o + 2] * (1 - a);   // 반투명 글자는 배경과 합성한 색
          let q = ratio(L(tr, tg, tb), L(d[o], d[o + 1], d[o + 2]));
          if (it.halo && it.halo[3] >= 0.5) q = Math.max(q, ratio(L(tr, tg, tb), L(it.halo[0], it.halo[1], it.halo[2])));   // 외곽선·그림자가 진하면 그 색과의 대비도 인정
          rs.push(q);
        }
        rs.sort((p, q) => p - q);
        return { ...it, ratio: rs[Math.floor(rs.length * 0.1)] };
      });
    }, { png, items });
    for (const it of res) {
      const at = `${i + 1}번째 장면(${sc.type}) — ${it.name}`;
      const big = it.fs >= H * 0.028 || (it.fs >= H * 0.022 && it.fw >= 700), need = big ? 3 : 4.5;
      if (it.ratio == null) unk.push(`${at} 대비 못 잼`);
      else if (it.ratio < need) out.push(`${at} 대비 ${it.ratio.toFixed(2)} (기준 ${need}) — 배경에 묻힘`);
      const min = it.notice ? H * 0.016 : H * 0.022;
      if (it.fs < min) out.push(`${at} 글자 ${Math.round(it.fs)}px (하한 ${Math.round(min)}px)`);
      if (it.face) out.push(`${at} 캐릭터 얼굴을 덮음`);
      if (it.keep) out.push(`${at} 가리면 안 되는 자리(제품·대상)를 덮음`);
    }
  }
  await page.evaluate(() => document.querySelectorAll('[data-lg]').forEach((e) => e.removeAttribute('data-lg')));
  return { out, unk };
}
const { out: legibility, unk: legibilityUnknown } = await legibilityCheck();
for (const x of legibility) console.warn('⚠ 가독성 —', x);
for (const x of legibilityUnknown) console.warn('? 가독성 못 잼 —', x);
const files = [];

if (stillAt != null) {
  const f = join(outDir, `${name}-${stillAt}s.png`);
  await shoot(page, stillAt, { path: f });
  console.log('→', f);
  await stage.close();
  process.exit(0);
}

if (output === 'still' || output === 'stills') {
  const list = output === 'still' ? [scenes[p.stillScene ?? 0]] : scenes;
  for (const [i, sc] of list.entries()) {
    const f = join(outDir, output === 'still' ? `${name}.png` : `${name}-${String(i + 1).padStart(2, '0')}.png`);
    await shoot(page, settled(sc), { path: f });
    files.push(f);
    console.log('→', f);
  }
  await stage.close();
} else {
  // ③ 프레임
  const silent = join(outDir, `.${name}.video.mp4`);
  const enc = spawn('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', silent], { stdio: ['pipe', 'inherit', 'inherit'] });
  const frames = Math.round(cfg.total * fps), started = Date.now();
  for (let i = 0; i < frames; i++) {
    const buf = await shoot(page, i / fps, { type: 'jpeg', quality: 92 });
    if (!enc.stdin.write(buf)) await new Promise((r) => enc.stdin.once('drain', r));
    if (i % 60 === 0) process.stdout.write(`\r프레임 ${i}/${frames} (${((Date.now() - started) / 1000).toFixed(0)}s)`);
  }
  enc.stdin.end();
  await new Promise((r, j) => enc.on('close', (c) => (c === 0 ? r() : j(new Error('ffmpeg 영상 인코딩 실패')))));
  await stage.close();
  console.log(`\r프레임 ${frames}/${frames} 완료`);

  // ④ 소리 — 음악(또는 무음) + 장면 효과음 + 내레이션 + 클립 원음
  const total = cfg.total, audio = join(ENGINE, 'audio');
  const inputs = [], parts = [];
  const add = (file, at, vol, label, pre = [], fx = '') => {
    inputs.push(...pre, '-i', file);
    const k = inputs.filter((x) => x === '-i').length - 1;
    parts.push(`[${k}:a]${fx}aresample=44100,aformat=channel_layouts=stereo,volume=${vol},adelay=${Math.round(at * 1000)}:all=1[${label}${k}]`);
    return `[${label}${k}]`;
  };
  const SFX = { lovely: { title: 'sparkle', compare: 'wipe', outro: 'sparkle', grid: 'sparkle' }, elegant: { title: 'air', compare: 'air', outro: 'air' },
    clean: { compare: 'slide', list: 'slide' }, bold: { kinetic: 'slide', compare: 'wipe' } }[cfg.look] ?? {};
  const voices = scenes.filter((s) => s.voiceFile).map((s) => add(s.voiceFile, s.start + 0.6, 1.6, 'v'));
  const clips = scenes.filter((s) => s.type === 'clip' && s.audio).map((s) => add(s.clipFile, s.start, s.volume ?? 1, 'c', ['-ss', String(s.clipFrom), '-t', String(s.dur)], s.denoise ? 'afftdn=nf=-25,highpass=f=80,' : ''));   // denoise — 잡음 줄이기(맥 안 · 무료)
  const sfx = p.sfx === false ? [] : scenes.flatMap((s) => (SFX[s.type] ? [add(join(audio, `${SFX[s.type]}.m4a`), s.start + 0.15, voices.length ? 0.45 : 0.32, 's')] : []));
  // 장면 효과음(2026-11-08 표준 v2): sc.sfx = [{file, at(장면 시작 기준 초), volume, license}] — 공통 창고 production/common/sfx/ 의 파일. 없으면 멈춘다(조용히 빼지 않는다)
  const sceneSfx = [];
  for (const s of scenes) for (const x of s.sfx ?? []) {
    const f = isAbsolute(x.file) ? x.file : resolve(dir, x.file);
    if (!existsSync(f)) throw new Error(`효과음이 없다: ${x.file} (장면 ${s.id ?? s.type})`);
    sfx.push(add(f, s.start + (x.at ?? 0), x.volume ?? 0.6, 'x', x.trim_s ? ['-t', String(x.trim_s)] : [], x.trim_s ? `afade=t=out:st=${Math.max(0, x.trim_s - 0.3)}:d=0.3,` : ''));   // trim_s: 긴 효과음(8초 알람)은 그만큼만 쓰고 0.3초 페이드
    sceneSfx.push({ scene: s.id ?? s.type, file: x.file, at: +(s.start + (x.at ?? 0)).toFixed(2), license: x.license ?? null });
  }
  cfg.sfx = sceneSfx;
  let bgm = null, musicInfo = null;
  if (p.music !== false) {
    const m = p.music ?? { file: { lovely: 'music-happy-times.m4a', elegant: 'music-just-keep-walking.m4a', clean: 'music-summer-fun.m4a', bold: 'music-funkee-monkeee.m4a' }[cfg.look] };
    // 곡 찾는 순서: 엔진 곡 → 음악 폴더(전에 쓴 곡) → project.json 기준 경로
    const lib = !isAbsolute(m.file) && existsSync(join(audio, m.file));
    const saved = !lib && !isAbsolute(m.file) && existsSync(join(MUSIC_HOME, m.file));
    const file = lib ? join(audio, m.file) : saved ? join(MUSIC_HOME, m.file) : resolve(dir, m.file);
    if (!existsSync(file)) throw new Error(`배경음악이 없다: ${m.file}`);
    // 곡 앞의 조용한 머리는 건너뛴다 — 첫 3초에 소리가 나야 한다(2026-12-03 사용자: 첫 3초 기준 예외 없음). start 를 정한 곡은 그대로
    if (m.start == null) { try { const s = execFileSync('sh', ['-c', `ffmpeg -hide_banner -nostats -t 15 -i "${file}" -af silencedetect=noise=-30dB:d=0.3 -f null - 2>&1`]).toString(); const e = s.match(/silence_start: 0(?:\.0+)?\s[\s\S]*?silence_end: ([\d.]+)/); if (e && +e[1] < 12) m.start = +(+e[1]).toFixed(2); } catch {} }
    const len = duration(file) - (m.start ?? 0);
    if (len < total) throw new Error(`배경음악이 영상보다 짧다: ${m.file} (${len.toFixed(1)}s < ${total.toFixed(1)}s) — 이어 붙이지 않는다, 다른 곡을 고른다`);
    musicInfo = { file: m.file, path: file, start: m.start ?? 0, ...(lib ? LICENSES[m.file] : saved ? savedLicenses()[m.file] : {}), ...(m.license ? { license: m.license, source: m.source, title: m.title, author: m.author } : {}) };
    inputs.push('-ss', String(m.start ?? 0), '-i', file);
    const k = inputs.filter((x) => x === '-i').length - 1;
    const vol = voices.length || clips.length ? 0.32 : 1.0;
    // 음악 흐름(2026-11-26 사용자): 장면 musicVol(0~1.5 배)이 있으면 그 장면 동안만 음량을 바꾼다 — 없으면 전과 같다
    const cue = scenes.filter((s) => Number.isFinite(s.musicVol) && s.musicVol >= 0 && s.musicVol <= 1.5);
    const volExpr = cue.length ? `volume='${vol}*(${cue.map((s) => `if(between(t,${s.start.toFixed(2)},${(s.start + s.dur).toFixed(2)}),${s.musicVol},1)`).join('*')})':eval=frame` : `volume=${vol}`;
    parts.push(`[${k}:a]aresample=44100,aformat=channel_layouts=stereo,${volExpr},atrim=0:${total},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.05[bgm]`);
    bgm = '[bgm]';
  }
  const fg = [...voices, ...clips];
  const tailFx = `apad=whole_dur=${total},atrim=0:${total},afade=t=out:st=${total - cfg.fadeOut}:d=${cfg.fadeOut},loudnorm=I=-14:TP=-1.5:LRA=11[out]`;   // 쇼츠·릴스 권장 음량
  let filter;
  if (!bgm && !fg.length && !sfx.length) filter = `anullsrc=r=44100:cl=stereo,atrim=0:${total}[out]`;
  else if (bgm && fg.length) filter = [...parts,
    `${fg.join('')}amix=inputs=${fg.length}:normalize=0,apad=whole_dur=${total},asplit=2[fg][key]`,   // ⚠️ apad 없으면 말이 끝나는 곳에서 트랙이 끊긴다
    `${bgm}[key]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=400[duck]`,
    `[duck][fg]${sfx.join('')}amix=inputs=${2 + sfx.length}:normalize=0,${tailFx}`].join(';');
  else { const all = [bgm, ...fg, ...sfx].filter(Boolean); filter = [...parts, `${all.join('')}amix=inputs=${all.length}:normalize=0,${tailFx}`].join(';'); }
  const mixed = join(outDir, `.${name}.audio.m4a`);
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...inputs, '-filter_complex', filter, '-map', '[out]', '-c:a', 'aac', '-b:a', '192k', mixed]);
  // 음량 2차 교정(2026-11-08 E04 시범): 한 번 지나는 loudnorm(동적)은 목소리·음악 섞임에 따라 -16.2 LUFS 로 어긋나 verify(-16~-12) 를 못 넘겼다 — 다시 재서 0.8 넘게 벗어나면 측정값으로 선형 보정
  try {
    const meas = JSON.parse((execFileSync('ffmpeg', ['-hide_banner', '-nostats', '-i', mixed, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], { stdio: ['ignore', 'pipe', 'pipe'] }).toString() + '').match(/\{[\s\S]*\}/)?.[0] ?? 'null') ?? JSON.parse(execFileSync('sh', ['-c', `ffmpeg -hide_banner -nostats -i "${mixed}" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/{/,/}/p'`]).toString());
    const I = Number(meas?.input_i);
    if (Number.isFinite(I) && Math.abs(I + 14) > 0.8) {
      const fixed = mixed.replace(/\.m4a$/, '.fix.m4a');
      execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-i', mixed, '-af', `loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=${meas.input_i}:measured_TP=${meas.input_tp}:measured_LRA=${meas.input_lra}:measured_thresh=${meas.input_thresh}:offset=${meas.target_offset}:linear=true`, '-ar', '44100', '-c:a', 'aac', '-b:a', '192k', fixed]);
      renameSync(fixed, mixed);
      console.log(`♫ 음량 2차 교정 ${I} → -14 LUFS`);
    }
  } catch (e) { console.log('⚠ 음량 2차 교정 건너뜀:', e.message.split('\n')[0]); }

  // ⑤ 합치기
  const final = join(outDir, `${name}.mp4`);
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-i', silent, '-i', mixed, '-c:v', 'copy', '-c:a', 'copy', '-movflags', '+faststart', final]);
  rmSync(silent); rmSync(mixed);
  files.push(final);
  console.log('→', final, `(${total.toFixed(1)}s · ${(statSync(final).size / 1e6).toFixed(1)}MB)`);
  if (musicInfo && !preview) musicInfo.saved = saveMusic(musicInfo);
  cfg.music = musicInfo;
}

/** 쓴 곡을 음악 폴더에 남긴다 — 같은 이름이 이미 있으면 복사하지 않고 «쓰인 영상»만 덧붙인다.
 *  ⚠️ 라이선스가 없는 곡은 남기지 않는다(다음에 «써도 되나»에 답할 수 없는 파일이 쌓인다) — verify 가 실패로 잡는다. */
function saveMusic(mi) {
  if (!mi.license) return null;
  try {
    mkdirSync(MUSIC_HOME, { recursive: true });
    const base = mi.file.split('/').pop();
    const dest = join(MUSIC_HOME, base);
    if (!existsSync(dest)) copyFileSync(mi.path, dest);
    const book = savedLicenses();
    const { path, saved, start, file, ...meta } = mi;
    const prev = book[base] ?? {};
    book[base] = { ...prev, ...meta, savedAt: prev.savedAt ?? new Date().toLocaleDateString('sv-SE') /* 맥의 현지 날짜 — UTC 로 적으면 하루 어긋난다 */, usedIn: [...new Set([...(prev.usedIn ?? []), name])] };
    writeFileSync(join(MUSIC_HOME, 'licenses.json'), JSON.stringify(book, null, 2));
    console.log('♪ 음악 폴더에 남김 →', dest);
    return dest;
  } catch (e) { console.error('음악 폴더에 남기지 못했다:', e.message); return null; }
}

// AI 비용 — 장부(ai/ledger.json)와 승인 기록에서 읽는다(최종 보고 · verify ⑧)
const { report: aiReport } = await import('./ai.mjs');
const aiLedger = aiReport(dir);
const aiApproved = existsSync(join(dir, 'ai/approved.json')) ? JSON.parse((await import('node:fs')).readFileSync(join(dir, 'ai/approved.json'), 'utf8')) : null;
const aiUsed = scenes.some((s) => s.aiGenerated) || B.narration || !!p.music?.author?.startsWith?.('lyria');

// ⑥ 기록 — verify.mjs 가 읽는다
const manifest = {
  name, project: projectFile, rendered: new Date().toISOString(), code: Object.values(B.pick).join('-'), output, width: W, height: H, fps,
  total: output === 'video' ? cfg.total : null, files,
  timeline: scenes.map((s) => ({ type: s.type, id: s.id, start: +s.start.toFixed(2), dur: +s.dur.toFixed(2), text: textOf(s), ...(s.orig ? { orig: s.orig } : {}), ...(s.design ? { design: true } : {}) })),   // text — verify ⑨ 「자막 양」이 장면마다 잰다
  notices: info.notices, requiredNotices: (p.notices ?? []).map((n) => n.text),
  text: allText(p), music: cfg.music ?? null, sfx: cfg.sfx ?? [], warnings: B.warnings,
  plan: p.plan ?? null, target: p.target ?? null, lang: p.lang ?? 'Kor', languages: p.languages ?? null, rules: p.rules ?? null, narrationOn: !!B.narration,
  ending: cfg.ending, endingAs: p.endingAs ?? null, hasLogo: !!cfg.brand.logo, contact: { cta: p.contact?.cta ?? null, qr: p.contact?.qr ? { head: p.contact.qr.head ?? null, label: p.contact.qr.label ?? null } : null, lines: (p.contact?.lines ?? []).map((l) => (typeof l === 'string' ? l : l.text)), link: p.contact?.link ?? null },
  pick: B.pick, layout: layoutIssues, safeMargins: !!p.safeMargins, safeHints, legibility, legibilityUnknown,
  ai: aiUsed ? { totalKrw: aiLedger.total, estimateKrw: aiApproved?.estimateKrw ?? null, budgetKrw: aiApproved?.budget ?? null, approved: aiApproved?.code ?? null, items: aiLedger.items.filter((x) => !x.failed).length, failed: aiLedger.items.filter((x) => x.failed).length } : null, narration: B.narration, references: p.references ?? [],
};
writeFileSync(join(outDir, `${name}.manifest.json`), JSON.stringify(manifest, null, 2));
console.log('→', join(outDir, `${name}.manifest.json`));
// 💳 과금 보고 — AI 를 썼으면 반드시 찍는다(2026-10-17 사용자 지시 · verify 도 같은 줄을 낸다)
if (manifest.ai) console.log(`💳 과금: 예상 ${manifest.ai.estimateKrw?.toLocaleString() ?? '?'}원 · 실제(장부) ${manifest.ai.totalKrw.toLocaleString()}원 · 상한 ${manifest.ai.budgetKrw?.toLocaleString() ?? '?'}원`);
