#!/usr/bin/env node
// scripts/gen-app-licenses.mjs — 앱이 싣는 공개 소프트웨어 목록(설정 › 오픈소스 라이선스)을 만든다.
//
// 앱 package.json 의 dependencies 에서 출발해 각 패키지의 dependencies 를 따라간다(devDependencies 는 앱에 실리지 않는다).
// `pnpm licenses list` 는 패키지 저장소 색인이 없으면 실패해서(2026-11-17 실측), node_modules 를 직접 읽는다.
// 사용: node scripts/gen-app-licenses.mjs  → apps/activity-app/src/oss-licenses.generated.ts
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync, realpathSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const appDir = join(root, 'apps/activity-app');
const OUT = join(appDir, 'src/oss-licenses.generated.ts');

/** from 디렉터리에서 name 의 package.json 경로를 찾는다 — 못 찾으면 null(선택 의존 등). */
function findPkg(name, fromDir) {
  try {
    return realpathSync(createRequire(join(fromDir, 'noop.js')).resolve(`${name}/package.json`));
  } catch {
    // exports 가 package.json 을 막는 패키지 — 위로 올라가며 node_modules/<name> 을 찾는다.
    for (let d = fromDir; ; d = dirname(d)) {
      try {
        return realpathSync(join(d, 'node_modules', name, 'package.json'));
      } catch {
        if (dirname(d) === d) return null;
      }
    }
  }
}

const licenseOf = (p) =>
  typeof p.license === 'string'
    ? p.license
    : (p.license?.type ??
      (Array.isArray(p.licenses) ? p.licenses.map((l) => l.type ?? l).join(' OR ') : 'UNKNOWN'));

const seen = new Map(); // "name@version" → 항목
const app = JSON.parse(readFileSync(join(appDir, 'package.json'), 'utf8'));
const queue = Object.keys(app.dependencies ?? {})
  .filter((n) => !n.startsWith('@exampleb/')) // 우리 코드는 공개 소프트웨어 목록에 넣지 않는다
  .map((n) => [n, appDir]);
const missing = [];
while (queue.length) {
  const [name, from] = queue.shift();
  const file = findPkg(name, from);
  if (!file) {
    missing.push(name);
    continue;
  }
  const p = JSON.parse(readFileSync(file, 'utf8'));
  const key = `${p.name}@${p.version}`;
  if (seen.has(key)) continue;
  const repo = typeof p.repository === 'string' ? p.repository : p.repository?.url;
  seen.set(key, {
    name: p.name,
    version: p.version,
    license: licenseOf(p),
    url: (p.homepage || repo || '').replace(/^git\+/, '').replace(/\.git$/, '') || null,
  });
  for (const d of Object.keys(p.dependencies ?? {})) queue.push([d, dirname(file)]);
}

const list = [...seen.values()]
  .filter((x) => !x.name.startsWith('@exampleb/'))
  .sort((a, b) => a.name.localeCompare(b.name) || a.version.localeCompare(b.version));
const direct = Object.keys(app.dependencies ?? {}).filter((n) => !n.startsWith('@exampleb/'));
writeFileSync(
  OUT,
  `// 생성물 — 고치지 말 것. node scripts/gen-app-licenses.mjs 가 만든다(앱 의존성이 바뀌면 다시 돌린다).\n` +
    `// 계약 oss-licenses 가 «앱 package.json 의 직접 의존이 전부 실렸나»를 본다.\n` +
    `export type OssLicense = { name: string; version: string; license: string; url: string | null };\n` +
    `export const OSS_DIRECT = ${JSON.stringify(direct)} as const;\n` +
    `export const OSS_LICENSES: OssLicense[] = ${JSON.stringify(list, null, 0).replace(/\},\{/g, '},\n  {')};\n`,
);
console.log(`오픈소스 목록 ${list.length}개 → ${OUT}`);
if (missing.length)
  console.log(
    `찾지 못함(선택 의존일 수 있다) ${missing.length}: ${[...new Set(missing)].slice(0, 10).join(', ')}`,
  );
// 직접 의존을 하나라도 못 찾으면 목록이 거짓이 된다 — 실패로 끝낸다.
const lost = direct.filter((n) => !list.some((x) => x.name === n));
if (lost.length) {
  console.error(`직접 의존이 목록에 없다: ${lost.join(', ')}`);
  process.exit(1);
}
