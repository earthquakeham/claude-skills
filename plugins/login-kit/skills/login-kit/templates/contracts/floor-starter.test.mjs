/**
 * login-kit 하한선 계약 시작판 — 줄마다 «어느 파일의 어느 블록에 무엇이 있어야/없어야 하나»를 적으면
 * 그 줄의 계약이 하나씩 생긴다. 파일 자리를 비워 두면 그 줄은 skip(= floor-report 의 «모름»)이다.
 *
 *   복사: tests/contract/floor-starter.test.mjs + floor-helpers.mjs
 *   실행: node --test tests/contract/floor-starter.test.mjs
 *   판정표: floor.json 의 줄마다 tests 에 이 파일을 적으면 floor-report.mjs 가 통과/실패/모름을 낸다
 *
 * ⚠️ 이것은 «첫 판»이다. 정규식은 프로젝트 코드에 맞춰 고치고, 고친 줄은 반드시 역검증한다:
 *    지키려는 코드를 사본을 뜬 뒤 일부러 깨서 붉어지는지 → 되돌려 초록인지. 두 번 다 본다.
 *    (git checkout 으로 되돌리지 않는다 — 커밋 안 한 작업까지 날아간다)
 * ⚠️ 줄마다 «한 자리»가 아니라 «모든 자리»가 필요하면 count 를 쓴다(예: 스크롤 수 == 키보드 속성 수).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { src, block, flat, count } from './floor-helpers.mjs';

// ── 바꿀 곳 ─────────────────────────────────────────────────────────────
// file: 저장소 루트 기준 경로(null = 아직 없음 → 모름) · anchor: 블록을 찾는 «늘 있는 구조»(없으면 파일 전체)
// must: 있어야 하는 것 · mustNot: 없어야 하는 것 · same: [a, b] 두 정규식의 개수가 같아야 한다
const CHECKS = [
  { line: 'O3 아래 버튼 — 키보드 높이를 음수로 쓰지 않는다', file: null, anchor: 'Keyboard.addListener',
    must: [/Math\.max\(\s*0\s*,\s*e\.endCoordinates\.height\s*\)/] },
  { line: 'O3 아래 버튼 — 시스템 바 높이를 못 읽으면 48', file: null, anchor: null,
    must: [/insets\??\.bottom\s*\?\?\s*\(?[^)]*48/] },
  { line: 'O12 전체 동의는 선택 항목까지 켠다', file: null, anchor: 'const toggleAll',
    // 닻 = «전체 동의» 함수 · 그 안에서 선택 목록을 쓰고, 필수만 거르지 않는다
    must: [/OPTIONAL|optional/], mustNot: [/\.filter\([^)]*required/] },
  { line: 'L2 로그인 소셜은 «로그인 까닭»을 왕복에 싣는다', file: null, anchor: null,
    // 두 까닭이 «값으로» 넘겨지는가(낱말이 어딘가 있는가가 아니라) — 카드마다 다른 묶음을 만든다
    must: [/\(\s*['"]login['"]\s*\)/, /\(\s*['"]signup['"]\s*\)/] },
  { line: 'L8 진행 중이면 소셜 버튼도 잠근다', file: null, anchor: null,
    // 부품 이름을 프로젝트 것으로 · 속성은 화살표(=>)의 > 를 넘어야 하므로 [^>]* 대신 «/> 전까지»로 본다
    same: [/<SocialButton\b/, /<SocialButton\b(?:(?!\/>)[\s\S])*?disabled=/] },
  { line: 'A1 경보 채널만 방해금지를 넘는다', file: null, anchor: null,
    must: [/bypassDnd:\s*true/], same: [/bypassDnd:\s*true/, /importance:\s*\S*MAX/] },
];
// ────────────────────────────────────────────────────────────────────────

for (const c of CHECKS) {
  test(c.line, (t) => {
    if (!c.file) return t.skip('파일 자리가 비었다 — 모름');
    const whole = src(c.file);
    if (whole == null) return t.skip(`파일이 없다: ${c.file} — 모름`);
    const body = c.anchor ? block(whole, c.anchor) : whole;
    assert.ok(body, `닻 «${c.anchor}» 를 못 찾았다 — 구조가 바뀌었으면 닻을 옮긴다`);
    const f = flat(body);
    for (const re of c.must ?? []) assert.match(f, re, `있어야 한다: ${re}`);
    for (const re of c.mustNot ?? []) assert.doesNotMatch(f, re, `없어야 한다: ${re}`);
    if (c.same) assert.equal(count(f, c.same[0]), count(f, c.same[1]), `개수가 같아야 한다: ${c.same[0]} == ${c.same[1]}`);
  });
}
