// 영상 종류에 맞는 템플릿 후보 — 3단계 «모양 방식 = 템플릿»일 때 채팅 질문과 brief.templates 를 만든다.
//
// 쓰는 법:  node tools/templates.mjs <종류> [--length 30] [--no-clip] [--json]
//   종류 = 홍보·광고 · 앱·서비스 소개 · 설명·교육 · 이야기·감성·브이로그 (questions.json kind 와 같은 글)
// ★ 정본은 templates.json(근거 세 곳 이상만 · 종류마다 많아야 10개). --no-clip 이면 실사 영상이 필요한 것(needsClip)을 뒤로 보낸다. 종료코드 1 = 모르는 종류.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ENGINE } from '../lib.mjs';

const args = process.argv.slice(2);
const kind = args[0];
const len = args.includes('--length') ? Number(args[args.indexOf('--length') + 1]) : null;
const T = JSON.parse(readFileSync(join(ENGINE, 'templates.json'), 'utf8')).templates;
const all = Object.entries(T).map(([id, t]) => ({ id, ...t }));
if (!all.some((t) => t.kinds.includes(kind))) { console.error(`모르는 종류 「${kind}」 — ${[...new Set(all.flatMap((t) => t.kinds))].join(' · ')}`); process.exit(1); }
// 종류가 맞는 것 → 주 종류(첫째)가 맞는 것 먼저 → (영상이 없으면) 사진으로 되는 것 먼저 → 길이가 가까운 것 먼저
const noClip = args.includes('--no-clip');
const score = (t) => (t.kinds[0] === kind ? 0 : 1) * 100 + (noClip && t.needsClip ? 50 : 0) + (len ? Math.abs(t.length - len) : 0);
const pick = all.filter((t) => t.kinds.includes(kind)).sort((a, b) => score(a) - score(b));
if (args.includes('--json')) { console.log(JSON.stringify(pick.map(({ id, name, why, needsClip, length, code, skeleton }) => ({ id, name, why, needsClip: !!needsClip, length, code, flow: skeleton.map((s) => s.role.split(' — ')[0]) })), null, 1)); process.exit(0); }
for (const t of pick) console.log(`${t.id} ${t.name}${t.needsClip ? ' (실사 영상 필요)' : ''} · 기본 ${t.length}초 · ${t.code}\n   ${t.why}\n   전개: ${t.skeleton.map((s) => s.role.split(' — ')[0]).join(' → ')}`);
