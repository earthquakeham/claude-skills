// 연결 점검(무료) — 키·모델 활성화·경로·요금제 제약을 과금 없이 확인한다.
//   node tools/connect_test.mjs
// 종료코드: 0 전부 통과 · 1 실패 있음 · 3 확인 못 한 항목(키 없음 등)
// ★ 영상 경로는 일부러 형식이 틀린 요청을 보내 «인증 통과 + 형식 거절»만 본다 — 작업이 만들어지지 않아 0원.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as bp from '../providers/byteplus.mjs';
import * as el from '../providers/elevenlabs.mjs';
import { Unavailable } from '../providers/http.mjs';

const CATALOG = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), '../ai/catalog.json'), 'utf8'));
const results = [];
async function check(name, fn) {
  try { const r = await fn(); results.push({ name, verdict: r.verdict ?? 'pass', note: r.note ?? '' }); }
  catch (e) { results.push({ name, verdict: e instanceof Unavailable ? 'UNKNOWN' : 'FAIL', note: e.message.slice(0, 160) }); }
}
const models = Object.entries(CATALOG.models);

let ids = [];
await check('BytePlus 키·모델 목록', async () => { ids = (await bp.listModels()).data.map((m) => m.id); return { note: `${ids.length}개` }; });
for (const [k, m] of models.filter(([, m]) => m.provider === 'byteplus'))
  await check(`BytePlus 모델: ${k}`, async () => (ids.includes(m.apiModel) ? { note: m.apiModel } : { verdict: 'FAIL', note: `${m.apiModel} 없음(콘솔에서 활성화 확인)` }));
for (const [k, m] of models.filter(([, m]) => m.adapter === 'byteplus-video'))
  await check(`BytePlus 영상 경로(0원): ${k}`, async () => { const r = await bp.probeVideoEndpoint(m.apiModel); return r.ok ? { note: '인증 통과' } : { verdict: 'FAIL', note: r.note }; });

await check('ElevenLabs 키·목소리 목록', async () => ({ note: `${(await el.listVoices()).voices.length}개` }));
await check('ElevenLabs 영상 API 요금제', async () => {
  try { await el.listVideoGenerations(); return { note: '사용 가능(Pro 이상)' }; }
  catch (e) { if (e.status === 402) return { verdict: 'LIMIT', note: 'Pro 요금제 이상 필요 → 아바타는 MCP 연결 도구로' }; throw e; }
});

for (const r of results) console.log(`${r.verdict.padEnd(7)} ${r.name}  ${r.note}`);
process.exit(results.some((r) => r.verdict === 'FAIL') ? 1 : results.some((r) => r.verdict === 'UNKNOWN') ? 3 : 0);
