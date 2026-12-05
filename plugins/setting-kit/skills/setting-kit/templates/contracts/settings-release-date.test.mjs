// tests/contract/settings-release-date.test.mjs — 버전 정보의 «배포일» [2026-11-19 사용자 지시 · setting-kit F19]
//
// 배포일은 AppVersion 옆 상수 RELEASE_DATE 한 곳에 둔다. 판을 올리며 날짜를 잊으면 화면이 옛 날짜를 보이므로,
// 변경 기록(CHANGELOG) 표의 맨 위 날짜와 묶는다. ⚠️ 변경 기록 경로·표 꼴은 프로젝트에 맞춰 고친다
// (ExampleB 는 이 검사를 버전 번호 계약 app-changelog-version 안에 함께 둔다).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p) => readFileSync(new URL(`../../${p}`, import.meta.url), 'utf8');
const APP = 'apps/activity-app/'; // 앱 루트 — 프로젝트마다 이 한 줄

test('F19 버전 정보의 배포일(RELEASE_DATE)이 변경 기록 맨 위 날짜와 같다', () => {
  const m = read(`${APP}src/components/AppVersion.tsx`).match(
    /export const RELEASE_DATE = '(\d{4}-\d{2}-\d{2})'/,
  );
  assert.ok(m, 'RELEASE_DATE 를 못 찾았다 — 검사 불능은 통과가 아니다');
  const top = read(`${APP}CHANGELOG.md`)
    .split('\n')
    .find((l) => /^\|\s*\d{4}-\d{2}-\d{2}\s*\|/.test(l));
  assert.ok(top, '변경 기록 표에서 날짜 행을 못 찾았다 — 검사 불능은 통과가 아니다');
  const date = top.split('|')[1].trim();
  assert.equal(m[1], date, `배포일 ${m[1]} ≠ 변경 기록 맨 위 ${date} — 판을 올린 커밋에서 함께 바꾼다`);
  // 화면이 실제로 그 값을 쓰는가 — 줄만 있고 값이 딴 데서 오면 안 된다
  assert.match(read(`${APP}src/components/SettingsInfoPages.tsx`), /value=\{RELEASE_DATE\}/);
});
