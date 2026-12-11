// tests/contract/settings-menu.test.mjs — 설정 첫 화면 목록 [2026-11-17 사용자 지시]
//
// 「설정을 참고 앱(More)처럼 기능으로 세분화 · 문의·의견 · 오픈소스 라이선스 · 사업자 정보 · 공지사항 · SNS ·
//  버전 정보가 어디엔가 들어가야 한다」. 지키는 것:
//   ① 사용자가 요구한 줄이 표에 다 있고, 각 줄이 «갈 곳»을 갖는다(page 는 화면이, 그 밖은 pressMenu 가 잇는다)
//   ② 사업자 정보에 주소·주민번호를 싣지 않는다(사용자 지시)
//   ③ 오픈소스 목록이 앱의 직접 의존을 전부 담는다(생성물이 낡으면 붉어진다)
//   ④ 하위 화면에서 안드로이드 뒤로 = 설정 목록으로
//   ⑤ 앱 공지 거르기 ⑥ 탭 이름 «더보기» · 옛 «설정 › …» 길 안내가 남지 않았다 ⑦ 앱 화면에 날 색이 없다 (setting-kit F9·P11·F10)
// ⚠️ setting-kit 견본으로 옮길 때 — 앱 루트는 아래 `APP` 한 줄만 바꾼다. ExampleB 전용 자리(바꾸거나 지울 것): 웹 사전 경로(apps/admin-web·packages/shared) · ⑧ 의 하위 화면 파일 목록(ConsentScreen·MyDataScreen·ContestCueCard …) · 활동 자격 안 MyDataBody
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
const APP = 'apps/activity-app/'; // 앱 루트 — 프로젝트마다 이 한 줄

const read = (p) => readFileSync(new URL(`../../${p}`, import.meta.url), 'utf8');
const codeOnly = (t) =>
  t
    .replace(/\{\/\*[\s\S]*?\*\/\}/g, '')
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/\/\/[^\n]*/g, '');
const A = `${APP}src/`;
const MENU = codeOnly(read(`${A}settings-menu.ts`));
const SET = codeOnly(read(`${A}screens/SettingsScreen.tsx`));

