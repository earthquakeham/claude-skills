// 기획서 HTML — ① 기획 질문(questions.json) → ② 모양 고르기(options.json A~L) → ③ 확인·복사. 한 장으로 끝난다.
//
// 쓰는 법:  node picker.mjs <brief.json> <출력.html> [--look-only] [--serve]
//
// brief.json (탐색·조사·제안 단계의 결과):
//   { "title": "…",
//     "answers": { "<질문 id>": 값, "<id>_text": "…" },   // 내가 채운 가정값 — 화면에 «가정값 · 확인 필요»로 뜬다
//     "choices": { "<질문 id>": ["…"] },                    // 프로젝트에서 찾은 선택지(강점·자료·저장 경로) — 기본 선택지 앞에 붙는다
//     "sets": [ { "topic": "…", "message": "…", "emphasis": ["…"] } ], // 세트(주제·한 문장·강점 0~2) — 최대 편 수 + 2 개 이상(프로젝트 자료일 때 · 모자라면 exit 1)
//     "inbox": "<받는 폴더 절대경로>",                       // 사용자가 자기 로고·사진·음악을 넣는 곳 — 화면에 경로와 복사 단추
//     "recommend": "A1-B2-…",
//     "proposals": [ { "name", "code", "why", "previewScene"?, "refs": [ { "title", "url", "date", "pattern" } ] } ],
//     "templates": [ "T2", "T5", … ],                       // 템플릿 고르기 — templates.json 의 전개·모양을 제안 카드로 보인다(근거 포함)
//     "previewProject": "<project.json>",                    // 있으면 제안마다 «실제 내용»으로 첫 장면을 구워 보인다
//     "exclude": [ "A2", … ] }
// ★ 사용자는 끝에 «영상기획 {…}» 한 줄을 복사해 채팅에 붙인다 → apply_plan.mjs 가 project.json 으로 옮긴다.
// ★ 필수 질문이 하나라도 «확인 전»이면 복사가 막힌다 — render 의 planGate 와 verify ⑨ 가 같은 규칙을 본다.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { ENGINE, OPTIONS, decodeCode, migrateCode, CODE_VERSION, buildConfig, openStage, shoot } from './lib.mjs';
import { shootPreview, shootTemplate } from './previewkit.mjs';

const [briefFile, outFile] = process.argv.slice(2);
// --look-only: 기획 질문은 채팅 객관식으로 끝냈다 — 화면은 모양 고르기(2단계)부터 보인다(2026-10-29 범용화)
const lookOnly = process.argv.includes('--look-only');
if (!briefFile || !outFile) { console.error('쓰는 법: node picker.mjs <brief.json> <출력.html>'); process.exit(1); }
const brief = JSON.parse(readFileSync(resolve(briefFile), 'utf8'));
// 2026-10-19 글자 재배열 — codeVersion 2 표식이 없는 brief 의 모양 코드는 옛 글자로 보고 번역한다
if (brief.codeVersion !== CODE_VERSION) { for (const p of brief.proposals ?? []) p.code = migrateCode(p.code); if (brief.recommend) brief.recommend = migrateCode(brief.recommend); brief.exclude = (brief.exclude ?? []).map(migrateCode);
  console.warn(`brief 의 모양 코드를 새 글자로 번역했다(codeVersion ${CODE_VERSION} 를 적으면 그대로 쓴다)`); }
// 템플릿 — brief.templates 의 id 를 제안 카드로 펼친다(2026-10-29 사용자 「템플릿을 고를지 요소를 조립할지」 · 정본 templates.json)
const TPL = JSON.parse(readFileSync(join(ENGINE, 'templates.json'), 'utf8')).templates;
for (const id of brief.templates ?? []) {
  const t = TPL[id];
  if (!t) { console.error(`모르는 템플릿 ${id} — templates.json 의 T1~T${Object.keys(TPL).length} 중에서 고른다`); process.exit(1); }
  (brief.proposals ??= []).push({ name: t.name, code: t.code, template: id, needsClip: !!t.needsClip, why: t.why, flow: t.skeleton.map((x) => x.role.split(' — ')[0]), refs: t.refs });
}
// 템플릿 견본은 사용자 자료가 없으면 기본 견본(samples/demo)으로 굽는다 — 빈 카드로 내보내지 않는다
const previewProject = brief.previewProject ?? (brief.templates?.length ? join(ENGINE, '../samples/demo/project.json') : null);
const Q = JSON.parse(readFileSync(join(ENGINE, 'questions.json'), 'utf8'));
const rec = brief.recommend ? decodeCode(brief.recommend) : null;
const PREV = join(ENGINE, '../picker/previews');
const b64 = (f) => `data:image/jpeg;base64,${readFileSync(f).toString('base64')}`;
if (brief.inbox) mkdirSync(brief.inbox, { recursive: true });

