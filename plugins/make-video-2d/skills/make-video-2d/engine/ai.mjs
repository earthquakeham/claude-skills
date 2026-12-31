// 과금 AI — 계획(plan) → 사용자 승인 → 실행(run) → 장부·최종 보고. 무료로 되는 일은 여기 오지 않는다.
//
//   node ai.mjs plan <project.json>                         # 예상 비용·무료 대안 표 + 승인 코드 (과금 0)
//   node ai.mjs run  <project.json> --approve <코드> [--budget-krw 5000]   # 승인된 계획만 실행
//   node ai.mjs report <project.json>                       # 장부 → 실제 쓴 돈
//   node ai.mjs choose <project.json> [--set k=모델,…]       # AI 고르기 — 종류마다 후보·금액·강점·약점·상황 추천 / 고른 것을 p.aiModel 에
//   node ai.mjs tiers                                       # 종류별 세 등급(최고 품질·최저 비용·최고 가성비) · 연결 상태
//   node ai.mjs --selftest                                  # 자체 시험 — 네트워크·키·과금 없이 고르기·추정·승인 관문을 본다(2026-11-21 사용자)
//
// ★ 승인 코드는 «그 계획의 지문»이다. 계획이 한 글자라도 바뀌면 코드가 달라져 실행이 막힌다
//   — 사용자가 본 계획과 다른 것이 돌 수 없다.
// ★ 금액 상한(budget)을 넘는 계획은 실행하지 않는다. 같은 요청(같은 지문)은 결과를 다시 쓴다(0원).
// ★ 종료코드: 0 완료 · 1 실패/거부 · 3 모름(키 없음·미연결 모델 — 검사하지 못했다)
// 무엇을 만들 수 있나(project.json):
//   장면·항목의 "ai": { "kind": "image"|"video", "prompt": "…", "model"?, "refs"?: [그림], "aspect"?, "seconds"?, "resolution"?, "image"?: 첫 장면 그림 }
//   최상위 "characters": [ { "id": "mina", "prompt": "…", "poses": ["정면 미소", "손 흔들기"] } ]  → 장면에서 "char:mina:0"
//   최상위 "music": { "ai": { "prompt": "…", "model"? } }
//   "narration": true → 목소리(TTS) 비용도 계획에 든다(굽기는 render 가 한다 — 승인 없으면 render 가 멈춘다)
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync, realpathSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, extname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { secret, SKILL_ENV } from './env.mjs';
import * as byteplus from './providers/byteplus.mjs';
// 그림 형식 바꾸기 — 운영체제별: 맥은 sips, 그 밖은 ffmpeg(이 스킬의 필수 도구)
const convertImage = (src, out, fmt) => process.platform === 'darwin'
  ? execFileSync('sips', ['-s', 'format', fmt, src, '--out', out], { stdio: 'ignore' })
  : execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-i', src, out], { stdio: 'ignore' });
import * as elevenlabs from './providers/elevenlabs.mjs';
import { dataUri } from './providers/http.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
export const CATALOG = JSON.parse(readFileSync(join(HERE, 'ai/catalog.json'), 'utf8'));
const FX = CATALOG.fx.KRW_per_USD;
const won = (usd) => Math.round(usd * FX);
const sha = (o) => createHash('sha1').update(JSON.stringify(o)).digest('hex');
const hasBin = (b) => { try { execFileSync('which', [b], { stdio: 'ignore' }); return true; } catch { return false; } };   // 내 맥에서 도는 모델(local)의 «연결» = 명령이 깔려 있나
export class Unavailable extends Error {}

/** project.json → 과금 작업 목록. 같은 입력이면 같은 지문(id) — 결과 파일 이름이기도 하다 */
export function jobsOf(projectFile) {
  const dir = dirname(resolve(projectFile));
  const p = JSON.parse(readFileSync(projectFile, 'utf8'));
  const jobs = [];
  const ref = (f) => (isAbsolute(f) || f.startsWith('char:') ? f : resolve(dir, f));
  const add = (kind, spec, where) => {
    const { model, tier, note } = pickModel(kind, spec, p, dir);
    // Veo(gemini 영상)는 길이를 4·6·8초만 받는다 — 5초를 보내면 400(durationSeconds out of bound · 2026-10-19 실측 · 6건 전부 실패). 올림으로 맞추고 견적도 그 길이로 센다
    const snapSec = (s) => (s == null ? s : s <= 4 ? 4 : s <= 6 ? 6 : 8);
    const seconds = kind === 'video' && CATALOG.models[model]?.provider === 'gemini' ? snapSec(spec.seconds) : spec.seconds;
    const body = { kind, model, prompt: spec.prompt, refs: (spec.refs ?? []).map(ref), image: spec.image ? ref(spec.image) : undefined,
      aspect: spec.aspect ?? p.ratio ?? '9:16', seconds, resolution: spec.resolution, size: spec.size };
    const id = sha(body).slice(0, 16);
    const ext = { image: '.png', video: '.mp4', music: '.mp3', voice: '.wav', avatar: '.mp4' }[kind];
    jobs.push({ id, ...body, tier, note, where, out: join(dir, 'ai', `${kind}-${id}${ext}`) });
  };
  for (const c of p.characters ?? []) (c.poses ?? ['정면']).forEach((pose, n) => {
    // 첫 자세를 기준 그림으로 삼아 나머지가 같은 캐릭터로 나오게 한다(참조 그림 입력)
    // sheet:false — 사진형 가상 인물(같은 사람·같은 구도에서 한 곳만 바꾼다 · 전·후 시뮬레이션용). 기본은 일러스트 캐릭터 시트
    const prompt = c.sheet === false ? (n ? `${c.prompt}\n${c.same ?? 'Keep the exact same person, face, hair, clothing, lighting, background and framing as the reference image. Change ONLY this:'} ${pose}` : `${c.prompt}\n${pose}`)
      : `${c.prompt}. 포즈: ${pose}. 단색 밝은 배경, 전신, 캐릭터 시트 한 컷`;
    add('image', { prompt, model: c.model, tier: c.tier, refs: n ? [`char:${c.id}:0`] : c.refs ?? [], aspect: c.aspect ?? (c.sheet === false ? '3:4' : '1:1') }, `char:${c.id}:${n}`);
  });
  (p.scenes ?? []).forEach((sc, i) => {
    if (sc.ai) add(sc.ai.kind ?? (sc.type === 'clip' ? 'video' : 'image'), sc.ai, `scenes[${i}]`);   // kind: image·video·avatar
    (sc.items ?? []).forEach((it, j) => it?.ai && add('image', it.ai, `scenes[${i}].items[${j}]`));
    for (const k of ['left', 'right']) if (sc[k]?.ai) add('image', sc[k].ai, `scenes[${i}].${k}`);
  });
  if (p.music?.ai) add('music', p.music.ai, 'music');
  if (p.narration) {
    const chars = (p.scenes ?? []).map((s) => s.say ?? '').join('').replace(/\s/g, '').length;
    const vt = pickModel('voice', { model: p.voice?.model, tier: p.voice?.tier }, p, dir);
    if (chars) jobs.push({ id: sha({ v: p.voice, says: p.scenes.map((s) => s.say) }).slice(0, 16), kind: 'voice', model: vt.model, tier: vt.tier, note: vt.note,
      seconds: Math.ceil(chars / 6), where: 'narration', out: null, note: 'render 가 장면마다 굽는다' });
  }
  return { dir, p, jobs };
}