/** 표의 줄 — { key, kind } 만 뽑는다(글자 모양이 아니라 «무엇이 있나»를 본다). */
const rows = [...MENU.matchAll(/\{\s*key: '(\w+)',[^{}]*kind: '(page|action|link)'/g)].map((m) => ({
  key: m[1],
  kind: m[2],
}));

test('① 요구한 줄이 다 있고, 줄마다 갈 곳이 있다', () => {
  const keys = rows.map((r) => r.key);
  for (const k of ['contact', 'licenses', 'business', 'notices', 'instagram', 'tiktok', 'version'])
    assert.ok(keys.includes(k), `설정 목록에 「${k}」 줄이 없다`);
  // pressMenu 본문 — 끝을 «찾아» 자른다(길이로 자르지 않는다).
  const at = SET.indexOf('const pressMenu');
  assert.ok(at > 0, 'pressMenu 가 없다');
  const body = SET.slice(at, SET.indexOf('\n  };', at));
  for (const r of rows) {
    if (r.kind === 'page')
      assert.match(
        SET,
        new RegExp(`openCard === '${r.key}'`),
        `「${r.key}」 화면이 없다 — 눌러도 빈 화면`,
      );
    else
      assert.match(
        body,
        new RegExp(`\\b${r.key}: `),
        `「${r.key}」 줄이 아무 데도 이어지지 않는다`,
      );
  }
});

test('② 사업자 정보 — 상호·대표자·등록번호만 · 주소·주민번호는 싣지 않는다', () => {
  const info = codeOnly(read(`${A}about-info.ts`));
  const biz = info.slice(
    info.indexOf('export const BUSINESS'),
    info.indexOf('} as const', info.indexOf('export const BUSINESS')),
  );
  assert.match(biz, /bizNo: '\d{3}-\d{2}-\d{5}'/, '사업자등록번호가 없다');
  assert.doesNotMatch(
    biz,
    /address|addr|주소|rrn|주민/i,
    '사업자 정보에 주소·주민번호 칸이 생겼다',
  );
  assert.doesNotMatch(info, /\d{6}-[1-4]\d{0,6}/, '주민번호 모양의 값이 있다');
});

test('③ 오픈소스 목록이 앱의 직접 의존을 전부 담는다 — 낡으면 node scripts/gen-app-licenses.mjs', () => {
  const pkg = JSON.parse(read(`${APP}package.json`));
  const gen = read(`${A}oss-licenses.generated.ts`);
  // 포맷터가 키 따옴표·줄을 바꾼다 — 모양이 아니라 «name 값»을 본다.
  const names = new Set([...gen.matchAll(/["']?name["']?:\s*["']([^"']+)["']/g)].map((m) => m[1]));
  const missing = Object.keys(pkg.dependencies ?? {})
    .filter((n) => !n.startsWith('@exampleb/'))
    .filter((n) => !names.has(n));
  assert.deepEqual(missing, [], `오픈소스 목록에 빠진 직접 의존: ${missing.join(', ')}`);
});

test('④ 하위 화면에서 안드로이드 뒤로 = 설정 목록으로(앱을 나가지 않는다)', () => {
  const at = SET.indexOf("addEventListener('hardwareBackPress'");
  assert.ok(at > 0, '하위 화면의 뒤로 단추를 받지 않는다 — 누르면 앱 흐름이 통째로 뒤로 간다');
  const blk = SET.slice(at, SET.indexOf('});', at));
  assert.match(blk, /setOpenCard\(null\)/, '뒤로 단추가 설정 목록으로 돌아가지 않는다');
  assert.match(blk, /return true/, '뒤로 단추를 삼키지 않는다 — 앱도 함께 뒤로 간다');
});

test('⑤ 앱 공지 — 테스터 안내는 빼고, 업체용 설명서는 운영자에게만(정식 출시 기준 · 2026-11-17 사용자 지시)', () => {
  const src = codeOnly(read(`${A}components/SettingsInfoPages.tsx`));
  const at = src.indexOf('export function noticeForApp');
  assert.ok(at > 0, '앱 공지를 거르는 함수가 없다');
  const body = src.slice(at, src.indexOf('\n}', at));
  assert.match(body, /startsWith\('\[테스터'\)\)\s*return false/, '테스터 안내가 앱 공지에 나간다');
  assert.match(
    body,
    /startsWith\('\[설명서'\)\)\s*return operator/,
    '업체용 설명서가 손님에게도 보인다',
  );
  // 목록이 실제로 그 함수를 거친다
  assert.match(
    src,
    /filter\([^;]*noticeForApp\(p\.title, operator\)/,
    '공지 목록이 거르기 함수를 거치지 않는다',
  );
  assert.match(
    SET,
    /<NoticesPage operator=\{isOperator === true \|\| isAdmin === true\}/,
    '공지 화면에 운영자 여부를 넘기지 않는다',
  );
});

/** 폴더 아래 소스 파일 — node_modules·빌드 산출물은 뺀다. */
const walk = (dir, ext) =>
  readdirSync(new URL(`../../${dir}`, import.meta.url), { recursive: true })
    .filter((f) => ext.test(f) && !/node_modules|\.next|generated/.test(f))
    .map((f) => `${dir}${f}`);

test('⑥ 탭 이름은 «더보기» · 옛 «설정 › …» 길 안내가 앱·웹·서버 사전에 남지 않았다 (setting-kit F9·P11)', () => {
  const app = read(`${APP}App.tsx`).replace(/\s+/g, ' ');
  assert.match(
    app,
    /\{ key: 'settings', Icon: IconDots, label: '더보기' \}/,
    '탭 이름이 «더보기»가 아니다(또는 점 세 개 아이콘이 아니다)',
  );
  // 「설정 › 탈퇴」·“Settings → …” 처럼 «설정»으로 시작하는 길 — 그 자리는 이제 없다(2026-11-17 D-1100).
  //   「조직 설정 › …」·«폰 설정 → …»은 «설정» 앞이 따옴표·줄 머리가 아니라 걸리지 않는다. 웹 자체 메뉴(lib/i18n 의 「설정 → 기구 등록」)는 웹의 «설정»이라 보지 않는다.
  const stale = /(^|['"`「“(])\s*(설정|Settings|設定|设置)\s*[›→]|설정에서 먼저/m;
  const files = [
    ...walk(`${APP}src/`, /\.(ts|tsx)$/),
    ...walk('apps/admin-web/app/', /\.(ts|tsx)$/),
    ...walk('apps/admin-web/lib/services/', /\.(ts|tsx)$/),
    ...walk('packages/shared/src/', /\.(ts|tsx)$/),
  ];
  const hits = files.filter((f) => stale.test(codeOnly(read(f))));
  assert.deepEqual(hits, [], `옛 «설정 › …» 길 안내가 남았다: ${hits.join(', ')}`);
});

test('⑦ 앱 화면은 날 색을 쓰지 않는다 — 색은 theme 토큰에서만 (setting-kit F10 · 웹 디자인 가드는 앱을 보지 않는다)', () => {
  const files = [`${APP}App.tsx`, ...walk(`${APP}src/`, /\.tsx$/)];
  const hits = files.filter((f) => /['"`]#[0-9a-fA-F]{3,8}\b/.test(codeOnly(read(f))));
  assert.deepEqual(hits, [], `앱 화면에 날 색이 있다: ${hits.join(', ')}`);
});

test('⑧ 하위 화면은 한 묶음 문법 — 소제목은 카드 밖 · 줄 사이 실선은 부품이 긋는다 (2026-11-18 사용자 지적 「메뉴가 차이가 명확하지 않다」)', () => {
  const ui = codeOnly(read(`${APP}src/components/ui.tsx`));
  const at = ui.indexOf('export function SettingsGroup');
  assert.ok(at > 0, '묶음 부품(SettingsGroup)이 없다');
  const body = ui.slice(at, ui.indexOf('\nexport function', at + 1));
  // 소제목이 카드(ui.card) «앞»에 — 카드 안에 두면 줄과 같은 무게로 읽힌다.
  const title = body.indexOf('style={ui.setGroupTitle}'); // ⚠️ 접두가 같은 setGroupTitled(바깥 틀)와 가른다
  const card = body.indexOf('ui.card');
  assert.ok(title > 0 && card > title, '소제목이 카드 밖 위에 있지 않다');
  assert.match(body, /i > 0 \? <SettingSep \/> : null/, '줄 사이 실선을 부품이 긋지 않는다');
  assert.match(body, /c\.type === Fragment/, '<>…</> 안의 줄이 한 덩어리로 묶인다(사이 실선 없음)');
  // 하위 화면 파일이 묶음 부품을 쓴다 — 하나라도 옛 카드 한 장으로 돌아가면 그 화면만 결이 어긋난다.
  for (const f of [
    `${APP}src/screens/ConsentScreen.tsx`,
    `${APP}src/screens/MyDataScreen.tsx`,
    `${APP}src/components/ProfileCard.tsx`,
    `${APP}src/components/ContestCueCard.tsx`,
    `${APP}src/components/SettingsInfoPages.tsx`,
  ]) {
    const src = codeOnly(read(f));
    assert.match(src, /<SettingsGroup/, `${f} 가 묶음 부품을 쓰지 않는다`);
    assert.doesNotMatch(
      src,
      /<SettingSep \/>/,
      `${f} 가 실선을 손으로 긋는다 — 묶음 안에서 두 번 그어진다`,
    );
  }
  // 동의·내 정보는 더보기 «하위 화면 틀» 안에 본문으로 연다 — 탭을 덮는 다른 화면(FlowHeader)으로 나가면 머리·여백·탭 바가 계정과 갈린다(2026-11-18 실측).
  const menu = codeOnly(read(`${APP}src/settings-menu.ts`)).replace(/\s+/g, ' ');
  for (const k of ['consent', 'papers'])
    assert.match(
      menu,
      new RegExp(`key: '${k}'[^}]*kind: 'page'`),
      `더보기 「${k}」 줄이 하위 화면이 아니다`,
    );
  const set = codeOnly(read(`${APP}src/screens/SettingsScreen.tsx`)).replace(/\s+/g, ' ');
  assert.match(
    set,
    /openCard === 'papers' \? \([\s\S]*?<MyDataBody \/> <\/>/, // 2026-11-18 내 정보 → 활동 자격에 합침
    '내 정보 본문이 하위 화면 틀 안에 없다',
  );
  // 동의·내 정보는 제 나름의 제목 글씨를 두지 않는다(옛 groupTitle — 주황 큰 글씨가 화면마다 달랐다).
  for (const f of ['ConsentScreen', 'MyDataScreen'])
    assert.doesNotMatch(
      read(`${APP}src/screens/${f}.tsx`),
      /groupTitle/,
      `${f} 에 옛 묶음 제목이 남았다`,
    );
});

test('⑨ 하위 화면을 열면 맨 위부터 — 아래쪽 줄로 연 화면이 목록의 스크롤 위치를 물려받지 않는다 (setting-kit P13 · 2026-11-18 실측)', () => {
  const set = codeOnly(read(`${APP}src/screens/SettingsScreen.tsx`)).replace(/\s+/g, ' ');
  // 목록과 하위 화면이 같은 ScrollView 를 쓴다 — 열 화면(openCard)이 바뀔 때 맨 위로 돌려야 한다.
  assert.match(set, /ref=\{scrollRef\}/, '스크롤을 붙잡을 손잡이가 없다');
  assert.match(
    set,
    /useEffect\(\(\) => \{ scrollRef\.current\?\.scrollTo\(\{ y: 0[^}]*\}\); \}, \[openCard\]\)/,
    '열린 화면이 바뀌어도 맨 위로 돌리지 않는다',
  );
});
