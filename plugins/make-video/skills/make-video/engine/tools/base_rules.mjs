// 기본 규칙표(rules/base-rules.json) ↔ verify.mjs 검사 짝 맞추기 — 2026-12-03 사용자 «모든 영상의 기본 규칙은 따로 관리».
//   node tools/base_rules.mjs            # 표 점검: 검사 없는 «강제» 규칙·verify 에 없는 검사 이름 → exit 1
//   import { cover } from './tools/base_rules.mjs'  # verify 가 결과 이름마다 규칙을 찾음(없으면 실패)
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const HERE = dirname(dirname(fileURLToPath(import.meta.url)));
export const TABLE = JSON.parse(readFileSync(join(HERE, 'rules/base-rules.json'), 'utf8'));
const hit = (c, name) => (c.endsWith('*') ? name.startsWith(c.slice(0, -1)) : name === c);
export const cover = (name) => TABLE.rules.find((r) => r.checks.some((c) => hit(c, name)));

export function lint() {
  const src = readFileSync(join(HERE, 'verify.mjs'), 'utf8');
  const bad = [];
  for (const r of TABLE.rules) {
    if (r.enforced && !r.checks.length) bad.push(`${r.id} ${r.name}: 강제인데 검사가 없다`);
    if (!r.enforced && r.checks.length) bad.push(`${r.id} ${r.name}: 검사가 있는데 미강제로 적혀 있다`);
    for (const c of r.checks) if (!src.includes(c.replace(/\*$/, '').trim())) bad.push(`${r.id} 검사 «${c}» 를 verify.mjs 에서 못 찾음`);
  }
  return bad;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const bad = lint();
  for (const r of TABLE.rules) console.log(`${r.enforced ? '✓' : '⚠️ 미강제'} ${r.id} ${r.name} — ${r.applies}`);
  for (const b of bad) console.log('✗', b);
  // 자체 시험
  console.assert(cover('안전 여백(엄격)')?.id === 'B04' && cover('파일 a.mp4')?.id === 'B08' && !cover('없는 검사'), 'cover 판정');
  process.exit(bad.length ? 1 : 0);
}