/** 등급 → 모델. 고르는 순서: 장면 model > 장면 tier > project aiModel(사용자가 고른 모델) > project aiTier > env MV_<종류>_TIER > value.
 *  고른 등급이 미연결이고 그 등급에 fallback 이 있으면(영상 value → Veo Fast) 그것으로 대신하고 note 에 남긴다. */
export function pickModel(kind, spec = {}, p = {}, dir) {
  const r = pickRaw(kind, spec, p, dir);
  // 종료된 모델은 공식 후속 모델로 — 종료일이 지나면 저절로 바꾸고 표에 남긴다
  const m = CATALOG.models[r.model];
  if (m?.retire && new Date().toISOString().slice(0, 10) >= m.retire && m.replacedBy) return { ...r, model: m.replacedBy, note: `${r.model} ${m.retire} 종료 → ${m.replacedBy}${r.note ? ' · ' + r.note : ''}` };
  return r;
}
function pickRaw(kind, spec, p, dir) {
  if (spec.model && spec.model !== 'auto') return { model: spec.model, tier: '지정' };
  // 2026-10-29 «AI 고르기» 단계 — 사용자가 종류마다 고른 모델(ai.mjs choose --set)
  if (!spec.tier && p.aiModel?.[kind] && CATALOG.models[p.aiModel[kind]]) return { model: p.aiModel[kind], tier: '고름' };
  const tier = spec.tier ?? p.aiTier?.[kind] ?? secret(`MV_${kind.toUpperCase()}_TIER`, dir) ?? 'value';
  const t = CATALOG.tiers[kind]?.[tier];
  if (!t) return { model: CATALOG.defaults[kind], tier, note: `등급 「${tier}」 없음 — 기본값` };
  // 참고 그림(인물·제품)을 지켜야 하는 그림은 참고 그림을 가장 잘 따르는 Gemini 3 Pro Image(2026-12-02 Sound Pointer 제품 사진 실측 · 2026-12-03 사용자: 상황에 따라 제공사를 골라 씀)
  if (kind === 'image' && !spec.tier && (spec.refs ?? []).length && !unusable(REF_IMAGE)) return { model: REF_IMAGE, tier: '상황', note: '참고 그림을 지켜야 하는 그림 — Gemini 3 Pro Image' };
  if (unusable(t.model) && t.fallback) {
    const alt = [t.fallback].flat().find((m) => !unusable(m));
    if (alt) return { model: alt, tier, note: `${t.model} 쓸 수 없음(${downWhy(t.model)}) → ${alt} 로 대신` };
  }
  return { model: t.model, tier };
}
// 쓸 수 없다 = 목록에 없거나(어댑터 없음) · 내 맥 모델인데 명령이 안 깔렸다
const REF_IMAGE = 'gemini-3-pro-image';
const providerDown = (id) => !!CATALOG.provider_status?.[CATALOG.models[id]?.provider]?.down;
const downWhy = (id) => (providerDown(id) ? CATALOG.provider_status[CATALOG.models[id].provider].why : !CATALOG.models[id] ? '어댑터 없음' : '미연결');
const unusable = (id) => !CATALOG.models[id] || providerDown(id) || (CATALOG.models[id].local && !hasBin(CATALOG.models[id].bin));
const priceOf = (id) => { const m = CATALOG.models[id], u = CATALOG.unconnected[id]; if (m?.via === 'mcp') return 'ElevenLabs 크레딧(단가 비공개)'; if (m) return `$${m.price.usd}/${{ image: '장', second: '초', song: '곡', clip: '클립' }[m.price.unit] ?? m.price.unit}${m.retire ? ` (${m.retire} 종료)` : ''}`; if (!u) return '?';
  return u.usd != null ? `$${u.usd}/장` : u.usd_per_second != null ? `$${u.usd_per_second}/초` : u.usd_per_minute != null ? `$${u.usd_per_minute}/분` : u.usd_per_1m_chars != null ? `$${u.usd_per_1m_chars}/100만 자` : '?'; };
const statusOf = (id, dir) => { if (providerDown(id)) return `⛔ 막힘 — ${downWhy(id)}`; if (CATALOG.models[id]?.via === 'mcp') return '✅ MCP 연결 도구(Claude 가 만든다)'; if (CATALOG.models[id]?.local) return hasBin(CATALOG.models[id].bin) ? '✅ 내 맥(0원)' : `⬜ ${CATALOG.models[id].bin} 없음(uv tool install omnivoice)`; if (CATALOG.models[id]) return secret(CATALOG.models[id].key ?? 'GEMINI_API_KEY', dir) ? '✅ 사용 가능' : '⬜ 키 없음'; const u = CATALOG.unconnected[id]; if (!u) return '?';
  return `⬜ 키 ${u.key} ${secret(u.key, dir) ? '채워짐' : '비어 있음'} · 어댑터 없음`; };

/** 종류별 세 등급 표 — `node ai.mjs tiers` · plan 아래에도 쓰인 종류만 붙는다 */
export function tierTable(kinds = Object.keys(CATALOG.tiers), dir) {
  const name = { quality: '최고 품질', cheap: '최저 비용', value: '최고 가성비' };
  const lines = ['| 종류 | 등급 | 모델 | 가격 | 상태 | 왜 |', '|---|---|---|---|---|---|'];
  for (const k of kinds) for (const [tid, t] of Object.entries(CATALOG.tiers[k] ?? {})) {
    const cur = (secret(`MV_${k.toUpperCase()}_TIER`, dir) ?? 'value') === tid ? ' ◀ 기본' : '';
    lines.push(`| ${k} | ${name[tid]}(${tid})${cur} | ${t.model} | ${priceOf(t.model)} | ${statusOf(t.model, dir)}${t.fallback && unusable(t.model) ? ` → 대신 ${t.fallback}` : ''} | ${t.why} |`);
  }
  return lines.join('\n');
}

export function estimate(job) {
  const m = CATALOG.models[job.model];
  if (!m) return { usd: null, why: CATALOG.unconnected[job.model] ? `미연결(${priceOf(job.model)}) — ${statusOf(job.model)}` : '목록에 없는 모델' };
  // MCP 전용(아바타) — ai.mjs 는 부르지 못한다. Claude 가 ElevenLabs 연결 도구로 만들기 전에 따로 승인받는다
  if (m.via === 'mcp') return { usd: null, mcp: true, units: job.seconds ?? null, unit: 'second', why: 'MCP 전용 — Claude 가 ElevenLabs 연결 도구로 만든다(크레딧 단가 비공개 · 만들기 전 따로 승인)' };
  const price = m.price.by?.[job.resolution] ?? m.price.by?.[job.size] ?? m.price.usd;
  const units = m.price.unit === 'second' ? (job.seconds ?? (job.kind === 'music' ? 30 : 6)) : 1;   // 어댑터 기본 길이와 같게(음악 30초 · 영상 6초)   // image·song·clip 은 한 개 단위
  return { usd: price * units, units, unit: m.price.unit, tier: m.tier };
}

