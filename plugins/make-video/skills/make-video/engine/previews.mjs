// 시각 선택 HTML 의 기본 견본 그림을 굽는다 — 선택지 하나마다 «그것만 바꾼» 한 장(전환·형식은 세 장 띠).
//
// 쓰는 법:  node previews.mjs                 # ../picker/previews/<코드>.jpg 를 전부 새로 굽는다
//           node previews.mjs C              # 그 항목만
// ★ 기본 견본은 samples/demo(사람 얼굴 없는 실사 사진)로 찍는다 — 실제 고객 자료가 스킬 폴더에 남지 않게.
// ★ 사용자 자료가 있으면 기획 화면이 그 자료로 다시 굽는다(picker.mjs /opt) — 규칙은 previewkit.mjs 한 곳.
// ★ options.json 에 선택지를 더하면 이것을 다시 돌린다. 선택 HTML 은 그림이 없으면 «견본 없음»으로 뜬다.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { ENGINE, OPTIONS } from './lib.mjs';
import { shootPreview } from './previewkit.mjs';

const OUT = join(ENGINE, '../picker/previews');
mkdirSync(OUT, { recursive: true });
const only = process.argv[2];
for (const [sec, def] of Object.entries(OPTIONS)) {
  if (sec.startsWith('_') || (only && only !== sec)) continue;
  for (const key of Object.keys(def.options)) {
    await shootPreview({ sec, key, out: join(OUT, `${key}.jpg`) });
    console.log('→', key);
  }
}
