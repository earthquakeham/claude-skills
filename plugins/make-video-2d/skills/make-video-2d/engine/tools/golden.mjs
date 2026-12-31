#!/usr/bin/env node
// 안전망 — 엔진을 고친 뒤 견본 그림(picker/previews 274장)이 눈에 띄게 달라졌는지 본다.
//   node tools/golden.mjs            # 먼저 `node previews.mjs` 로 다시 굽고 돌린다
//   종료코드: 0 그대로 · 1 달라진 그림이 있다(의도한 변경이면 그 그림을 커밋해 새 기준으로 삼는다) · 3 모름(git 저장소가 아니다)
// 바이트가 아니라 닮은 정도(SSIM)로 견준다 — 사진 장면은 구울 때마다 0.1% 쯤 흔들린다(2026-12-31 실측 0.9988).
import { spawnSync } from 'node:child_process';
import { writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const LINE = +(process.env.GOLDEN_LINE ?? 0.99);   // 역시험: GOLDEN_LINE=0.9999 면 사진 장면의 흔들림도 걸린다
const dir = join(dirname(fileURLToPath(import.meta.url)), '../../picker/previews');
const git = (...a) => spawnSync('git', ['-C', dir, ...a], { maxBuffer: 1 << 26 });
const st = git('status', '--porcelain', '--', '.');
if (st.status !== 0) { console.log('? git 저장소가 아니라 기준 그림과 견줄 수 없다'); process.exit(3); }
const top = String(git('rev-parse', '--show-toplevel').stdout).trim();
const changed = String(st.stdout).split('\n').filter((l) => /^ ?M/.test(l)).map((l) => l.slice(3).trim());
const tmp = mkdtempSync(join(tmpdir(), 'golden-'));
const bad = [];
for (const rel of changed) {
  const old = join(tmp, 'old.jpg');
  writeFileSync(old, git('show', `HEAD:${rel}`).stdout);
  const m = String(spawnSync('ffmpeg', ['-hide_banner', '-i', join(top, rel), '-i', old, '-lavfi', 'ssim', '-f', 'null', '-']).stderr).match(/All:([\d.]+)/);
  if (!m || +m[1] < LINE) bad.push(`${rel.split('/').pop()} ${m ? m[1] : '못 잼'}`);
}
rmSync(tmp, { recursive: true, force: true });
console.log(bad.length ? `✗ 달라진 견본 ${bad.length}장(닮은 정도 ${LINE} 미만): ${bad.join(' · ')}` : `✓ 견본 그림 그대로(바이트가 다른 ${changed.length}장도 닮은 정도 ${LINE} 이상)`);
process.exit(bad.length ? 1 : 0);