// 제안 미리보기 — 실제 프로젝트 내용으로 제안마다 한 장(그 장면이 자리 잡은 순간)
// ★ 프로젝트 자료로 만들면 미리보기 설정이 반드시 있어야 한다 — 없으면 제안 카드가 빈 칸으로 나갔다(2026-10-19 사용자 「화면에 실제로 직관적으로」)
if (String(brief.answers?.useProject ?? '').startsWith('이 프로젝트') && !(brief.previewProject && existsSync(brief.previewProject))) {
  console.error('제안 미리보기 설정(brief.previewProject)이 없어 기획서를 만들지 않는다 — 실제 글로 장면 종류마다 하나씩(stat·kinetic·image·title·compare) 담은 project.json 을 만들어 적는다'); process.exit(1); }
// 제안마다 «첫 장면 종류(J)»에 맞는 장면을 미리보기 설정에서 찾는다 — previewScene 을 손으로 적지 않아도 된다
const firstScene = (code) => OPTIONS.B.options[(code.match(/B\d+/) ?? [])[0]]?.scene;   // B 첫 장면의 scene 이 정본
const shots = {};
if (previewProject && existsSync(previewProject)) {
  for (const p of brief.proposals ?? []) {
    if (p.template) {   // 템플릿은 전개 앞 장면 넷을 2×2 로 — 첫 장면만으로는 템플릿끼리 구분되지 않는다
      try { const f = join(PREV, `.tpl-${p.template}.jpg`); await shootTemplate({ tpl: TPL[p.template], out: f, projectFile: brief.previewProject }); shots[p.template] = b64(f); rmSync(f, { force: true }); }
      catch (e) { console.warn('템플릿 미리보기 실패:', p.template, e.message); }
      continue;
    }
    try {
      const B = await buildConfig(previewProject, { code: p.code });
      const stage = await openStage(B);
      const want = firstScene(p.code);
      const auto = B.scenes.findIndex((x) => x.type === want || (want === 'image' && x.type === 'screen'));
      const sc = B.scenes[p.previewScene ?? (auto >= 0 ? auto : 0)];
      const buf = await shoot(stage.page, sc.start + Math.max(0.6, sc.dur - 0.9), { type: 'jpeg', quality: 90 });
      await stage.close();
      const tmp = join(PREV, '.prop.jpg');
      writeFileSync(tmp, buf);
      execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-i', tmp, '-vf', 'scale=540:-1', '-q:v', '3', tmp + '.s.jpg']);
      shots[p.code] = b64(tmp + '.s.jpg');
      rmSync(tmp, { force: true }); rmSync(tmp + '.s.jpg', { force: true });
    } catch (e) { console.warn('제안 미리보기 실패:', p.name, e.message); }
  }
}

const SECS = Object.keys(OPTIONS).filter((k) => !k.startsWith('_'));   // '_groups' 는 2단계 묶음
// ★ 원래 설계의 «프로젝트 선택지» — 프로젝트 자료로 만들면 fromProject 질문마다 brief.choices 후보가 그 수 이상이어야 한다.
//   모자라면 기획서를 만들지 않는다(2026-10-18 — 주제·한 문장이 후보 없이 빈칸으로 나간 것을 아무것도 막지 못했다)
const isProject = !lookOnly && String(brief.answers?.useProject ?? '').startsWith('이 프로젝트');   // 모양만 볼 때는 기획 후보 검사를 하지 않는다
// 가정값이 «대신된» 일반 선택지를 가리키면 프로젝트 후보로 옮긴다
for (const [id, list] of Object.entries(brief.choices ?? {})) for (const c of list) if (c?.replaces && brief.answers) {
  const v = brief.answers[id]; if (Array.isArray(v)) brief.answers[id] = [...new Set(v.map((x) => (x === c.replaces ? c.label : x)))]; else if (v === c.replaces) brief.answers[id] = c.label; }
