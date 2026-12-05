#!/usr/bin/env node
// 여정 비교 페이지 생성기 (login-kit journey.md J1~J3)
//   node build-journey.mjs <프로젝트 판정.json> <out.html>
// 종료코드 — 0 통과 · 1 빈칸·근거 없는 판정·누락 칸(고치고 다시) · 3 모름 남음(페이지는 만든다 · J3 에서 묻는다)
// 판정 파일의 꼴은 journey-sample.json. 기준 칸은 journey-baseline.json(이 파일 옆)에서 읽는다.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const [cfgPath, outPath] = process.argv.slice(2);
if (!cfgPath || !outPath) { console.error('쓰는 법: node build-journey.mjs <판정.json> <out.html>'); process.exit(1); }

const base = JSON.parse(fs.readFileSync(path.join(here, 'journey-baseline.json'), 'utf8'));
const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
const cfgDir = path.dirname(path.resolve(cfgPath));

// 기준이 낡았는가 — T 가입 파일의 마지막 커밋이 asOf 보다 새면 멈춘다(2026-11-16 사용자 지시 «어제 기준으로 확인»)
let baseStale = null; let baseUnknown = null;
if (base.source) {
  const repo = base.source.repo.replace(/^~/, process.env.HOME);
  if (!fs.existsSync(path.join(repo, '.git'))) baseUnknown = `기준 저장소 ${base.source.repo} 가 이 기기에 없어 기준이 낡았는지 모른다`;
  else {
    const { execFileSync } = await import('node:child_process');
    const last = execFileSync('git', ['-C', repo, 'log', '-1', '--format=%cs', '--', ...base.source.paths], { encoding: 'utf8' }).trim();
    if (last && last > base.source.asOf) baseStale = `기준(T ${base.source.asOf})이 낡았다 — T 가입 파일이 ${last} 에 바뀌었다. T 실제 화면·결정을 보고 journey-baseline.json·journey.md §1 을 고친 뒤 asOf 를 올린다`;
  }
}
// ExampleB 실제 화면 사진 — 기준과 같은 날짜여야 한다(2026-11-16 사용자 지시 «ExampleB 가 바뀌면 사진도 업데이트»)
const tDir = path.join(here, '..', 'exampleb-shots');
const tMan = JSON.parse(fs.readFileSync(path.join(tDir, 'manifest.json'), 'utf8'));
const tStale = base.source && tMan.asOf !== base.source.asOf
  ? `ExampleB 사진(${tMan.asOf})이 기준(${base.source.asOf})과 날짜가 다르다 — exampleb-shots 를 다시 찍고 manifest.json 의 asOf·captured 를 올린다` : null;
const VERDICT = ['있음', '다름', '없음'];
const SPLIT = ['a', 'b', 'c', 'unknown'];
const IMPACT = ['돈·데이터·보안', '자주', '나머지'];
const errors = [];
const shotGaps = []; // 사진이 빠진 «화면에 보이는 줄» — 모름(종료코드 3)으로 둔다: 견본처럼 아직 안 찍은 판정도 페이지는 만든다
const err = (id, msg) => errors.push(`${id}: ${msg}`);
const filled = (v) => typeof v === 'string' && v.trim() !== '';

/** 한 줄을 검사한다 — 있음이면 가름이 없어도 된다. 다름·없음이면 가름·근거, 실행 대상이면 영향·할 일까지 */
function check(id, r, { extra = false } = {}) {
  // 화면에 보이는 칸은 그 분야 초보자 말로 — 코드 이름·파일·줄 번호는 tech 칸(화면에 안 보임)에 둔다(2026-11-16 사용자 지시)
  for (const k of ['title', 'web', 'app', 'basis', 'action']) {
    if (filled(r[k]) && /[a-z][A-Z]|\.(tsx?|sql|mjs|json)\b|\bRPC\b|\d+줄/.test(r[k])) err(id, `${k} 에 코드 말이 있다 — 쉬운 말로 쓰고 코드 위치는 tech 칸에`);
  }
  // 문제·제안은 한 줄로 — 그림이 설명을 맡는다(2026-11-16 사용자 지시)
  for (const k of ['basis', 'action']) if (filled(r[k]) && r[k].length > 60) err(id, `${k === 'basis' ? '문제가' : '제안이'} ${r[k].length}자다 — 60자 안의 한 줄로(설명은 그림이 맡는다)`);
  if (!filled(r.web)) err(id, '웹 값이 비었다(해당 없으면 «—», 못 읽었으면 «못 읽음 — 까닭»)');
  if (!filled(r.app)) err(id, '앱 값이 비었다(해당 없으면 «—», 못 읽었으면 «못 읽음 — 까닭»)');
  if (!VERDICT.includes(r.verdict)) err(id, `판정은 ${VERDICT.join('/')} 중 하나`);
  if (r.verdict === '있음' && !extra) return;
  if (!SPLIT.includes(r.split)) err(id, '가름은 a/b/c/unknown 중 하나');
  if (extra && r.split === 'a') err(id, '프로젝트에만 있는 것은 가르기 질문 3부터 — a 가 될 수 없다(b/c/unknown)');
  if (!filled(r.basis)) err(id, '근거가 비었다 — 근거 없는 판정은 unknown 으로 둔다');
  if (r.revisit && r.split !== 'a') err(id, '재검토(revisit)는 질문 2 에서 a 로 갈린 것에만 붙인다');
  if (r.split === 'unknown' && !['a', 'c'].includes(r.suggest)) err(id, 'unknown 은 추천(suggest: a 또는 c)이 있어야 묻는다');
  if (['a', 'b', 'unknown'].includes(r.split)) {
    if (!IMPACT.includes(r.impact)) err(id, `영향은 ${IMPACT.join('/')} 중 하나`);
    if (!filled(r.action)) err(id, '할 일(action) 한 줄이 비었다');
  }
}

