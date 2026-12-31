// API 키 읽기 — 한 곳. ai.mjs · tools/tts.mjs 가 이것만 부른다.
// 읽는 순서: 셸 환경변수 → ~/.config/contents/.env(Contents 와 함께 쓰는 한 파일 · 권한 600 · 2026-12-05 make-video-2d/.env 에서 옮김) → 작업 폴더·프로젝트 폴더 .env.local
// ★ 키 값을 출력하지 않는다. 없으면 null — 부르는 쪽이 «모름(3)»으로 멈춘다.
import { existsSync, readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

export const SKILL_ENV = process.env.MAKE_VIDEO_ENV ?? join(homedir(), '.config/contents/.env');

export function secret(name, ...dirs) {
  if (process.env[name]) return process.env[name];
  for (const f of [SKILL_ENV, join(process.cwd(), '.env.local'), ...dirs.filter(Boolean).map((d) => join(d, ".env.local"))]) {
    if (!existsSync(f)) continue;
    const m = readFileSync(f, 'utf8').match(new RegExp(`^${name}=(.*)$`, 'm'));
    const v = m?.[1].trim().replace(/^["']|["']$/g, '');
    if (v) return v;
  }
  return null;
}
