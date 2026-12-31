// 제공사 연결부용 키 읽기 — 스킬의 env.mjs(셸 환경변수 → ~/.config/contents/.env → .env.local)를 그대로 쓴다.
import { secret, SKILL_ENV } from '../env.mjs';
import { Unavailable } from './http.mjs';
export function needSecret(name) {
  const v = secret(name);
  if (!v) throw new Unavailable(`${name} 가 비어 있다 — ${SKILL_ENV} 의 그 칸을 채운다(채팅에 붙이지 않는다)`);
  return v;
}