function embed(rel) {
  const p = path.resolve(cfgDir, rel);
  // 프로젝트 캡처는 temporary/ 에 임시로(J6 — 끝날 때 지울지·둘 곳을 묻는다) · ExampleB 사진은 기준 자료라 예외
  if (!p.startsWith(tDir) && !p.split(path.sep).includes('temporary')) err('shots', `캡처 ${rel} 가 temporary/ 밖에 있다 — 스킬이 찍은 사진은 temporary/ 에 둔다(J6)`);
  if (!fs.existsSync(p)) { err('shots', `없는 캡처 ${rel}`); return null; }
  const ext = path.extname(p).slice(1).replace('jpg', 'jpeg');
  return { name: path.basename(p), src: `data:image/${ext};base64,${fs.readFileSync(p).toString('base64')}` };
}

const rows = [];
for (const axis of base.axes) {
  for (const b of axis.rows) {
    const r = cfg.rows?.[b.id];
    if (!r) { err(b.id, `«${b.title}» 줄이 판정 파일에 없다`); continue; }
    check(b.id, r);
    const shots = {};
    for (const plat of ['web', 'app']) shots[plat] = (r.shots?.[plat] ?? []).map(embed).filter(Boolean);
    const tm = tMan.rows[b.id] ?? {};
    const tshots = {};
    for (const plat of ['web', 'app']) tshots[plat] = (tm[plat] ?? []).map((n) => embed(path.join(tDir, plat, `${n}.jpg`))).filter(Boolean);
    // 기준이 «—» 인 갈래는 그 줄의 대상이 아니다(시작 로고는 앱만 · 2026-11-16 사용자 지시)
    const only = b.web === '—' ? 'app' : b.app === '—' ? 'web' : null;
    // 화면에 보이는 항목은 사진으로 말한다 — 글로만 두지 않는다(2026-11-16 사용자 지시 «그림 각 2장으로 끝나는 설명»)
    if (b.screen) for (const p of ['web', 'app']) if (b[p] !== '—' && r[p] !== '—' && (!tshots[p].length || !shots[p].length)) shotGaps.push(`${b.id}: 화면에 보이는 줄인데 ${p === 'web' ? '웹' : '앱'} 사진이 ${!tshots[p].length ? 'ExampleB' : '프로젝트'} 쪽에 없다`);
    rows.push({ ...b, axis: axis.id, axisName: axis.name, ...r, shots, tshots, tnote: tm.note ?? '', only });
  }
}
for (const [i, x] of (cfg.extras ?? []).entries()) {
  const id = x.id ?? `X${i + 1}`;
  if (!filled(x.title)) err(id, '제목이 비었다');
  check(id, x, { extra: true });
  const shots = {};
  for (const plat of ['web', 'app']) shots[plat] = (x.shots?.[plat] ?? []).map(embed).filter(Boolean);
  rows.push({ ...x, id, axis: 'extra', axisName: '프로젝트에만', base: '—', shots });
}

