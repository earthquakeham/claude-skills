// 공통 HTTP. 오류 본문에 키가 섞이지 않게 요청 헤더는 기록하지 않는다.
export class ApiError extends Error {
  constructor(provider, status, body) {
    super(`${provider} HTTP ${status}: ${String(body).slice(0, 300)}`);
    Object.assign(this, { provider, status, body });
  }
  // 다시 시도해 볼 만한 오류인가 (요청 한도·서버 오류)
  get retryable() { return this.status === 429 || this.status >= 500; }
}

export async function request(provider, url, { method = 'GET', headers = {}, body, raw = false } = {}) {
  const init = { method, headers: { ...headers } };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) { init.body = JSON.stringify(body); init.headers['Content-Type'] = 'application/json'; }
  const res = await fetch(url, init);
  if (!res.ok) throw new ApiError(provider, res.status, await res.text());
  if (raw) return res;
  const ct = res.headers.get('content-type') ?? '';
  return ct.includes('json') ? res.json() : res.arrayBuffer();
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function download(url, out) {
  const { writeFile } = await import('node:fs/promises');
  const res = await fetch(url);
  if (!res.ok) throw new ApiError('download', res.status, await res.text());
  await writeFile(out, Buffer.from(await res.arrayBuffer()));
  return out;
}

// 키 없음·미연결 — ai.mjs 가 종료코드 3(모름)으로 멈춘다
export class Unavailable extends Error {}

// 로컬 그림 → data URI (BytePlus 는 그림을 URL 또는 data URI 로 받는다)
export async function dataUri(file) {
  const { readFile } = await import('node:fs/promises');
  const ext = file.toLowerCase().split('.').pop();
  const mime = { png: 'image/png', webp: 'image/webp', jpg: 'image/jpeg', jpeg: 'image/jpeg' }[ext] ?? 'image/jpeg';
  return `data:${mime};base64,${(await readFile(file)).toString('base64')}`;
}
