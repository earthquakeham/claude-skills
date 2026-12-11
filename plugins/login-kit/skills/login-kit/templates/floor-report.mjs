#!/usr/bin/env node
/**
 * login-kit 하한선 판정 — 하한선 줄마다 붙인 «프로젝트 계약»을 돌려 통과 / 실패 / 모름 표를 낸다.
 *
 *   node floor-report.mjs <floor.json> [--md <out.md>] [--only <묶음>]
 *
 * floor.json — { "root": "<저장소 루트(이 파일 기준 상대·절대)>",
 *                "sets": { "login": [ { "id": "L1", "text": "…", "tests": ["tests/contract/x.test.mjs"], "cmd": "pnpm run guard:design" } ], … } }
 *   tests — node --test 로 돌릴 계약 파일(여럿이면 전부 통과해야 통과) · cmd — 셸 명령(종료코드 0 = 통과)
 *   둘 다 없으면 «모름»(계약이 없다). 파일이 없거나 테스트가 전부 skip 이면 «모름».
 *
 * 종료코드: 0 전부 통과 · 1 실패 있음 · 3 실패는 없지만 모름 있음(통과가 아니다) · 2 사용법 오류
 * 왜 3 인가 — 「검사하지 못했다」를 0 으로 내면 종료코드만 보는 호출부에 완전한 통과로 읽힌다.
 */
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const args = process.argv.slice(2);
const cfgPath = args[0];
if (!cfgPath || cfgPath.startsWith('--')) {
  console.error('사용법: node floor-report.mjs <floor.json> [--md <out.md>] [--only <묶음>]');
  process.exit(2);
}
const opt = (k) => { const i = args.indexOf(k); return i > 0 ? args[i + 1] : null; };
const cfg = JSON.parse(readFileSync(cfgPath, 'utf8'));
const root = resolve(dirname(resolve(cfgPath)), cfg.root ?? '.');
if (!existsSync(root)) { console.error(`root 가 없다: ${root}`); process.exit(2); }
const only = opt('--only');
const sets = Object.entries(cfg.sets ?? {}).filter(([k]) => !only || k === only);
if (!sets.length) { console.error('sets 가 비었다(또는 --only 이름이 없다)'); process.exit(2); }

const TIMEOUT = Number(process.env.FLOOR_TIMEOUT_MS ?? 120000); // 한 계약이 이보다 길면 «모름»(실패로 섞지 않는다)
const cache = new Map(); // 같은 계약 파일을 여러 줄이 쓰면 한 번만 돈다
function runTest(file) {
  if (cache.has(file)) return cache.get(file);
  const abs = resolve(root, file);
  let r;
  if (!existsSync(abs)) r = { state: 'unknown', why: `계약 파일 없음: ${file}` };
  else {
    const t0 = Date.now();
    const p = spawnSync(process.execPath, ['--test', '--test-reporter=tap', abs], { cwd: root, encoding: 'utf8', env: process.env, timeout: TIMEOUT, maxBuffer: 64 << 20 });
    const sec = Math.round((Date.now() - t0) / 1000);
    if (process.env.FLOOR_VERBOSE) console.error(`  ${file} ${sec}s status=${p.status}${p.signal ? ' ' + p.signal : ''}`);
    const out = `${p.stdout}\n${p.stderr}`;
    const num = (k) => Number((out.match(new RegExp(`^# ${k} (\\d+)`, 'm')) ?? [])[1] ?? 0);
    const [pass, fail, skip] = [num('pass'), num('fail'), num('skipped') || num('skip')];
    if (p.error || p.signal) r = { state: 'unknown', why: `${file}: 끝까지 못 돌았다(${p.error?.code ?? p.signal} · ${sec}s)` };
    else if (p.status !== 0 || fail > 0) r = { state: 'fail', why: `${file}: 실패 ${fail || `?(종료코드 ${p.status})`}건` };
    else if (pass === 0) r = { state: 'unknown', why: `${file}: 통과한 시험 0건(skip ${skip})` };
    else r = { state: 'pass', why: skip ? `${file}: skip ${skip}건 섞임` : '' };
  }
  cache.set(file, r);
  return r;
}
function runCmd(cmd) {
  if (cache.has(`$ ${cmd}`)) return cache.get(`$ ${cmd}`);
  const p = spawnSync(cmd, { cwd: root, shell: true, encoding: 'utf8', env: process.env, timeout: TIMEOUT, maxBuffer: 64 << 20 });
  const r = p.error || p.signal ? { state: 'unknown', why: `\`${cmd}\` 끝까지 못 돌았다(${p.error?.code ?? p.signal})` }
    : p.status === 0 ? { state: 'pass', why: '' } : { state: 'fail', why: `\`${cmd}\` 종료코드 ${p.status}` };
  cache.set(`$ ${cmd}`, r);
  return r;
}

const rows = [];
for (const [set, lines] of sets) {
  for (const l of lines) {
    const parts = [...(l.tests ?? []).map(runTest), ...(l.cmd ? [runCmd(l.cmd)] : [])];
    let state, why;
    if (!parts.length) { state = 'unknown'; why = l.why || '계약이 없다'; }
    else if (parts.some((x) => x.state === 'fail')) { state = 'fail'; why = parts.filter((x) => x.state === 'fail').map((x) => x.why).join(' · '); }
    else if (parts.some((x) => x.state === 'unknown')) { state = 'unknown'; why = parts.filter((x) => x.state === 'unknown').map((x) => x.why).join(' · '); }
    else { state = 'pass'; why = parts.map((x) => x.why).filter(Boolean).join(' · '); }
    rows.push({ set, id: l.id, text: l.text, state, why, by: [...(l.tests ?? []).map((t) => t.replace(/^.*\//, '').replace(/\.test\.mjs$/, '')), ...(l.cmd ? [l.cmd] : [])].join(' · ') });
  }
}
const label = { pass: '통과', fail: '실패', unknown: '모름' };
const md = ['| 묶음 | 줄 | 하한선 | 판정 | 계약 | 까닭 |', '|---|---|---|---|---|---|',
  ...rows.map((r) => `| ${r.set} | ${r.id} | ${r.text} | ${label[r.state]} | ${r.by || '—'} | ${r.why || ''} |`)].join('\n');
const n = (s) => rows.filter((r) => r.state === s).length;
const summary = `하한선 ${rows.length}줄 — 통과 ${n('pass')} · 실패 ${n('fail')} · 모름 ${n('unknown')}`;
const out = opt('--md');
if (out) writeFileSync(out, `${summary}\n\n${md}\n`);
console.log(`${md}\n\n${summary}`);
process.exit(n('fail') ? 1 : n('unknown') ? 3 : 0);
