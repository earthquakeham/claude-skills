// 여정 비교 페이지의 «의견 반영» 보내기 — 댓글 한 통은 UTF-8 4 KiB 까지다(넘으면 invalid · 2026-11-16 실측: 의견 21건이 거절됐다).
// 지키는 것: ① 조각마다 4 KiB 미만 · 글자를 잃지 않는다 ② 성공하면 창을 닫는다 ③ 보내기(sendToClaude)는 한 번 · 맨 먼저(누른 동작이 식기 전)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const html = readFileSync(new URL('../journey-preview.html', import.meta.url), 'utf8');
const src = html.slice(html.indexOf('const LIMIT ='), html.indexOf('let comments = null'));
const { chunks, bytes } = new Function(`${src}; return { chunks, bytes };`)();

test('① 조각마다 4 KiB 미만 · 이어 붙이면 원문 그대로', () => {
  const item = (i) => `■ ${i}. 시작 로고\n  · [S${i}] (다름)\n    문제: 로고만 있어 첫 화면에 «이 앱의 얼굴»이 없다\n  의견: ${'원장님 캐릭터를 정해 로고 뒤에 2초 띄운다 '.repeat(8)}`;
  const parts = ['[login-kit 여정 의견] 머리', ...Array.from({ length: 21 }, (_, i) => item(i + 1)), '끝맺음'];
  const cs = chunks(parts);
  assert.ok(cs.length > 1, '4 KiB 를 넘는 글을 한 통에 담는다');
  for (const c of cs) assert.ok(bytes(c) + 200 < 4096, `조각 ${bytes(c)}바이트 — 머리·끝맺음 붙이면 넘는다`);
  assert.equal(cs.join('\n\n'), parts.join('\n\n'), '나누다 글자를 잃었다');
  const huge = chunks(['가'.repeat(5000)]);
  assert.ok(huge.every((c) => bytes(c) <= 3600) && huge.join('') === '가'.repeat(5000), '한 항목이 커도 자른다');
  assert.deepEqual(chunks(['a\u0001b\tc\nd']), ['ab\tc\nd'], '제어 문자를 남긴다');
});

test('② 성공하면 창을 닫고 · ③ 보내기는 한 번', () => {
  const go = html.slice(html.indexOf("$('sendGo').addEventListener"), html.indexOf('} catch (e) {', html.indexOf("$('sendGo').addEventListener")));
  assert.match(go, /\$\('send'\)\.close\(\)/, '보낸 뒤 창이 열려 있다');
  assert.equal(go.match(/sendToClaude\(/g)?.length, 1, 'Claude 에게 보내기는 한 번만');
  // 보내기가 «첫 기다림»이어야 한다 — 앞에 create·reply 를 기다리면 누른 동작이 식어 거절된다(2026-11-16 실측)
  const first = go.search(/await comments\.(sendToClaude|create|reply)\(/);
  assert.equal(go.slice(first, first + 32), 'await comments.sendToClaude({ an', '보내기 전에 다른 쓰기를 기다린다');
  assert.doesNotMatch(go, /comments\.create\(/, '스레드를 따로 만들면 Claude 에게 안 넘어간다');
  assert.match(go, /comments\.reply\(threadId, tag\(i\) \+ cs\[i\]\)/, '나머지 통을 이어 붙이지 않는다');
});

test('④ 보내는 글에 비교 대상이 실린다 — 기준(ExampleB)·지금 웹·앱·근거 자리 (2026-11-16 사용자 지시)', () => {
  const mp = html.slice(html.indexOf('function messageParts()'), html.indexOf('const message ='));
  for (const [k, why] of [['m.base', '기준'], ['m.web', '지금 웹'], ['m.app', '지금 앱'], ['m.ref', '기준 근거'], ['m.basis', '문제'], ['m.action', '제안']])
    assert.ok(mp.includes(k), `보내는 글에 «${why}»가 없다 — 받는 쪽이 무엇과 비교했는지 모른다`);
});

test('⑤ 의견 단추 = 한 번에 복사 · 눌렀는지·됐는지가 단추에 보인다 (2026-11-16 사용자 지시)', () => {
  assert.match(html, /\$\('runAll'\)\.addEventListener\('click', copyAll\)/, '단추가 복사가 아닌 다른 일을 한다');
  const fn = html.slice(html.indexOf('async function copyAll()'), html.indexOf("$('runAll').addEventListener"));
  assert.match(fn, /const text = message\(\)/, '보내는 글과 같은 글을 복사하지 않는다');
  assert.match(fn, /b\.classList\.add\(ok \? 'done' : 'fail'\)/, '결과가 단추에 안 보인다');
  assert.match(fn, /if \(!ok\) openSend\(\)/, '복사가 막혀도 글을 꺼낼 길이 없다');
  assert.match(html, /\.btn:active:not\(:disabled\) \{/, '누르는 순간이 안 보인다');
  assert.match(html, /\.btn\.done \{/);
});
