// BytePlus ModelArk 연결부. 영상(Seedance)·그림(Seedream).
// 모든 생성 함수는 (job) → { file, meta } 를 돌려준다. job.out 은 저장할 파일 경로.
import { needSecret } from './keys.mjs';
import { request, sleep, download } from './http.mjs';

const BASE = 'https://ark.ap-southeast.bytepluses.com/api/v3';
const P = 'byteplus';
const auth = () => ({ Authorization: `Bearer ${needSecret('BYTEPLUS_API_KEY')}` });

// ── 무료 조회 ──
export const listModels = () => request(P, `${BASE}/models`, { headers: auth() });
export const listVideoTasks = (pageSize = 1) =>
  request(P, `${BASE}/contents/generations/tasks?page_size=${pageSize}`, { headers: auth() });
export const getVideoTask = (id) => request(P, `${BASE}/contents/generations/tasks/${id}`, { headers: auth() });

// ── 그림 (Seedream) ──
// job: { model, prompt, size?='2K', refImages?=[url|dataURI], out }
export async function image(job) {
  const body = {
    model: job.model,
    prompt: job.prompt,
    size: job.size ?? '2K',
    response_format: 'url',
    watermark: false,
  };
  if (job.refImages?.length) body.image = job.refImages.length === 1 ? job.refImages[0] : job.refImages;
  const r = await request(P, `${BASE}/images/generations`, { method: 'POST', headers: auth(), body });
  const url = r.data?.[0]?.url;
  if (!url) throw new Error(`byteplus image: 결과 URL 없음 ${JSON.stringify(r).slice(0, 200)}`);
  await download(url, job.out);
  return { file: job.out, meta: { usage: r.usage, size: r.data[0].size } };
}

// ── 영상 (Seedance) ──
// job: { model, prompt, ratio?='9:16', duration?=5, resolution?='720p', audio?=false,
//        firstFrame?, lastFrame?, refImages?=[], out }
export function videoBody(job) {
  const content = [{ type: 'text', text: job.prompt }];
  if (job.firstFrame) content.push({ type: 'image_url', image_url: { url: job.firstFrame }, role: 'first_frame' });
  if (job.lastFrame) content.push({ type: 'image_url', image_url: { url: job.lastFrame }, role: 'last_frame' });
  for (const u of job.refImages ?? []) content.push({ type: 'image_url', image_url: { url: u }, role: 'reference_image' });
  return {
    model: job.model,
    content,
    ratio: job.ratio ?? '9:16',
    duration: job.duration ?? 5,
    resolution: job.resolution ?? '720p',
    generate_audio: job.audio ?? false,
    watermark: false,
  };
}

export async function video(job, { pollMs = 8000, timeoutMs = 15 * 60_000 } = {}) {
  const t = await request(P, `${BASE}/contents/generations/tasks`, { method: 'POST', headers: auth(), body: videoBody(job) });
  const id = t.id;
  const t0 = Date.now();
  for (;;) {
    await sleep(pollMs);
    const s = await getVideoTask(id);
    if (s.status === 'succeeded') {
      await download(s.content.video_url, job.out);
      return { file: job.out, meta: { taskId: id, usage: s.usage, seconds: s.duration ?? job.duration } };
    }
    if (s.status === 'failed' || s.status === 'cancelled' || s.status === 'expired')
      throw Object.assign(new Error(`byteplus video ${s.status}: ${JSON.stringify(s.error ?? {})}`), { retryable: false });
    if (Date.now() - t0 > timeoutMs) throw new Error(`byteplus video 시간 초과 (task ${id})`);
  }
}

// ── 연결 확인용: 일부러 잘못된 요청을 보내 인증·경로만 확인한다. 작업이 만들어지지 않으므로 과금 없음 ──
export async function probeVideoEndpoint(model) {
  try {
    await request(P, `${BASE}/contents/generations/tasks`, { method: 'POST', headers: auth(), body: { model, content: [] } });
    return { ok: false, note: '빈 요청이 통과됨(예상 밖) — 작업이 만들어졌는지 확인 필요' };
  } catch (e) {
    if (e.status === 400) return { ok: true, note: `인증 통과, 형식 오류로 거절됨(정상): ${String(e.body).slice(0, 120)}` };
    return { ok: false, note: e.message };
  }
}
