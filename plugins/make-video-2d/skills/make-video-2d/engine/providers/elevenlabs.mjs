// ElevenLabs 연결부. 목소리(+글자별 시각)·음악·효과음·자막 맞춤·아바타(Creatify Aurora).
// OmniHuman 1.5·HeyGen Avatar 4·VEED Fabric 은 공개 API에 없다 → Claude 세션의 ElevenLabs 연결 도구로만 부른다.
import { readFile, writeFile } from 'node:fs/promises';
import { basename } from 'node:path';
import { needSecret } from './keys.mjs';
import { request, sleep, download } from './http.mjs';

const BASE = 'https://api.elevenlabs.io';
const P = 'elevenlabs';
const auth = () => ({ 'xi-api-key': needSecret('ELEVENLABS_API_KEY') });

// ── 무료 조회 ──
export const listVoices = () => request(P, `${BASE}/v1/voices`, { headers: auth() });
export const listModels = () => request(P, `${BASE}/v1/models`, { headers: auth() });
export const listVideoGenerations = () => request(P, `${BASE}/v1/flows/video?page_size=1`, { headers: auth() });

// ── 목소리 + 글자별 시각 ──
// job: { voiceId, text, model?='eleven_v4', language?='ko', out(.mp3) } → out 과 out.timing.json
export async function tts(job) {
  const r = await request(P, `${BASE}/v1/text-to-speech/${job.voiceId}/with-timestamps?output_format=mp3_44100_128`, {
    method: 'POST', headers: auth(),
    body: { text: job.text, model_id: job.model ?? 'eleven_v4', language_code: job.language ?? 'ko' },
  });
  await writeFile(job.out, Buffer.from(r.audio_base64, 'base64'));
  const timing = job.out.replace(/\.\w+$/, '') + '.timing.json';
  await writeFile(timing, JSON.stringify(r.alignment ?? r.normalized_alignment, null, 1));
  const a = r.alignment;
  return { file: job.out, meta: { timing, seconds: a ? a.character_end_times_seconds.at(-1) : null, chars: job.text.length } };
}

// ── 음악 ──  job: { prompt, seconds?=15, instrumental?=true, model?, out(.mp3) }
export async function music(job) {
  const body = { prompt: job.prompt, music_length_ms: Math.round((job.seconds ?? 15) * 1000), force_instrumental: job.instrumental ?? true };
  if (job.model) body.model_id = job.model;
  const buf = await request(P, `${BASE}/v1/music?output_format=mp3_44100_128`, { method: 'POST', headers: auth(), body });
  await writeFile(job.out, Buffer.from(buf));
  return { file: job.out, meta: { seconds: job.seconds ?? 15 } };
}

// ── 효과음 ──  job: { prompt, seconds?, out(.mp3) }
export async function sfx(job) {
  const body = { text: job.prompt, model_id: 'eleven_text_to_sound_v2' };
  if (job.seconds) body.duration_seconds = job.seconds;
  const buf = await request(P, `${BASE}/v1/sound-generation?output_format=mp3_44100_128`, { method: 'POST', headers: auth(), body });
  await writeFile(job.out, Buffer.from(buf));
  return { file: job.out, meta: {} };
}

// ── 자막 맞춤(이미 있는 음성 + 대본 → 단어별 시각) ──  job: { audio, text, out(.json) }
export async function align(job) {
  const fd = new FormData();
  fd.append('file', new Blob([await readFile(job.audio)]), basename(job.audio));
  fd.append('text', job.text);
  const r = await request(P, `${BASE}/v1/forced-alignment`, { method: 'POST', headers: auth(), body: fd });
  await writeFile(job.out, JSON.stringify(r, null, 1));
  return { file: job.out, meta: { words: r.words?.length } };
}

// ── 파일 올리기 (아바타 재료) ──
export async function uploadAsset(path) {
  const fd = new FormData();
  fd.append('asset', new Blob([await readFile(path)]), basename(path));
  fd.append('name', basename(path));
  const r = await request(P, `${BASE}/v1/assets`, { method: 'POST', headers: auth(), body: fd });
  return r.asset_id ?? r.id;
}

// ── 아바타 (사진 + 음성 → 말하는 영상) ──  job: { image, audio, resolution?='720p', out(.mp4) }
export async function avatar(job, { pollMs = 8000, timeoutMs = 20 * 60_000 } = {}) {
  const [img, aud] = [await uploadAsset(job.image), await uploadAsset(job.audio)];
  const g = await request(P, `${BASE}/v1/flows/video`, {
    method: 'POST', headers: auth(),
    body: { model_id: 'creatify-aurora', image: { type: 'asset', asset_id: img }, audio: { type: 'asset', asset_id: aud }, resolution: job.resolution ?? '720p' },
  });
  const t0 = Date.now();
  for (;;) {
    await sleep(pollMs);
    const s = await request(P, `${BASE}/v1/flows/video/${g.id}`, { headers: auth() });
    if (s.status === 'completed') { await download(s.content_url, job.out); return { file: job.out, meta: { generationId: g.id } }; }
    if (s.status === 'failed') throw Object.assign(new Error(`elevenlabs avatar 실패: ${s.failure_reason} ${s.error_message ?? ''}`), { retryable: s.failure_reason === 'timeout' || s.failure_reason === 'internal_error' });
    if (Date.now() - t0 > timeoutMs) throw new Error(`elevenlabs avatar 시간 초과 (${g.id})`);
  }
}

// ── 연결 확인용: 필수 항목을 빼고 보내 인증·권한만 확인. 생성되지 않으므로 과금 없음 ──
export async function probeAvatarEndpoint() {
  try {
    await request(P, `${BASE}/v1/flows/video`, { method: 'POST', headers: auth(), body: { model_id: 'creatify-aurora' } });
    return { ok: false, note: '빈 요청이 통과됨(예상 밖) — 생성 여부 확인 필요' };
  } catch (e) {
    if (e.status === 422 || e.status === 400) return { ok: true, note: `인증 통과, 형식 오류로 거절됨(정상): ${String(e.body).slice(0, 120)}` };
    return { ok: false, note: e.message };
  }
}