if (isProject) {
  const short = Q.questions.filter((q) => q.fromProject && (brief.choices?.[q.id]?.length ?? 0) < q.fromProject)
    .map((q) => `${q.id}(「${q.q}」 — 후보 ${brief.choices?.[q.id]?.length ?? 0}/${q.fromProject})`);
  if (short.length) { console.error('프로젝트 선택지가 모자라 기획서를 만들지 않는다 — brief.choices 에 채운다:\n  ' + short.join('\n  ')); process.exit(1); }
}
// ★ 주제·한 문장은 한 세트다(2026-10-19 사용자 지시) — brief.sets 의 {topic, message} 짝 하나가 제안 하나.
//   화면은 «지금 편 수 + setsExtra» 세트를 보이므로, 편 수를 최대로 올려도 모자라지 않게 «최대 편 수 + setsExtra» 개를 미리 받는다.
//   모자라면 기획서를 만들지 않는다 — 편 수를 늘린 순간 빈칸이 생기던 것(4편에 후보 3개)을 여기서 막는다.
const pairQ = Q.questions.find((q) => q.pairWith), epMax = Q.questions.find((q) => q.pairWith)?.maxSets ?? 10;   // 편 수 질문은 없다 — 세트 목록의 체크 수가 편 수(상한 maxSets)
// 강점은 세트의 셋째 칸(0~2개 · 2026-10-19 사용자 지시 「주제와 통합」) — 화면은 한 칸 글이므로 « · » 로 이어 둔다
const sets = (brief.sets ?? []).filter((s) => String(s?.topic ?? '').trim() && String(s?.message ?? '').trim())
  .map((s) => ({ ...s, emphasis: [].concat(s.emphasis ?? []).map((x) => String(x).trim()).filter(Boolean).slice(0, 2).join(' · ') }));
if (pairQ && isProject) {
  const need = epMax + (pairQ.setsExtra ?? 0);
  if (sets.length < need) { console.error(`세트가 모자라 기획서를 만들지 않는다 — brief.sets 에 {topic, message, emphasis} 세트를 ${need}개 이상(최대 ${epMax}편 + ${pairQ.setsExtra ?? 0}) 채운다 · 지금 ${sets.length}개`); process.exit(1); }
  const setIds = [pairQ.id, ...[].concat(pairQ.pairWith)];
  if (setIds.some((id) => brief.choices?.[id])) console.warn(`brief.choices.${setIds.join('·')} 는 쓰지 않는다 — 세트는 brief.sets 로 받는다`);
}
// ★ 항목마다 «영상에 어떻게 반영되나»(help) — 기획서 ⓘ 팝업의 내용이다(2026-10-19 사용자 지시). 칸이 하나라도 비면 기획서를 만들지 않는다:
//   설명할 수 없는 항목은 동작이 정해지지 않은 항목이다. 검사가 없으면 «검사 없음»이라고 적는다 — 빈칸으로 두지 않는다.
const helpMiss = [
  ...Q.questions.filter((q) => !q.pairOf).flatMap((q) => ['where', 'how', 'who', 'check', 'multi'].filter((k) => !String(q.help?.[k] ?? '').trim()).map((k) => `질문 ${q.id}.help.${k}`)),
  ...SECS.flatMap((k) => ['where', 'how', 'check', 'multi'].filter((f) => !String(OPTIONS[k].help?.[f] ?? '').trim()).map((f) => `모양 ${k}.help.${f}`)),
];
if (helpMiss.length) { console.error('«영상에 어떻게 반영되나» 설명이 빠져 기획서를 만들지 않는다 — questions.json·options.json 에 채운다:\n  ' + helpMiss.join('\n  ')); process.exit(1); }
// ★ --look-only 는 기획 답을 채팅에서 다 받았다는 뜻이다 — 필수 답이 빠졌으면 화면을 만들지 않는다(숨긴 1단계로 사용자를 보내지 않는다)
if (lookOnly) {
  const A = brief.answers ?? {};
  const applies = (q) => !q.projectOnly && Object.entries(q.if ?? {}).every(([k, c]) => { const v = [].concat(A[k] ?? []);
    return typeof c === 'string' && c.startsWith('!') ? !(v.length && v.every((x) => x === c.slice(1))) : [].concat(c).some((x) => v.includes(x)); });
  const empty = (q) => { const v = A[q.id]; return (v == null || v === '' || (Array.isArray(v) && !v.some((x) => String(x ?? '').trim()))) && !A[q.id + '_text']; };
  const miss = Q.questions.filter((q) => q.required && !q.pairOf && applies(q) && empty(q)).map((q) => `${q.id}(「${q.q}」)`);
  if (miss.length) { console.error('채팅에서 받지 않은 필수 답이 있어 모양 화면을 만들지 않는다 — brief.answers 에 채운다:\n  ' + miss.join('\n  ')); process.exit(1); }
}
const data = {
  title: brief.title ?? '영상 기획서', inbox: brief.inbox ?? null,
  lookOnly, userPreview: !!(brief.previewProject && existsSync(brief.previewProject)),   // 있으면 서버가 선택지 카드를 사용자 자료로 다시 굽는다(/opt)
  groups: Q.groups, lookGroups: OPTIONS._groups ?? [],
  isProject, sets,
  // 후보는 글자 하나 또는 {label, replaces} — replaces 는 같은 뜻의 일반 선택지를 지우고 그 자리를 대신한다(같은 뜻이 두 번 뜨던 것 · 2026-10-18 사용자 지적)
  questions: Q.questions.map((q) => { const ch = (brief.choices?.[q.id] ?? []).map((c) => (typeof c === 'string' ? { label: c } : c));
    const gone = ch.map((c) => c.replaces).filter(Boolean);
    return { ...q, project: ch.map((c) => c.label), options: [...new Set([...ch.map((c) => c.label), ...(q.options ?? []).filter((o) => !gone.includes(o))])] }; }),
  needsA: Object.fromEntries(Object.entries(OPTIONS.A.options).map(([k, o]) => [k, o.needs ?? []])),
  answers: brief.answers ?? {},
  options: Object.fromEntries(SECS.map((sec) => [sec, { name: OPTIONS[sec].name, why: OPTIONS[sec].why, help: OPTIONS[sec].help, required_unless: OPTIONS[sec].required_unless,
    items: Object.entries(OPTIONS[sec].options).map(([key, o]) => ({ key, label: o.label, desc: o.desc, needs: o.needs, paid: o.paid, sample: o.sample, off: (brief.exclude ?? []).includes(key) })) }])),
  defaults: Object.fromEntries(Object.entries(OPTIONS.C.options).map(([k, o]) => [k, o.defaults])),   // C 분위기 → 나머지 기본값
  order: SECS, show: SECS,   // 묶음 순서 = 알파벳 순서(2026-10-19)
  rec, proposals: (brief.proposals ?? []).map((p) => ({ ...p, shot: shots[p.template ?? p.code] ?? null })),
};
const pics = Object.fromEntries(SECS.flatMap((s) => Object.keys(OPTIONS[s].options)).map((k) => [k, join(PREV, `${k}.jpg`)]).filter(([, f]) => existsSync(f)).map(([k, f]) => [k, b64(f)]));