// ExampleB 흐름 순서로 놓고 1, 2, 3… 번호를 붙인다(2026-11-16 사용자 지시 «전체 흐름별로 · 번호는 문자 없이»)
const flow = base.flow ?? [];
for (const ax of base.axes) for (const b of ax.rows) if (!flow.includes(b.id)) err(b.id, '기준 파일 flow 에 이 줄이 없다 — 흐름 순서 자리를 정한다');
for (const id of new Set(flow.filter((id, i) => flow.indexOf(id) !== i))) err(id, 'flow 에 두 번 들어 있다');
const pos = (r) => { const i = flow.indexOf(r.id); return i < 0 ? flow.length + rows.indexOf(r) : i; };
rows.sort((x, y) => pos(x) - pos(y));
// 같은 화면을 다른 점으로 보는 줄(group)은 대표 줄 카드에 합친다 — 번호도 대표 줄 하나
for (const r of rows) if (r.group && !rows.some((x) => x.id === r.group)) err(r.id, `group ${r.group} 이 없는 줄이다`);
let no = 0;
for (const r of rows) if (!r.group) r.no = ++no;
for (const r of rows) if (r.group) r.no = rows.find((x) => x.id === r.group)?.no;

/** 확정 카드 — 네 칸 고정 · 칸마다 영향 큰 순 위 4개(journey.md §2 «확정 질문») */
const rank = (r) => IMPACT.indexOf(r.impact);
const order = (a, b) => rank(a) - rank(b) || rows.indexOf(a) - rows.indexOf(b);
const diff = rows.filter((r) => r.verdict !== '있음' || r.axis === 'extra');
const buckets = {
  fix: diff.filter((r) => r.split === 'a' && !r.revisit).sort(order),
  skill: diff.filter((r) => r.split === 'b').sort(order),
  revisit: diff.filter((r) => r.split === 'a' && r.revisit).sort(order),
  unknown: diff.filter((r) => r.split === 'unknown').sort(order),
};
const card = Object.fromEntries(Object.entries(buckets).map(([k, v]) => [k, { top: v.slice(0, 4).map((r) => r.id), overflow: v.slice(4).map((r) => r.id) }]));

if (tStale) errors.unshift(tStale);
if (baseStale) errors.unshift(baseStale);
if (errors.length) {
  console.error(`판정 파일에 고칠 것 ${errors.length}건:`);
  for (const e of errors) console.error(`  · ${e}`);
  process.exit(1);
}

/* 정리할 자리 — 페이지가 놓인 폴더가 temporary/ 안일 때만 «의견 복사» 때 지울지 묻는다(2026-11-16 사용자 지시).
   temporary/ 밖이면 묻지 않는다 — 남의 폴더를 지우자고 할 수는 없다. 페이지는 목록을 보여 주기만 하고, 지우는 것은 받는 쪽(Claude)이다. */
const outDir = path.resolve(path.dirname(outPath));
const tmpAt = outDir.split(path.sep).lastIndexOf('temporary');
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]);
const cleanup = tmpAt < 0 ? null : {
  dir: outDir.split(path.sep).slice(tmpAt).join('/') + '/',
  abs: outDir,
  files: walk(outDir).length,
};
const data = { project: cfg.project, date: cfg.date, note: cfg.note ?? '', rows, card, cleanup, tInfo: `${tMan.tVersion} · ${tMan.captured} 찍음` };
const tpl = fs.readFileSync(path.join(here, 'journey-preview.html'), 'utf8');
const html = tpl
  .replace('__PROJECT__', String(cfg.project).replace(/[<&]/g, ''))
  .replace('/*__DATA__*/null', JSON.stringify(data).replace(/</g, '\\u003c'));
fs.writeFileSync(outPath, html);

const mb = (Buffer.byteLength(html) / 1048576).toFixed(1);
console.log(`만듦 ${outPath} (${mb}MB) — 줄 ${rows.length} · 차이 ${diff.length}`);
for (const [k, v] of Object.entries(card)) console.log(`  카드 ${k}: ${v.top.join(' ') || '없음'}${v.overflow.length ? ` · 넘침 ${v.overflow.join(' ')}` : ''}`);
if (Number(mb) > 15) { console.error('16MB 한도에 가깝다 — 캡처를 줄인다'); process.exit(1); }
if (shotGaps.length) { console.log(`사진 없는 화면 줄 ${shotGaps.length}건(종료코드 3):`); for (const g of shotGaps) console.log(`  · ${g}`); }
if (baseUnknown) { console.log(baseUnknown + '(종료코드 3)'); process.exit(3); }
if (shotGaps.length && !buckets.unknown.length) process.exit(3);
if (buckets.unknown.length) { console.log(`모름 ${buckets.unknown.length}건 — J3 에서 묻는다(종료코드 3)`); process.exit(3); }