// 무료 대안 — 계획표에 나란히 보여 준다(과금은 무료로 안 될 때만)
const FREE = { avatar: '자막+사진(말하는 사람 없이)', image: '내 사진·엔진 장면(글·도형)·배경 지우기(Vision)', video: '내 실사 클립·사진 슬라이드(켄 번스)', music: '엔진 곡·음악 폴더 곡', voice: '자막만(목소리 없음)' };

export function plan(projectFile) {
  const { dir, jobs } = jobsOf(projectFile);
  const rows = jobs.map((j) => {
    const e = estimate(j);
    const cached = j.out && existsSync(j.out);
    return { ...j, est: e, cached, krw: cached || e.usd == null ? 0 : won(e.usd) };
  });
  const code = sha(rows.map(({ id, model, kind }) => ({ id, model, kind }))).slice(0, 8);
  const total = rows.reduce((s, r) => s + r.krw, 0);
  // 보이는 워터마크가 있는 모델은 막는다(2026-10-17 사용자 지시) — 모르면(기록 없음) 막는다
  for (const r of rows) { const w = CATALOG.models[r.model]?.watermark; if (r.est.usd != null && (!w || w.visible)) r.est = { usd: null, why: !w ? '워터마크 여부 기록 없음 — catalog 에 확인해 적는다' : '보이는 워터마크가 남는 모델' }; }
  const blocked = rows.filter((r) => r.est.usd == null && !r.est.mcp);
  return { dir, rows, code, total, blocked };
}

function printPlan(pl, budget) {
  console.log('| # | 무엇 | 모델(등급) | 양 | 예상 | 보이는 워터마크 | 무료 대안 |\n|---|---|---|---|---|---|---|');
  pl.rows.forEach((r, i) => console.log(`| ${i + 1} | ${r.kind} ${r.where} | ${r.model}(${r.tier ?? '-'}${r.note ? ' · ' + r.note : ''}) | ${r.est.units ?? '-'} ${r.est.unit ?? ''} | ${r.cached ? '0원(이미 있음)' : r.est.mcp ? '⚙ ' + r.est.why : r.est.usd == null ? '⚠ ' + r.est.why : `${r.krw.toLocaleString()}원`} | ${CATALOG.models[r.model]?.watermark?.visible === false ? '없음' : '?'} | ${FREE[r.kind]} |`));
  console.log(`\n합계 약 ${pl.total.toLocaleString()}원 (1달러=${FX}원 어림 · 상한 ${budget.toLocaleString()}원)`);
  console.log(`승인 코드: ${pl.code}`);
  // 등급을 바꾸고 싶을 때 — 쓰인 종류의 세 등급을 나란히(바꾸면 계획·코드가 달라진다)
  console.log('\n고를 수 있는 등급 (project.json "aiTier": {"video": "quality"} 또는 장면 "tier" 로 바꾼다)');
  console.log(tierTable([...new Set(pl.rows.map((r) => r.kind))], pl.dir));
}

