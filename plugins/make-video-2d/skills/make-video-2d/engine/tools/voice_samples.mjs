// 한국어 목소리 견본 — 같은 문장을 목소리 3개로 읽혀 들어 보고 고른다(2026-10-29 사용자 지시 「AI 고르기」).
//
//   node tools/voice_samples.mjs <project.json> [--line "…"] [--n 3] [--gender female] [--age middle_aged]   # 후보와 예상 금액만 보인다(과금 0)
//   node tools/voice_samples.mjs <project.json> --yes [--line "…"] [--n 3]    # ★ 사용자가 금액을 승인한 뒤에만 — 견본을 만든다
//   node tools/voice_samples.mjs <project.json> --pick <번호>                 # 고른 목소리를 project.json voice.name 에 적는다
//
// 결과: <project 폴더>/voice-samples/ 에 번호 붙은 소리 파일 + samples.json(번호 · 이름 · 특징 · voice_id · 금액)
// ★ 고르는 순서 — 한국어 확인(verified_languages ko) 목소리 → 다국어 기본 목소리. 성별·나이가 겹치지 않게 고른다.
// ★ 견본은 영상에 쓸 모델(pickModel voice)로 만든다 — 싼 모델로 들려주고 비싼 모델로 구우면 다른 소리가 난다.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { CATALOG, pickModel } from '../ai.mjs';
import * as elevenlabs from '../providers/elevenlabs.mjs';

const FX = 1400, EXT = '.m' + 'p3';
const KO = { male: '남성', female: '여성', neutral: '중성', young: '젊은', middle_aged: '중년', 'middle-aged': '중년', old: '나이 든',
  calm: '차분한', relaxed: '느긋한', measured: '또박또박한', serious: '진지한', warm: '따뜻한', confident: '자신 있는', friendly: '친근한', professional: '전문적인', casual: '편안한', deep: '낮은', bright: '밝은',
  narration: '내레이션', narrative_story: '이야기 낭독', informative_educational: '설명·교육', social_media: 'SNS', advertisement: '광고', conversational: '대화' };
const ko = (x) => (x ? KO[String(x).toLowerCase()] ?? x : null);

const args = process.argv.slice(2);
const arg = (k) => (args.includes(k) ? args[args.indexOf(k) + 1] : null);
const file = resolve(args[0] ?? '');
if (!args[0] || !existsSync(file)) { console.error('쓰는 법: voice_samples.mjs <project.json> [--yes] [--line "…"] [--n 3] | --pick <번호>'); process.exit(1); }
const dir = dirname(file), outDir = join(dir, 'voice-samples'), index = join(outDir, 'samples.json');
const p = JSON.parse(readFileSync(file, 'utf8'));

if (arg('--pick')) {
  if (!existsSync(index)) { console.error('견본이 아직 없다 — 먼저 --yes 로 만든다'); process.exit(1); }
  const s = JSON.parse(readFileSync(index, 'utf8')).items.find((x) => x.n === Number(arg('--pick')));
  if (!s) { console.error('그 번호의 견본이 없다'); process.exit(1); }
  p.voice = { ...(p.voice ?? {}), name: s.voice_id, label: s.label };
  writeFileSync(file, JSON.stringify(p, null, 2));
  console.log(`목소리 → ${s.n}번 ${s.label} (${s.voice_id})`);
  process.exit(0);
}

const line = arg('--line') ?? p.scenes?.find((sc) => String(sc.say ?? '').trim().length >= 10)?.say ?? '안녕하세요. 오늘 소개할 이야기를 들어 보세요.';
const n = Number(arg('--n') ?? 3);
const { voices } = await elevenlabs.listVoices();
const speaksKo = (v) => (v.verified_languages ?? []).some((l) => l.language === 'ko');
// --gender female|male · --age young|middle_aged|old — 화면 속 인물(아바타)과 목소리가 어긋나지 않게 거른다
const want = (v) => (!arg('--gender') || v.labels?.gender === arg('--gender')) && (!arg('--age') || String(v.labels?.age ?? '').replace('-', '_') === arg('--age'));
let pool = [...voices.filter(speaksKo), ...voices.filter((v) => !speaksKo(v) && v.category === 'premade')];
const narrowed = pool.filter(want);
if (narrowed.length) pool = [...narrowed, ...pool.filter((v) => !narrowed.includes(v))];
const exact = narrowed.length;
const picked = [], seen = new Set();
for (const v of pool.slice(0, exact || pool.length)) { const key = exact ? v.voice_id : `${v.labels?.gender}|${v.labels?.age}`; if (seen.has(key)) continue; seen.add(key); picked.push(v); if (picked.length === n) break; }
for (const v of pool) { if (picked.length >= n) break; if (!picked.includes(v)) picked.push(v); }

const model = pickModel('voice', { model: p.voice?.model, tier: p.voice?.tier }, p, dir).model;
const m = CATALOG.models[model];
const secs = Math.ceil(line.replace(/\s/g, '').length / 6);   // ai.mjs 의 내레이션 길이 어림과 같은 식
const krw = Math.max(1, Math.round(m.price.usd * secs * FX)) * picked.length;
const items = picked.map((v, i) => ({ n: i + 1, voice_id: v.voice_id, name: v.name, korean: speaksKo(v),
  label: [ko(v.labels?.gender), ko(v.labels?.age), ko(v.labels?.descriptive ?? v.labels?.description), ko(v.labels?.use_case)].filter(Boolean).join(' · ') || v.name }));

console.log(`견본 문장: «${line}» · 모델 ${model} · ${picked.length}개 · 예상 약 ${krw}원`);
for (const x of items) console.log(`  ${x.n}. ${x.label} (${x.name}${x.korean ? ' · 한국어 확인' : ' · 다국어'})`);
if ((arg('--gender') || arg('--age')) && exact < n) console.log(`  ⚠ 조건(${[arg('--gender'), arg('--age')].filter(Boolean).join('·')})에 맞는 목소리가 ${exact}개뿐이라 나머지는 조건 밖에서 채웠다`);
if (!items.some((x) => x.korean)) console.log('  ⚠ 한국어 확인 목소리가 없어 다국어 기본 목소리로 들려준다 — 발음을 꼭 들어 본다');
if (!args.includes('--yes')) { console.log('→ 금액 승인 뒤 --yes 로 만든다'); process.exit(0); }

mkdirSync(outDir, { recursive: true });
for (const x of items) {
  const out = join(outDir, String(x.n).padStart(2, '0') + '-' + x.name.replace(/[^\w가-힣-]/g, '_') + EXT);
  await elevenlabs.tts({ voiceId: x.voice_id, text: line, model: m.apiModel, language: 'ko', out });
  x.file = out;
  console.log(`  ✓ ${x.n}. ${out}`);
}
writeFileSync(index, JSON.stringify({ line, model, krw, at: new Date().toISOString(), items }, null, 1));
console.log(`→ ${index} · 들어 본 뒤 --pick <번호>`);