// 화면은 picker/ui/ 세 파일(토큰·컴포넌트 CSS · 컴포넌트 JS · 틀 HTML)이 쥔다 — 여기서는 끼워 한 장으로 낼 뿐이다(2026-10-18 사용자 지시 「컴포넌트화·토큰화」)
const UI = join(ENGINE, '../picker/ui');
const html = readFileSync(join(UI, 'planner.html'), 'utf8')
  .replace('/*__CSS__*/', () => readFileSync(join(UI, 'planner.css'), 'utf8'))
  .replace('/*__JS__*/', () => readFileSync(join(UI, 'planner.js'), 'utf8'))
  .replace('/*__DATA__*/', () => JSON.stringify(data).replace(/</g, '\\u003c'))
  .replace('/*__PICS__*/', () => JSON.stringify(pics));
writeFileSync(resolve(outFile), html);
console.log('→', resolve(outFile), `(${(html.length / 1024).toFixed(0)}KB)`);

// ── --serve: 받는 폴더에 «저장»까지 하려면 맥 안의 작은 서버로 연다(2026-10-17 사용자 지시 — 경로 지정·캡처 붙여넣기)
//    ★ 127.0.0.1 에만 열고 한 번 쓰는 토큰이 붙은 주소로만 받는다. 받는 것은 그림·영상·소리 파일뿐(크기 500MB 까지).
//    ★ 기획 복사 단추가 같은 글을 <brief 폴더>/plan.txt 에도 저장한다 — 사용자는 채팅에 «완료»만 적으면 된다.
if (process.argv.includes('--serve')) {
  const { createServer } = await import('node:http');
  const { randomBytes } = await import('node:crypto');
  const { copyFileSync, createReadStream, createWriteStream, readdirSync, statSync } = await import('node:fs');
  const { basename, dirname, extname } = await import('node:path');
  const token = randomBytes(12).toString('hex');
  const optDir = join(dirname(resolve(briefFile)), '.opt-cache'); mkdirSync(optDir, { recursive: true }); let optQueue = Promise.resolve();
  // 캐시 이름에 «굽는 규칙(previewkit)·미리보기 설정»의 지문을 넣는다 — 둘 중 하나가 바뀌면 옛 그림을 다시 쓰지 않는다
  const { createHash } = await import('node:crypto');
  const optVer = () => createHash('sha1').update(readFileSync(join(ENGINE, 'previewkit.mjs'))).update(existsSync(brief.previewProject ?? '') ? readFileSync(brief.previewProject) : '').digest('hex').slice(0, 8);
  const shotCache = new Map();   // 코드|first·last → 구운 그림(Promise)
  const inbox = brief.inbox;
  const OK = { image: /\.(png|jpe?g|webp|heic|gif)$/i, video: /\.(mp4|mov|m4v)$/i, audio: /\.(mp3|m4a|wav|aac)$/i };
  const kind = (n) => Object.keys(OK).find((k) => OK[k].test(n)) ?? null;
  const rolesFile = join(inbox, '_roles.json');
  const roles = () => (existsSync(rolesFile) ? JSON.parse(readFileSync(rolesFile, 'utf8')) : {});
  const safe = (n) => { let b = basename(String(n)).replace(/[\\/:*?"<>|]/g, '_').replace(/^\.+/, ''); if (!b) b = 'file'; let out = b, i = 1; while (existsSync(join(inbox, out))) out = b.replace(/(\.[^.]+)?$/, `-${i++}$1`); return out; };
  const guessRole = (n) => (/logo|로고/i.test(n) ? '로고' : kind(n) === 'video' ? '영상' : kind(n) === 'audio' ? '음악' : '사진');
  const body = (req) => new Promise((ok) => { const c = []; req.on('data', (d) => c.push(d)); req.on('end', () => ok(Buffer.concat(c))); });
  const server = createServer(async (req, res) => {
    const u = new URL(req.url, 'http://x');
    const send = (code, obj, type = 'application/json') => { res.writeHead(code, { 'content-type': type }); res.end(typeof obj === 'string' || Buffer.isBuffer(obj) ? obj : JSON.stringify(obj)); };
    if (u.searchParams.get('t') !== token) return send(403, '토큰이 맞지 않는다', 'text/plain; charset=utf-8');
    try {
      if (req.method === 'GET' && u.pathname === '/') return send(200, readFileSync(resolve(outFile)), 'text/html; charset=utf-8');
      if (req.method === 'GET' && u.pathname === '/files') {
        const r = roles();
        return send(200, readdirSync(inbox).filter((n) => !n.startsWith('.') && !n.startsWith('_') && kind(n)).map((n) => ({ name: n, type: kind(n), size: statSync(join(inbox, n)).size, role: r[n] ?? guessRole(n) })));
      }
      if (req.method === 'GET' && u.pathname.startsWith('/inbox/')) {
        const n = basename(decodeURIComponent(u.pathname.slice(7))), f = join(inbox, n);
        if (!kind(n) || !existsSync(f)) return send(404, '없음', 'text/plain; charset=utf-8');
        res.writeHead(200, { 'content-type': kind(n) === 'image' ? 'image/' + extname(n).slice(1).toLowerCase().replace('jpg', 'jpeg') : 'application/octet-stream' });
        return createReadStream(f).pipe(res);
      }
      if (req.method === 'POST' && u.pathname === '/upload') {
        const n = safe(u.searchParams.get('name') ?? 'file');
        if (!kind(n)) return send(415, '그림·영상·소리 파일만 받는다', 'text/plain; charset=utf-8');
        if (Number(req.headers['content-length'] ?? 0) > 500e6) return send(413, '500MB 를 넘는다', 'text/plain; charset=utf-8');
        await new Promise((ok, no) => req.pipe(createWriteStream(join(inbox, n))).on('finish', ok).on('error', no));
        return send(200, { name: n });
      }
      if (req.method === 'POST' && u.pathname === '/copy') {
        const { path } = JSON.parse((await body(req)).toString());
        const src = resolve(String(path).replace(/^~(?=\/)/, process.env.HOME));
        if (!existsSync(src) || !statSync(src).isFile()) return send(404, '그 경로에 파일이 없다', 'text/plain; charset=utf-8');
        if (!kind(src)) return send(415, '그림·영상·소리 파일만 가져온다', 'text/plain; charset=utf-8');
        if (statSync(src).size > 500e6) return send(413, '500MB 를 넘는다', 'text/plain; charset=utf-8');
        const n = safe(basename(src)); copyFileSync(src, join(inbox, n));
        return send(200, { name: n });
      }
      if (req.method === 'POST' && u.pathname === '/role') {
        const { name, role } = JSON.parse((await body(req)).toString());
        const r = roles(); r[basename(name)] = role; writeFileSync(rolesFile, JSON.stringify(r, null, 1));
        return send(200, { ok: true });
      }
      // 모양 요약의 «실제 결과물» — brief.previewProject 를 그 코드로 구워 첫 장면(first)·끝 장면(last) 한 장씩. 같은 요청은 다시 굽지 않는다
      if (req.method === 'GET' && u.pathname === '/shot') {
        if (!(brief.previewProject && existsSync(brief.previewProject))) return send(404, '미리보기 설정이 없다', 'text/plain; charset=utf-8');
        const code = String(u.searchParams.get('code') ?? ''), at = u.searchParams.get('at') === 'last' ? 'last' : 'first', key = code + '|' + at;
        if (!/^[A-L]\d{1,2}(-[A-L]\d{1,2})*$/.test(code)) return send(400, '코드가 아니다', 'text/plain; charset=utf-8');
        if (!shotCache.has(key)) shotCache.set(key, (async () => {
          const B = await buildConfig(brief.previewProject, { code }); const stage = await openStage(B);
          try { const sc = at === 'last' ? B.scenes.at(-1) : B.scenes[0]; return await shoot(stage.page, sc.start + Math.max(0.6, sc.dur - 0.9 - (at === 'last' ? B.cfg.fadeOut : 0)), { type: 'jpeg', quality: 85 }); }
          finally { await stage.close(); } })().catch((e) => { shotCache.delete(key); throw e; }));
        try { return send(200, await shotCache.get(key), 'image/jpeg'); } catch (e) { return send(500, '굽지 못했다: ' + e.message, 'text/plain; charset=utf-8'); }
      }
      // 선택지 카드 한 장을 사용자 자료로 굽는다(2026-10-29 사용자 「미리보기가 실사와 거리가 있다」) — 처음 볼 때만 굽고 작업 폴더에 남긴다.
      // 브라우저를 여럿 띄우지 않게 한 줄로 세운다(optQueue). 실패하면 404 — 화면은 기본 견본으로 돌아간다
      if (req.method === 'GET' && u.pathname === '/opt') {
        const key = String(u.searchParams.get('key') ?? ''), code = String(u.searchParams.get('code') ?? '');
        if (!(brief.previewProject && existsSync(brief.previewProject))) return send(404, '미리보기 설정이 없다', 'text/plain; charset=utf-8');
        if (!/^[A-L]\d{1,2}$/.test(key) || !OPTIONS[key[0]]?.options[key] || !/^[A-L]\d{1,2}(-[A-L]\d{1,2})*$/.test(code)) return send(400, '코드가 아니다', 'text/plain; charset=utf-8');
        const out = join(optDir, `${optVer()}-${code}--${key}.jpg`);
        if (!existsSync(out)) {
          const job = optQueue.then(() => existsSync(out) ? null : shootPreview({ sec: key[0], key, out, projectFile: brief.previewProject, baseCode: code }));
          optQueue = job.catch(() => {});
          try { await job; } catch (e) { return send(404, '굽지 못했다: ' + e.message, 'text/plain; charset=utf-8'); }
        }
        return send(200, readFileSync(out), 'image/jpeg');
      }
      if (req.method === 'POST' && u.pathname === '/plan') {
        const f = join(dirname(resolve(briefFile)), 'plan.txt'); writeFileSync(f, await body(req));
        console.log('기획 저장 →', f);
        return send(200, { file: f });
      }
      send(404, '없음', 'text/plain; charset=utf-8');
    } catch (e) { send(500, e.message, 'text/plain; charset=utf-8'); }
  });
  await new Promise((r) => server.listen(Number(process.env.PICKER_PORT ?? 0), '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/?t=${token}`;
  writeFileSync(join(dirname(resolve(briefFile)), '.planner-url'), url);
  console.log('기획서 열림 →', url);
  if (!process.argv.includes('--no-open')) execFileSync('open', [url]);
}

