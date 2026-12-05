// 더보기 «개인정보처리방침»은 웹을 띄우지 않고 앱 안 화면으로 [2026-11-18 사용자 지시] ·
// «가입 안내 다시 보기» 줄은 걷었다 [같은 날 사용자 지시].
// ⚠️ setting-kit 견본으로 옮길 때 — 앱 루트는 아래 `APP` 한 줄만 바꾼다. ExampleB 전용 자리(바꾸거나 지울 것): 맨 위 import 의 settings-menu 경로 · 웹 처리방침 페이지(apps/admin-web/app/privacy) · 본문 부품 파일 목록(SafetyHelpSheet·LegalNoticeScreen)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SETTINGS_MENU } from '../../apps/activity-app/src/settings-menu.ts';
const APP = 'apps/activity-app/'; // 앱 루트 — 프로젝트마다 이 한 줄

const read = (p) => readFileSync(new URL(`../../${p}`, import.meta.url), 'utf8');
const codeOnly = (t) => t.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '');
const rows = SETTINGS_MENU.flatMap((g) => g.rows);

test('① 처리방침은 앱 안 화면(page) — 웹 주소를 열지 않는다', () => {
  assert.equal(rows.find((r) => r.key === 'privacy')?.kind, 'page');
  const s = codeOnly(read(`${APP}src/screens/SettingsScreen.tsx`));
  assert.match(s, /openCard === 'privacy' \? <PrivacyPage \/>/);
  assert.doesNotMatch(s, /PRIVACY_URL/, '아직 웹을 띄운다');
});

test('② 앱 처리방침은 웹과 «같은 원본» — 문장을 새로 짓지 않는다', () => {
  const p = codeOnly(read(`${APP}src/components/SettingsInfoPages.tsx`));
  const body = p.slice(p.indexOf('export function PrivacyPage'));
  for (const k of ['CONSENT_ITEMS.map(', 'retentionRows().map(', 'disclosureRows().map('])
    assert.ok(body.includes(k), `${k} 를 그리지 않는다`);
  const rev = /export const PRIVACY_REVISED = '([\d-]+)'/.exec(p)?.[1];
  const web = /const REVISED = '([\d-]+)'/.exec(read('apps/admin-web/app/privacy/page.tsx'))?.[1];
  assert.ok(rev && rev === web, `개정일이 웹(${web})과 다르다(${rev})`);
});

test('③ «가입 안내 다시 보기» 줄이 없다', () => {
  assert.equal(
    rows.find((r) => r.key === 'onboarding'),
    undefined,
    '가입 안내 다시 보기가 돌아왔다',
  );
});

test('④ 법정 고지는 처음 들어올 때 카드가 전부 접혀 있다 [2026-11-18 사용자 지시]', () => {
  const l = codeOnly(read(`${APP}src/screens/LegalNoticeScreen.tsx`));
  assert.match(
    l,
    /const \[open, setOpen\] = useState<number \| null>\(null\);/,
    '처음부터 펼쳐진 카드가 있다',
  );
});

test('⑤ 동의·공지·도움말·법정 고지·처리방침은 같은 하위 화면 틀 — 다른 것은 세부 기능뿐 [2026-11-18 사용자 지시]', () => {
  for (const k of ['consent', 'notices', 'help', 'legal', 'privacy'])
    assert.equal(
      rows.find((r) => r.key === k)?.kind,
      'page',
      `「${k}」가 다른 틀(창·전체 화면)로 열린다`,
    );
  assert.equal(rows.find((r) => r.key === 'legal')?.label, '법정 고지');
  const s = codeOnly(read(`${APP}src/screens/SettingsScreen.tsx`));
  assert.match(s, /openCard === 'help' \? <SafetyHelpBody/);
  assert.match(s, /openCard === 'legal' \? <LegalNoticeBody \/>/);
  // 본문은 같은 묶음 부품으로 — 제 나름의 머리·카드를 다시 만들지 않는다.
  for (const [f, fn] of [
    [`${APP}src/components/SafetyHelpSheet.tsx`, 'export function SafetyHelpBody'],
    [`${APP}src/screens/LegalNoticeScreen.tsx`, 'export function LegalNoticeBody'],
    [`${APP}src/components/SettingsInfoPages.tsx`, 'export function PrivacyPage'],
  ]) {
    const t = codeOnly(read(f));
    const at = t.indexOf(fn);
    const body = t.slice(at, t.indexOf('\n}\n', at));
    assert.ok(at >= 0 && body.includes('<SettingsGroup'), `${fn} 가 묶음 부품을 쓰지 않는다`);
    assert.doesNotMatch(body, /<Card\b|<FlowHeader|<CollapsibleCard/, `${fn} 가 다른 틀을 섞는다`);
  }
});