// ── 어댑터 — Gemini(키 하나로 그림·영상·음악·목소리) ─────────────────
function geminiKey(dir) {
  const k = secret('GEMINI_API_KEY', dir);
  if (!k) throw new Unavailable(`GEMINI_API_KEY 가 없다 — ${SKILL_ENV} 에 채운다(채팅에 붙이지 않는다)`);
  return k;
}
const API = 'https://generativelanguage.googleapis.com/v1beta';
async function call(key, path, body) {
  const r = await fetch(`${API}/${path}`, { method: body ? 'POST' : 'GET', headers: { 'x-goog-api-key': key, 'content-type': 'application/json' }, body: body && JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`Gemini ${r.status}: ${j.error?.message ?? r.statusText}`);
  return j;
}
const inline = (f) => ({ inline_data: { mime_type: extname(f).toLowerCase() === '.png' ? 'image/png' : 'image/jpeg', data: readFileSync(f).toString('base64') } });

// ── 어댑터 — BytePlus(영상·그림) · ElevenLabs(음악) ─────────────────
// key 인자는 쓰지 않는다 — providers/* 가 같은 env.mjs 로 직접 읽는다(needKey 가 미리 있는지만 확인)
const SEEDREAM_SIZE = { '9:16': '1440x2560', '16:9': '2560x1440', '1:1': '2048x2048', '3:4': '1728x2304', '4:3': '2304x1728', '2:3': '1664x2496', '3:2': '2496x1664' };
const BYTEPLUS_ADAPTERS = {
  async 'byteplus-image'(key, j, resolveRef) {
    const refImages = await Promise.all(j.refs.map((f) => dataUri(resolveRef(f))));
    const tmp = j.out.replace(/\.png$/, '.src.jpg');
    const res = await byteplus.image({ model: CATALOG.models[j.model].apiModel, prompt: j.prompt, size: j.size ?? SEEDREAM_SIZE[j.aspect] ?? '2K', refImages, out: tmp });
    // 결과는 JPEG — 이름(.png)과 내용이 같도록 바꾼다
    convertImage(tmp, j.out, 'png');
    (await import('node:fs')).rmSync(tmp, { force: true });
    if (res.meta?.usage) j.usage = res.meta.usage;
  },
  async 'byteplus-video'(key, j, resolveRef) {
    const res = await byteplus.video({ model: CATALOG.models[j.model].apiModel, prompt: j.prompt, ratio: j.aspect, duration: j.seconds ?? 6, resolution: j.resolution ?? '720p',
      firstFrame: j.image ? await dataUri(resolveRef(j.image)) : undefined, refImages: await Promise.all(j.refs.map((f) => dataUri(resolveRef(f)))), out: j.out });
    if (res.meta?.usage) j.usage = res.meta.usage;   // 실제 토큰 — 초당 가격 추정식과 견준다
  },
  async 'elevenlabs-music'(key, j) {
    await elevenlabs.music({ prompt: j.prompt, seconds: j.seconds ?? 30, out: j.out });
  },
};

const ADAPTERS = {
  ...BYTEPLUS_ADAPTERS,
  async image(key, j, resolveRef) {
    const parts = [{ text: j.prompt }, ...j.refs.map((f) => inline(resolveRef(f)))];
    const res = await call(key, `models/${j.model}:generateContent`, { contents: [{ parts }], generationConfig: { responseModalities: ['IMAGE'], imageConfig: { aspectRatio: j.aspect } } });
    const part = res.candidates?.[0]?.content?.parts?.find((x) => x.inlineData ?? x.inline_data);
    if (!part) throw new Error('그림이 오지 않았다: ' + JSON.stringify(res.candidates?.[0]?.finishReason ?? res.promptFeedback ?? {}));
    writeFileSync(j.out, Buffer.from((part.inlineData ?? part.inline_data).data, 'base64'));
  },
  async video(key, j, resolveRef) {
    const inst = { prompt: j.prompt };
    if (j.image) { const f = resolveRef(j.image); inst.image = { bytesBase64Encoded: readFileSync(f).toString('base64'), mimeType: inline(f).inline_data.mime_type }; }
    let op = await call(key, `models/${j.model}:predictLongRunning`, { instances: [inst], parameters: { aspectRatio: j.aspect, durationSeconds: j.seconds ?? 6, ...(j.resolution ? { resolution: j.resolution } : {}) } });
    for (let i = 0; !op.done && i < 90; i++) { await new Promise((r) => setTimeout(r, 10000)); op = await call(key, op.name); process.stdout.write('.'); }
    if (!op.done) throw new Error('영상 생성이 15분 안에 끝나지 않았다: ' + op.name);
    if (op.error) throw new Error('영상 생성 실패: ' + op.error.message);
    const uri = op.response?.generateVideoResponse?.generatedSamples?.[0]?.video?.uri;
    if (!uri) throw new Error('영상 주소가 없다: ' + JSON.stringify(op.response ?? {}).slice(0, 300));
    const r = await fetch(uri, { headers: { 'x-goog-api-key': key } });
    if (!r.ok) throw new Error('영상 내려받기 실패 ' + r.status);
    writeFileSync(j.out, Buffer.from(await r.arrayBuffer()));
  },
  /** OpenAI GPT Image — 참조 그림이 있으면 /images/edits(같은 사람 유지), 없으면 /images/generations. 결과는 b64_json */
  async 'openai-image'(key, j, resolveRef) {
    const size = j.size ?? ({ '16:9': '1536x1024', '1:1': '1024x1024' }[j.aspect] ?? '1024x1536');
    const quality = j.quality ?? 'high';
    let r;
    if (j.refs.length) {
      const fd = new FormData();
      fd.append('model', j.model); fd.append('prompt', j.prompt); fd.append('size', size); fd.append('quality', quality);
      for (const ref of j.refs) { const f = resolveRef(ref); fd.append('image[]', new Blob([readFileSync(f)], { type: inline(f).inline_data.mime_type }), f.split('/').pop()); }
      r = await fetch('https://api.openai.com/v1/images/edits', { method: 'POST', headers: { authorization: `Bearer ${key}` }, body: fd });
    } else {
      r = await fetch('https://api.openai.com/v1/images/generations', { method: 'POST', headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' }, body: JSON.stringify({ model: j.model, prompt: j.prompt, size, quality, n: 1 }) });
    }
    const res = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(`OpenAI ${r.status}: ${res.error?.message ?? r.statusText}`);
    const b64 = res.data?.[0]?.b64_json;
    if (!b64) throw new Error('그림이 오지 않았다: ' + JSON.stringify(res).slice(0, 300));
    writeFileSync(j.out, Buffer.from(b64, 'base64'));
    if (res.usage) j.usage = res.usage;   // 실제 토큰 — 장부에 남긴다(예상과 견주기)
  },
  /** Gemini Omni — /interactions 한 번에 동기로 돌아온다. 길이 지정 없음(3~10초). 비율은 9:16·16:9 만 */
  async omni(key, j, resolveRef) {
    const aspect = ['16:9', '1:1'].includes(j.aspect) && j.aspect === '16:9' ? '16:9' : '9:16';
    let input = j.prompt;
    if (j.image) { const f = resolveRef(j.image); input = [{ type: 'image', data: readFileSync(f).toString('base64'), mime_type: inline(f).inline_data.mime_type }, { type: 'text', text: j.prompt }]; }
    const res = await call(key, 'interactions', { model: j.model, input, response_format: { type: 'video', aspect_ratio: aspect, ...(j.resolution ? { resolution: j.resolution } : {}), delivery: 'uri' },
      ...(j.image ? { generation_config: { video_config: { task: 'image_to_video' } } } : {}), background: false, store: true, stream: false });   // 2026-12-02 실호출: delivery uri 는 store=true 가 있어야 한다(400)
    const item = (res.steps ?? []).filter((x) => x.type === 'model_output').flatMap((x) => x.content ?? []).find((x) => x.type === 'video');
    if (!item) { writeFileSync(j.out + '.response.json', JSON.stringify(res, (k, v) => (typeof v === 'string' && v.length > 200 ? v.slice(0, 200) + '…' : v), 2)); throw new Error('영상이 오지 않았다 — 응답을 ' + j.out + '.response.json 에 남겼다'); }
    if (item.data) { writeFileSync(j.out, Buffer.from(item.data, 'base64')); return; }
    // uri 로 오면 파일이 준비될 때까지 기다렸다 받는다
    const id = item.uri.match(/files\/[^/:?]+/)?.[0];
    for (let i = 0; id && i < 60; i++) { const f = await call(key, id); if (f.state === 'ACTIVE') break; await new Promise((r) => setTimeout(r, 5000)); }
    const r = await fetch(id ? `${API}/${id}:download?alt=media` : item.uri, { headers: { 'x-goog-api-key': key } });
    if (!r.ok) throw new Error('영상 내려받기 실패 ' + r.status);
    writeFileSync(j.out, Buffer.from(await r.arrayBuffer()));
  },
  async music(key, j) {
    const res = await call(key, `models/${j.model}:generateContent`, { contents: [{ parts: [{ text: j.prompt }] }] });
    const part = res.candidates?.[0]?.content?.parts?.find((x) => (x.inlineData ?? x.inline_data));
    if (!part) {
      // 응답 모양을 남긴다(긴 데이터는 자른다) — 다음 사람이 형식을 짐작하지 않게
      writeFileSync(j.out + '.response.json', JSON.stringify(res, (k, v) => (typeof v === 'string' && v.length > 200 ? v.slice(0, 200) + '…' : v), 2));
      throw new Error('음악이 오지 않았다 — 응답을 ' + j.out + '.response.json 에 남겼다');
    }
    writeFileSync(j.out, Buffer.from((part.inlineData ?? part.inline_data).data, 'base64'));
  },
};

async function run(projectFile, code, budget) {
  const pl = plan(projectFile);
  if (code !== pl.code) { console.error(`승인 코드가 지금 계획과 다르다(지금 ${pl.code}) — 계획이 바뀌었다. plan 을 다시 보여 주고 승인받는다.`); return 1; }
  if (pl.blocked.length) { console.error('미연결·모르는 모델이 있다:', pl.blocked.map((r) => r.model).join(', ')); return 3; }
  if (pl.total > budget) { console.error(`예상 ${pl.total}원이 상한 ${budget}원을 넘는다 — 실행하지 않는다`); return 1; }
  // 키는 실제로 부를 것이 있을 때만 찾는다 — 전부 이미 있으면 키 없이도 승인 기록을 새로 쓴다
  const keys = {};
  const needKey = (model) => {
    const name = CATALOG.models[model]?.key ?? 'GEMINI_API_KEY';
    if (keys[name]) return keys[name];
    const k = secret(name, pl.dir);
    if (!k) throw new Unavailable(`${name} 가 비어 있다 — ${SKILL_ENV} 의 그 칸을 채운다(채팅에 붙이지 않는다)`);
    return (keys[name] = k);
  };
  mkdirSync(join(pl.dir, 'ai'), { recursive: true });
  const ledgerFile = join(pl.dir, 'ai', 'ledger.json');
  const ledger = existsSync(ledgerFile) ? JSON.parse(readFileSync(ledgerFile, 'utf8')) : [];
  const outOf = Object.fromEntries(pl.rows.map((r) => [r.where, r.out]));
  const resolveRef = (f) => (f.startsWith('char:') ? outOf[f] : f);
  let spent = 0, failed = 0; const mcpJobs = [];
  for (const r of pl.rows) {
    if (r.kind === 'voice' || r.cached) continue;   // 목소리는 render 가 · 이미 있는 것은 0원
    if (r.est.mcp) { mcpJobs.push({ code: pl.code, project: resolve(projectFile), where: r.where, kind: r.kind, model: r.model, prompt: r.prompt, aspect: r.aspect, seconds: r.seconds, refs: r.refs, out: r.out });
      console.log(`▷ ${r.kind} ${r.where} (${r.model}) — MCP: 아래 지시서대로 Claude 가 연결 도구로 만들고 \`node ai.mjs import\` 로 들인다`); continue; }
    if (spent + r.krw > budget) { console.error(`상한 도달 — ${r.where} 부터 멈춘다`); failed++; break; }
    process.stdout.write(`▶ ${r.kind} ${r.where} (${r.model}) `);
    try {
      await ADAPTERS[CATALOG.models[r.model]?.adapter ?? r.kind](needKey(r.model), r, resolveRef);
      spent += r.krw;
      ledger.push({ at: new Date().toISOString(), code: pl.code, where: r.where, kind: r.kind, model: r.model, units: r.est.units, unit: r.est.unit, usd: +r.est.usd.toFixed(4), krw: r.krw, out: r.out, ...(r.usage ? { usage: r.usage } : {}) });
      console.log(`✓ ${r.krw}원`);
    } catch (e) {
      failed++;
      ledger.push({ at: new Date().toISOString(), code: pl.code, where: r.where, kind: r.kind, model: r.model, failed: e.message, krw: 0 });
      console.log('✗', e.message);
    }
    writeFileSync(ledgerFile, JSON.stringify(ledger, null, 2));
  }
  if (mcpJobs.length) { writePending(mcpJobs); console.log(`MCP 지시서 ${mcpJobs.length}건 → ${pendingFile()} (지시 글·비율·참고 그림 그대로 만든다 — 다른 글로 만들면 관문 훅이 막는다)`); }
  // 승인 기록 — render 가 목소리(TTS)를 부르기 전에 이것을 본다
  writeFileSync(join(pl.dir, 'ai', 'approved.json'), JSON.stringify({ code: pl.code, budget, estimateKrw: pl.rows.reduce((a, r) => a + (r.est.usd == null ? 0 : won(r.est.usd)), 0), at: new Date().toISOString(), voice: pl.rows.some((r) => r.kind === 'voice') }, null, 2));
  console.log(`\n이번 실행 ${spent.toLocaleString()}원 · 실패 ${failed}건 · 장부 ${ledgerFile}`);
  return failed ? 1 : 0;
}

// ── AI 고르기(2026-10-29 사용자 지시 「직관적으로 이해 · 상황을 인지해 제안」) ──
// 이 영상이 실제로 쓰는 종류마다 후보 모델을 «이 영상 기준 금액 · 쉬운 한 줄 · 강점 · 약점»으로 늘어놓고,
// 영상 종류·장면 길이·장면 수·예산을 보고 하나를 추천한다(why = 왜 그것인지 상황으로 말한 한 문장).
const KIND_KO = { video: 'AI 영상 장면', image: 'AI 그림', voice: '목소리(내레이션)', music: '배경음악', avatar: '말하는 사람(아바타)' };
export function choices(projectFile, budget = CATALOG.budget_default_krw) {
  const { dir, p, jobs } = jobsOf(projectFile);
  const byKind = {};
  for (const j of jobs) (byKind[j.kind] ??= []).push(j);
  const out = [];
  for (const [kind, js] of Object.entries(byKind)) {
    const ids = [...new Set(Object.values(CATALOG.tiers[kind] ?? {}).flatMap((t) => [t.model, t.fallback]).filter((id) => id && CATALOG.models[id]))];
    const maxSec = Math.max(0, ...js.map((j) => j.seconds ?? 0));
    const cands = ids.map((id) => {
      const m = CATALOG.models[id], tr = m.traits ?? {};
      const usd = js.reduce((a, j) => { const e = estimate({ ...j, model: id }); return e.usd == null ? null : a == null ? null : a + e.usd; }, 0);
      const fits = !(tr.maxSec && maxSec > tr.maxSec);
      return { id, krw: usd == null ? null : won(usd), mcp: m.via === 'mcp', fits, stars: tr.stars ?? null, easy: tr.easy ?? id, good: tr.good ?? '', weak: tr.weak ?? '', why: fits ? '' : `이 영상에 ${maxSec}초짜리 장면이 있는데 ${tr.maxSec}초까지만 된다` };
    }).sort((a, b) => (a.krw ?? 1e9) - (b.krw ?? 1e9));
    const now = pickModel(kind, {}, p, dir).model;
    out.push({ kind, title: KIND_KO[kind] ?? kind, jobs: js.length, maxSec, now, cands, rec: recommend(kind, cands, { p, js, maxSec, budget }) });
  }
  return { dir, budget, kinds: out };
}
function recommend(kind, cands, { p, js, maxSec, budget }) {
  const ok = cands.filter((c) => c.fits), by = (id) => ok.find((c) => c.id === id);
  const share = (c) => (c?.krw == null ? 0 : c.krw / budget);
  const vk = p.kind ?? '';
  const pick = (c, why) => (c ? { id: c.id, why } : { id: ok[0]?.id, why: '조건에 맞는 것 중 가장 싸다' });
  if (!ok.length) return { id: null, why: `어느 모델도 ${maxSec}초 장면을 못 만든다 — 장면을 나눈다` };
  // 사용자가 밝힌 바람이 규칙보다 앞선다(flow.md 5-2 ⑤) — p.aiPrefer: { all|<종류>: 'quality'|'cheap', why: '사용자 말' }
  const want = p.aiPrefer?.[kind] ?? p.aiPrefer?.all;
  if (want && ok.length > 1) { const best = want === 'cheap' ? ok[0] : [...ok].sort((a, b) => (b.stars ?? 0) - (a.stars ?? 0) || (a.krw ?? 0) - (b.krw ?? 0))[0];
    if (!(want === 'quality' && best.krw != null && best.krw > budget)) return { id: best.id, why: `${p.aiPrefer.why ?? (want === 'cheap' ? '비용 우선' : '품질 우선')} — ${want === 'cheap' ? '가장 싼 것' : '품질이 가장 높은 것'}` }; }
  if (ok.length === 1) return { id: ok[0].id, why: cands.length > 1 ? `${maxSec}초짜리 장면은 이 모델만 한 번에 만든다(나머지는 ${Math.max(...cands.filter((c) => !c.fits).map((c) => CATALOG.models[c.id].traits?.maxSec ?? 0))}초까지)` : '고를 수 있는 모델이 하나다(이미 쓰는 구독)' };
  if (kind === 'video') {
    if (maxSec > 15) return pick(by('seedance-2.5'), `${maxSec}초짜리 장면이 있어 30초까지 되는 2.5 만 한 번에 만든다`);
    if (js.length >= 4 && share(by('seedance-2.0')) > 0.5) return pick(by('seedance-2.0-mini'), `AI 장면이 ${js.length}개라 2.0 으로는 예산의 절반을 넘는다 — 싼 모델로 아낀다`);
    if (/홍보|광고/.test(vk) && share(by('seedance-2.5')) <= 0.5) return pick(by('seedance-2.5'), '광고는 첫인상이 승부라 가장 좋은 모델로 — 그래도 예산의 절반 안이다');
    return pick(by('seedance-2.0'), '품질과 값의 중간 — 대부분의 영상에 충분하다');
  }
  if (kind === 'image') {
    if (js.length >= 5) return pick(by('seedream-5-lite'), `그림이 ${js.length}장이라 장당 값이 싼 Lite 로 아낀다`);
    if (/이야기|감성|브이로그/.test(vk)) return pick(by('seedream-5-lite'), '분위기 그림이 중심인 영상이라 Lite 로 충분하다');
    if (/홍보|광고|앱/.test(vk)) return pick(by('seedream-5-pro'), '제품·화면 글자가 또렷해야 하는 영상이라 Pro');
    return pick(by('seedream-5-lite'), `기본은 싼 Lite(2026-11-21 사용자) — 글자가 또렷해야 하는 홍보·광고만 Pro${vk ? '' : ' (영상 종류 미정)'}`);
  }
  if (kind === 'voice') {
    const secs = js.reduce((a, j) => a + (j.seconds ?? 0), 0);
    // 견본 목소리(.wav)가 있으면 OmniVoice 복제 — 블라인드에서 원본과 구분 안 됨(2026-11-22) · 0원. 견본이 없으면 그냥 읽기는 0승 3패라 고르지 않는다
    if (/\.wav$/i.test(p.voice?.name ?? '') && by('omnivoice-local') && !unusable('omnivoice-local')) return pick(by('omnivoice-local'), '견본 목소리가 있어 내 맥에서 0원으로 복제 — 품질은 원본과 구분 안 됨(2026-11-22 블라인드)');
    if (secs > 180) return pick(by('elevenlabs-flash-v2.5'), `말이 ${secs}초로 길어 크레딧 절반인 Flash`);
    return pick(by('elevenlabs-v4'), '말이 짧아 값 차이가 몇 원뿐 — 감정 표현이 좋은 v4');
  }
  if (kind === 'avatar') {
    if (/설명|교육/.test(vk)) return pick(by('omnihuman-1.5'), '설명 영상은 손짓·몸짓이 있어야 덜 지루하다');
    if (/홍보|광고/.test(vk)) return pick(by('heygen-avatar4-el'), '광고는 얼굴 클로즈업이 많아 입 모양이 자연스러운 것');
    return pick(by('omnihuman-1.5'), '사진 한 장으로 가장 자연스럽게 움직인다');
  }
  return pick(ok[0], '가장 싸다');
}
function printChoices(ch) {
  const stars = (n) => (n ? '★'.repeat(n) + '☆'.repeat(5 - n) : '');
  for (const k of ch.kinds) {
    console.log(`\n## ${k.title} — 이 영상에서 ${k.jobs}건${k.maxSec ? (['music', 'voice'].includes(k.kind) ? ` · 길이 약 ${k.maxSec}초` : ` · 가장 긴 장면 ${k.maxSec}초`) : ''}`);
    for (const c of k.cands) console.log(`${c.id === k.rec.id ? '👉' : '  '} ${c.easy} (${c.id}) · ${c.mcp ? '값 미리 모름(크레딧)' : c.krw == null ? '값 ?' : `약 ${c.krw.toLocaleString()}원`} · 품질 ${stars(c.stars)}${c.id === k.now ? ' · 지금 설정' : ''}${c.fits ? '' : ' · ✗ ' + c.why}\n     좋은 점: ${c.good}\n     아쉬운 점: ${c.weak}`);
    console.log(`   추천 이유: ${k.rec.why}`);
  }
  const tot = ch.kinds.reduce((a, k) => a + (k.cands.find((c) => c.id === k.rec.id)?.krw ?? 0), 0);
  console.log(`\n추천대로 고르면 약 ${tot.toLocaleString()}원 (예산 ${ch.budget.toLocaleString()}원${tot > ch.budget ? ' — ⚠ 넘는다' : ''})`);
  return tot;
}
export function setChoices(projectFile, spec) {
  const p = JSON.parse(readFileSync(projectFile, 'utf8'));
  const ch = choices(projectFile);
  p.aiModel = { ...(p.aiModel ?? {}) };
  for (const kv of spec.split(',').map((x) => x.trim()).filter(Boolean)) {
    const [kind, id] = kv.split('=');
    const k = ch.kinds.find((x) => x.kind === kind);
    const c = k?.cands.find((x) => x.id === id);
    if (!c) throw new Error(`${kind}=${id} — 이 영상의 후보가 아니다(${k ? k.cands.map((x) => x.id).join('·') : '이 종류는 이 영상에 없다'})`);
    if (!c.fits) throw new Error(`${id}: ${c.why}`);
    p.aiModel[kind] = id;
  }
  writeFileSync(projectFile, JSON.stringify(p, null, 2));
  return p.aiModel;
}

export function report(dir) {
  const f = join(dir, 'ai', 'ledger.json');
  if (!existsSync(f)) return { total: 0, items: [] };
  const items = JSON.parse(readFileSync(f, 'utf8'));
  return { total: items.reduce((s, x) => s + (x.krw ?? 0), 0), items };
}

// 직접 실행 판정 — 스킬 폴더가 심볼릭 링크(~/.claude/skills → dotfiles)면 argv[1] 과 import.meta.url 이 달라 명령이 «조용히» 아무 일도 안 했다(종료코드 0 · 2026-10-19 실측). 실제 경로로 견준다
// ── 자체 시험(2026-11-21 사용자: 엔진에 자체 시험도 붙여라) — 돈·키·네트워크를 쓰지 않는다 ──
// ── MCP 생성(ElevenLabs 그림·영상) — 엔진은 부르지 못하므로 «승인된 지시서 → Claude 가 연결 도구로 만듦 → import 로 장부»
// 관문: 프로젝트 훅(el_gen_gate.py)이 지시서에 없는 글로 ElevenLabs 생성 도구를 부르면 막는다(2026-12-03 사용자: 생성은 프로젝트 도구·기준으로만)
export const pendingFile = () => process.env.MV_MCP_PENDING ?? join(process.env.HOME ?? tmpdir(), '.cache', 'make-video-2d', 'mcp-pending.json');
const readPending = () => (existsSync(pendingFile()) ? JSON.parse(readFileSync(pendingFile(), 'utf8')) : []);
function writePending(add, drop = () => false) {
  const keep = readPending().filter((j) => !add.some((a) => a.project === j.project && a.where === j.where) && !drop(j));
  mkdirSync(dirname(pendingFile()), { recursive: true }); writeFileSync(pendingFile(), JSON.stringify([...keep, ...add.map((j) => ({ ...j, at: new Date().toISOString() }))], null, 1));
}
/** MCP 로 만든 파일을 지시서 자리(out)에 들이고 장부에 적는다 — 지시서에 없는 where 는 거부 */
export function importMcp(projectFile, where, file, credits) {
  const project = resolve(projectFile), j = readPending().find((x) => x.project === project && x.where === where);
  if (!j) throw new Error(`승인된 MCP 지시서에 ${where} 가 없다 — ai.mjs run 으로 먼저 지시서를 만든다`);
  if (!existsSync(file)) throw new Error('파일 없음: ' + file);
  mkdirSync(dirname(j.out), { recursive: true });
  if (j.kind === 'image' && !/\.png$/i.test(file)) convertImage(file, j.out, 'png'); else writeFileSync(j.out, readFileSync(file));
  const lf = join(dirname(project), 'ai', 'ledger.json'), L = existsSync(lf) ? JSON.parse(readFileSync(lf, 'utf8')) : [];
  L.push({ at: new Date().toISOString(), code: j.code, where, kind: j.kind, model: j.model, via: 'mcp', credits: credits ?? null, usd: 0, krw: 0, out: j.out });
  writeFileSync(lf, JSON.stringify(L, null, 2)); writePending([], (x) => x.project === project && x.where === where);
  return j.out;
}

async function selftest(quiet = false) {
  let n = 0; const bad = [];
  const ok = (c, msg) => { n++; if (!c) bad.push(msg); };
  const ps0 = CATALOG.provider_status; CATALOG.provider_status = {};   // 고르기 규칙 시험은 지금 막힌 제공사와 상관없이(막힘은 ⑤-2 에서 따로)
  try {
  // ① 목록 정합 — 등급이 가리키는 모델은 연결 목록이나 미연결 목록에 있다
  for (const [k, ts] of Object.entries(CATALOG.tiers)) for (const [t, v] of Object.entries(ts)) ok(CATALOG.models[v.model] || CATALOG.unconnected[v.model], `등급 ${k}.${t} → 없는 모델 ${v.model}`);
  // ② 그림 기본(가성비)은 싼 Lite(2026-11-21 사용자: 왜 가장 비싼 것이 기본인가)
  ok(CATALOG.tiers.image?.value?.model === 'seedream-5-lite', `그림 가성비 등급이 ${CATALOG.tiers.image?.value?.model} — Lite 여야 한다`);
  ok(pickRaw('image', { tier: 'value' }, {}).model === 'seedream-5-lite', '그림 가성비 고르기가 Lite 가 아니다');
  // ③ 고르는 순서 — 장면 model > 사용자가 고른 aiModel > 등급
  ok(pickRaw('image', { model: 'seedream-5-pro' }, { aiModel: { image: 'seedream-5-lite' } }).model === 'seedream-5-pro', '장면 model 이 앞서지 않는다');
  ok(pickRaw('image', {}, { aiModel: { image: 'seedream-5-pro' } }).model === 'seedream-5-pro', 'aiModel 이 등급보다 앞서지 않는다');
  ok(pickRaw('image', { tier: '없는등급' }, {}).note?.includes('없음'), '없는 등급을 기본값으로 돌리지 않는다');
  // ④ 추정 — 그림은 한 장 단위, 음악은 기본 30초
  const lite = CATALOG.models['seedream-5-lite'];
  ok(lite && estimate({ kind: 'image', model: 'seedream-5-lite' }).usd === lite.price.usd, '그림 한 장 추정이 단가와 다르다');
  const mus = Object.entries(CATALOG.models).find(([, m]) => m.price?.unit === 'second' && m.via !== 'mcp');
  if (mus) ok(estimate({ kind: 'music', model: mus[0] }).units === 30, '음악 기본 길이가 30초가 아니다');
  ok(estimate({ kind: 'image', model: '없는모델' }).usd === null, '모르는 모델에 값이 붙었다');
  // ⑤ 추천 규칙 — 그림: 홍보·광고만 Pro, 그 밖은 Lite · 영상: 15초 넘는 장면은 2.5
  const C = (ids) => ids.filter((id) => CATALOG.models[id]).map((id) => ({ id, krw: won(CATALOG.models[id].price.usd), fits: true, stars: CATALOG.models[id].traits?.stars ?? null }));
  const im = C(['seedream-5-lite', 'seedream-5-pro']);
  if (im.length === 2) {
    ok(recommend('image', im, { p: {}, js: [{}, {}], maxSec: 0, budget: 5000 }).id === 'seedream-5-lite', '그림 2장 기본 추천이 Lite 가 아니다');
    ok(recommend('image', im, { p: { kind: '홍보' }, js: [{}], maxSec: 0, budget: 5000 }).id === 'seedream-5-pro', '홍보 그림 추천이 Pro 가 아니다');
    ok(recommend('image', im, { p: { kind: '홍보' }, js: Array(6).fill({}), maxSec: 0, budget: 5000 }).id === 'seedream-5-lite', '그림 6장이면 Lite 로 아끼지 않는다');
    ok(recommend('image', im, { p: { aiPrefer: { all: 'quality' } }, js: [{}], maxSec: 0, budget: 5000 }).id === 'seedream-5-pro', '사용자 바람(품질)이 규칙보다 앞서지 않는다');
  }
  const vd = C(['seedance-2.0', 'seedance-2.0-mini', 'seedance-2.5']);
  if (vd.length === 3) ok(recommend('video', vd, { p: {}, js: [{ seconds: 20 }], maxSec: 20, budget: 5000 }).id === 'seedance-2.5', '20초 장면에 2.5 를 고르지 않는다');
  // 목소리(2026-11-22 비교 실측): 견본 없으면 ElevenLabs(짧으면 v4 · 길면 Flash) · 견본(.wav) 있으면 OmniVoice(0원) — 품질과 비용을 함께 본다
  ok(CATALOG.tiers.voice?.cheap?.fallback === 'elevenlabs-flash-v2.5', '목소리 최저 비용 등급에 Flash 대체가 없다 — 긴 낭독 규칙이 후보를 잃는다');
  const vc = C(['omnivoice-local', 'elevenlabs-flash-v2.5', 'elevenlabs-v4']);
  if (vc.length === 3) {
    ok(recommend('voice', vc, { p: {}, js: [{ seconds: 30 }], maxSec: 30, budget: 5000 }).id === 'elevenlabs-v4', '견본 없는 짧은 낭독이 v4 가 아니다');
    ok(recommend('voice', vc, { p: {}, js: [{ seconds: 300 }], maxSec: 300, budget: 5000 }).id === 'elevenlabs-flash-v2.5', '견본 없는 긴 낭독이 Flash 가 아니다(견본 없는 OmniVoice 는 품질이 떨어진다)');
    if (!unusable('omnivoice-local')) ok(recommend('voice', vc, { p: { voice: { name: '/x/me.wav' } }, js: [{ seconds: 30 }], maxSec: 30, budget: 5000 }).id === 'omnivoice-local', '견본 목소리가 있는데 0원 복제(OmniVoice)를 고르지 않는다');
  }
  // ⑤-2 제공사 막힘 → 등급 fallback(배열)에서 쓸 수 있는 첫 모델 · 참고 그림 그림은 Gemini 3 Pro Image(2026-12-03 사용자: 상황에 따라 골라 씀)
  const ps = CATALOG.provider_status; CATALOG.provider_status = { byteplus: { down: true, why: '시험' } };
  try {
    ok(pickRaw('image', { tier: 'value' }, {}).model === 'gemini-nano-banana-2.1', 'BytePlus 막힘인데 그림이 Gemini 로 넘어가지 않는다');
    ok(pickRaw('video', { tier: 'value' }, {}).model === 'veo-3.1-fast-generate-preview', 'BytePlus 막힘인데 영상이 Veo 로 넘어가지 않는다(fallback 배열)');
    ok(pickRaw('image', { refs: ['/x.png'] }, {}).model === REF_IMAGE, '참고 그림이 있는 그림이 Gemini 3 Pro Image 가 아니다');
    CATALOG.provider_status = { byteplus: { down: true }, gemini: { down: true } };
    ok(pickRaw('image', { tier: 'value' }, {}).model === 'elevenlabs-image-mcp', 'BytePlus·Gemini 모두 막히면 ElevenLabs(MCP)로 넘어가지 않는다');
  } finally { CATALOG.provider_status = ps; }
  // ⑥ 계획·승인 관문 — 임시 프로젝트(그림 2장, Lite 지정)로 plan 을 만들고 run 이 돈을 쓰기 전에 막히는지 본다
  const d = mkdtempSync(join(tmpdir(), 'ai-selftest-')), f = join(d, 'project.json');
  const proj = (m) => ({ scenes: [0, 1].map((i) => ({ type: 'image', ai: { kind: 'image', prompt: `시험 ${i}`, model: m } })) });
  try {
    writeFileSync(f, JSON.stringify(proj('seedream-5-lite')));
    const a = plan(f);
    ok(a.rows.length === 2 && a.total === 2 * won(lite.price.usd), `계획 합계 ${a.total}원이 단가×2 와 다르다`);
    ok(!a.blocked.length, '워터마크 없는 Lite 가 막혔다');
    writeFileSync(f, JSON.stringify(proj('seedream-5-pro')));
    ok(plan(f).code !== a.code, '모델이 바뀌어도 승인 코드가 같다');
    const log = console.error; console.error = () => {};
    try {
      ok(await run(f, a.code, 99999) === 1, '옛 승인 코드로 실행이 막히지 않는다');
      writeFileSync(f, JSON.stringify(proj('seedream-5-lite')));
      ok(await run(f, a.code, 1) === 1, '상한(1원)을 넘는 계획이 막히지 않는다');
    } finally { console.error = log; }
    ok(!existsSync(join(d, 'ai', 'ledger.json')), '막힌 실행이 장부를 썼다');
    // ⑦ MCP 지시서 → import(지시서 밖 where 거부 · 장부 0원 · 지시서에서 빠짐)
    process.env.MV_MCP_PENDING = join(d, 'pending.json');
    writeFileSync(f, JSON.stringify({ scenes: [{ type: 'image', ai: { kind: 'image', prompt: '시험 mcp', model: 'elevenlabs-image-mcp' } }] }));
    const m = plan(f); const log2 = console.log; console.log = () => {};
    try { await run(f, m.code, 0); } finally { console.log = log2; }
    const pend = JSON.parse(readFileSync(join(d, 'pending.json'), 'utf8'));
    ok(pend.length === 1 && pend[0].prompt === '시험 mcp', 'MCP 작업이 지시서에 들어가지 않았다');
    let threw = false; try { importMcp(f, 'scenes[9]', f); } catch { threw = true; }
    ok(threw, '지시서에 없는 where 를 들였다');
    const png = join(d, 'x.png'); writeFileSync(png, 'x'); importMcp(f, 'scenes[0]', png, 212);
    const led = JSON.parse(readFileSync(join(d, 'ai', 'ledger.json'), 'utf8'));
    ok(led.length === 1 && led[0].krw === 0 && led[0].via === 'mcp', 'MCP 장부가 0원·via mcp 가 아니다');
    ok(JSON.parse(readFileSync(join(d, 'pending.json'), 'utf8')).length === 0, '들인 작업이 지시서에 남았다');
    delete process.env.MV_MCP_PENDING;
  } finally { rmSync(d, { recursive: true, force: true }); }
  } finally { CATALOG.provider_status = ps0; }
  for (const b of bad) console.error('✗', b);
  if (bad.length || !quiet) console.log(bad.length ? `selftest 실패 ${bad.length}/${n}` : `selftest 통과(${n})`);
  return bad.length ? 1 : 0;
}

if (realpathSync(process.argv[1] ?? '') === realpathSync(fileURLToPath(import.meta.url))) {
  const [cmd, file] = process.argv.slice(2);
  const arg = (k) => (process.argv.includes(k) ? process.argv[process.argv.indexOf(k) + 1] : null);
  const budget = Number(arg('--budget-krw') ?? CATALOG.budget_default_krw);
  try {
    if (cmd === '--selftest') process.exit(await selftest());
    if (cmd === 'plan' && await selftest(true)) { console.error('엔진 자체 시험 실패 — 계획을 내지 않는다(고르기·추정이 틀렸을 수 있다)'); process.exit(1); }   // 과금 전 관문
    if (cmd === 'plan') { const pl = plan(file); if (!pl.rows.length) { console.log('과금 작업 없음 — 전부 무료로 굽는다'); process.exit(0); } printPlan(pl, budget); process.exit(pl.blocked.length ? 3 : 0); }
    else if (cmd === 'run') process.exit(await run(file, arg('--approve'), budget));
    else if (cmd === 'choose') {
      if (arg('--set')) { console.log('고른 모델 →', JSON.stringify(setChoices(file, arg('--set')))); process.exit(0); }
      const ch = choices(file, budget);
      if (!ch.kinds.length) { console.log('AI 로 만드는 것 없음 — 고를 것이 없다'); process.exit(0); }
      if (process.argv.includes('--json')) console.log(JSON.stringify(ch, null, 1)); else printChoices(ch);
    }
    else if (cmd === 'import') { const [, , , where, f2] = process.argv.slice(2); console.log('들임 →', importMcp(file, where, f2, arg('--credits') ? Number(arg('--credits')) : null)); process.exit(0); }
    else if (cmd === 'tiers') console.log(tierTable(undefined, file ? dirname(resolve(file)) : undefined));
    else if (cmd === 'report') { const r = report(dirname(resolve(file))); for (const x of r.items) console.log(`${x.at.slice(0, 16)} ${x.kind} ${x.where} ${x.model} ${x.failed ? '✗ ' + x.failed : x.krw + '원'}`); console.log(`합계 ${r.total.toLocaleString()}원`); }
    else { console.error('쓰는 법: node ai.mjs plan|run|report|tiers|choose <project.json> [--set video=seedance-2.5,…] [--json]'); process.exit(1); }
  } catch (e) { console.error(e.message); process.exit(e instanceof Unavailable ? 3 : 1); }
}
