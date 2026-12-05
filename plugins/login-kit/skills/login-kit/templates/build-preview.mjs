#!/usr/bin/env node
/**
 * login-kit 미리보기 만들기 — config.json 을 받아 templates/preview.html 에 채운 한 장짜리 HTML 을 쓴다.
 *
 *   node build-preview.mjs <config.json> <out.html>
 *
 * 종료코드: 0 만듦(하한선 실패 0) · 1 설정이 비었거나 하한선 실패(무엇인지 적는다) · 2 사용법 오류
 *
 * plan(방식 표 · login.md §1)이 있으면 하한선 중 «설정으로 잴 수 있는 줄»을 잰다 —
 * 1 가입은 수단만 · 4 비밀번호 두 번 · 5 재설정 자리 한 곳 · 10 iOS Apple · 11 서버 키 없는 버튼 · 16 미확인 가입 정리.
 * 나머지 줄은 «모름»(계약으로 — floor-report.mjs)이다. 통과로 섞지 않는다.
 *
 * 비어 있으면 만들지 않는 이유 — 「이유」 칸이 빈 방식 표는 사용자가 무엇을 고르는지 모른 채
 * 고르게 만든다. 팔레트가 비면 시안이 기본 회색으로 그려져 「우리 앱 분위기」를 보여 주지 못한다.
 * 로고 경로가 틀리면 글자 한 개짜리 대체 로고가 조용히 들어가므로 그것도 실패로 본다.
 */
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, resolve, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const [, , cfgPath, outPath] = process.argv;
if (!cfgPath || !outPath) {
  console.error('사용법: node build-preview.mjs <config.json> <out.html>');
  process.exit(2);
}
const HERE = dirname(fileURLToPath(import.meta.url));
const cfg = JSON.parse(readFileSync(cfgPath, 'utf8'));
const problems = [];

for (const k of ['app', 'title']) if (!cfg[k]) problems.push(`${k} 가 비었다`);
for (const k of ['canvas', 'panel', 'ink', 'mute', 'line', 'accent']) {
  if (!cfg.palette?.[k]) problems.push(`palette.${k} 가 비었다 — 프로젝트 토큰 파일에서 옮긴다`);
}
if (!cfg.palette?.dark) problems.push('palette.dark 가 비었다 — 어두운 모드 미리보기를 못 그린다(앱에 다크가 없으면 palette.dark 에 라이트 값을 그대로 넣고 그 사실을 lede 에 적는다)');
const SUPPORTED = ['email', 'google', 'apple', 'kakao', 'naver', 'line', 'microsoft', 'passkey', 'phone'];
if (!Array.isArray(cfg.methods) || cfg.methods.length === 0) problems.push('methods 가 비었다');
for (const m of cfg.methods ?? []) {
  if (!SUPPORTED.includes(m.id)) problems.push(`methods.${m.id} — 모르는 방식(가능: ${SUPPORTED.join(', ')})`);
  if (!m.why) problems.push(`methods.${m.id}.why 가 비었다 — 왜 넣(빼)는지 한 줄`);
  if (!m.where) problems.push(`methods.${m.id}.where 가 비었다 — iOS·안드로이드·웹 중 어디에 보이는지`);
  if (m.id === 'email' && m.on !== false && !['password', 'otp', 'magic'].includes(m.mode)) {
    problems.push('methods.email.mode 는 password · otp · magic 중 하나');
  }
}
const PLAN = {
  sameEmail: { reject: '거절(그 방식 이름을 알려 줌)', link: '기존 계정에 잇기' },
  confirm: { email: '메일 인증', none: '없음', phone: '휴대폰 인증(건당 과금)' },
  approval: { instant: '바로 사용', admin: '관리자 승인' },
  resetAt: { web: '웹 한 곳', app: '앱 한 곳', both: '웹·앱 둘 다' },
};
const plan = cfg.plan;
const floor = [];
const put = (n, text, ok, why) => floor.push({ n, text, state: ok === null ? 'unknown' : ok ? 'pass' : 'fail', why });
if (!plan) problems.push('plan 이 비었다 — login.md «방식 표»(같은 이메일·가입 확인·승인·재설정 자리·미완 가입 정리·가입 칸·서버 키)');
else {
  for (const [k, opts] of Object.entries(PLAN)) if (!opts[plan[k]]) problems.push(`plan.${k} 는 ${Object.keys(opts).join(' · ')} 중 하나`);
  if (plan.confirm === 'phone' && plan.phoneCostOk !== true) problems.push('plan.confirm=phone 이면 plan.phoneCostOk:true — 문자비를 누가 내는지 사용자가 정했다는 표시');
  if (!Array.isArray(plan.signupFields) || !plan.signupFields.length) problems.push('plan.signupFields 가 비었다 — 가입 카드에서 받는 칸');
  if (!Array.isArray(plan.platforms) || !plan.platforms.length) problems.push('plan.platforms 가 비었다 — ios · android · web');
  const on = (cfg.methods ?? []).filter((m) => m.on !== false);
  const at = (m, re) => re.test(m.where ?? '');
  const email = on.find((m) => m.id === 'email');
  const extra = (plan.signupFields ?? []).filter((f) => !['email', 'password', 'passwordConfirm', 'phone'].includes(f));
  put(1, '가입 카드는 수단만 묻는다', extra.length === 0, extra.length ? `수단이 아닌 칸: ${extra.join(', ')} — 온보딩으로` : '');
  if (email?.mode === 'password') put(4, '가입 때 비밀번호 두 번', (plan.signupFields ?? []).includes('passwordConfirm'), (plan.signupFields ?? []).includes('passwordConfirm') ? '' : 'signupFields 에 passwordConfirm 이 없다');
  if (email?.mode === 'password') put(5, '새 비밀번호는 한 곳에서', plan.resetAt !== 'both', plan.resetAt === 'both' ? '두 곳이면 복구 세션을 둘이 다뤄 갈라진다' : '');
  const social = on.filter((m) => !['email', 'apple', 'phone', 'passkey'].includes(m.id) && at(m, /iOS/i));
  if ((plan.platforms ?? []).includes('ios') && social.length) {
    const apple = on.find((m) => m.id === 'apple' && at(m, /iOS/i));
    put(10, 'iOS 에 다른 소셜이 있으면 Apple', !!apple, apple ? '' : `iOS 에 ${social.map((m) => m.id).join('·')} 가 있는데 Apple 이 없다(App Store 4.8)`);
  }
  const keyless = on.filter((m) => (m.id === 'naver' && plan.serverKeys?.naver !== true) || (m.id === 'apple' && at(m, /웹|web/i) && plan.serverKeys?.appleWeb !== true) || (m.id === 'line' && plan.serverKeys?.line !== true));
  put(11, '서버 키가 없는 방식은 버튼을 두지 않는다', keyless.length === 0, keyless.length ? `키 표시 없음: ${keyless.map((m) => m.id).join(', ')} — plan.serverKeys 에 true 를 적거나 where 에서 뺀다` : '');
  if (plan.confirm === 'email') {
    const ok = (typeof plan.purgeHours === 'number' && plan.purgeHours > 0) || (plan.purgeHours === null && !!plan.purgeWhy);
    put(16, '메일 미확인 가입을 정리한다(이용 기록이 있으면 그대로)', ok, ok ? '' : 'plan.purgeHours(시간) 또는 null + purgeWhy');
  }
  for (const [n, text] of [[2, '로그인은 계정을 만들지 않는다'], [3, '같은 이메일·다른 방식 정책이 계정 생성 앞에서'], [6, '소셜 전용 재설정 거절 · 같은 답'], [7, '원인별 번역 키'], [8, '진행 중 버튼 전부 잠김'], [9, '앱 소셜 SDK 먼저'], [12, '세션 부착 한 곳'], [13, '토큰 API 공용 호출'], [14, '만료로 못 보낸 것 재전송'], [15, '메일 템플릿 정본'], [17, '뒤로가기에 안 갇힘'], [18, '토큰·기존 부품으로']]) {
    if (!floor.some((f) => f.n === n)) put(n, text, null, '설정으로는 못 잰다 — 계약으로(floor-report.mjs)');
  }
  floor.sort((a, b) => a.n - b.n);
  const notes = plan.notes ?? {};
  cfg._plan = [
    ...Object.entries(PLAN).map(([k, opts]) => ({ k, v: opts[plan[k]] ?? plan[k], why: notes[k] })),
    { k: 'signupFields', v: (plan.signupFields ?? []).join(' · '), why: notes.signupFields },
    { k: 'platforms', v: (plan.platforms ?? []).join(' · '), why: notes.platforms },
    { k: 'purgeHours', v: plan.purgeHours === null ? '정리 안 함' : `${plan.purgeHours}시간`, why: plan.purgeWhy ?? notes.purgeHours },
  ];
  cfg._floor = floor;
}
if (cfg.logo) {
  const p = resolve(dirname(cfgPath), cfg.logo);
  if (!existsSync(p)) problems.push(`logo 파일이 없다: ${p}`);
  else {
    const mime = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.webp': 'image/webp' }[extname(p).toLowerCase()];
    if (!mime) problems.push(`logo 형식을 모른다: ${p}`);
    else cfg.logo = `data:${mime};base64,${readFileSync(p).toString('base64')}`;
  }
}

if (problems.length) {
  console.error(`미리보기를 만들지 않았다 — ${problems.length}건:\n- ${problems.join('\n- ')}`);
  process.exit(1);
}

const tpl = readFileSync(resolve(HERE, 'preview.html'), 'utf8');
const json = JSON.stringify(cfg).replace(/</g, '\\u003c');
const html = tpl.replace('/*__CONFIG__*/null', json).replace('__TITLE__', cfg.title.replace(/</g, '&lt;'));
writeFileSync(outPath, html);
const kb = Math.round(Buffer.byteLength(html) / 1024);
console.log(`만듦: ${outPath} (${kb}KB) · 방식 ${cfg.methods.filter((m) => m.on !== false).length}개 · 시안 ${(cfg.variants ?? []).length || 6}개`);
const fails = floor.filter((f) => f.state === 'fail');
console.log(`하한선(설정으로 잰 것) 통과 ${floor.filter((f) => f.state === 'pass').length} · 실패 ${fails.length} · 모름 ${floor.filter((f) => f.state === 'unknown').length}`);
if (fails.length) {
  console.error(`하한선 실패 ${fails.length}건 — 미리보기는 만들었지만 설정을 고친다:\n- ${fails.map((f) => `${f.n}줄 ${f.text}: ${f.why}`).join('\n- ')}`);
  process.exitCode = 1;
}
if (kb > 2000) console.error('⚠ 2MB 가 넘는다 — 로고를 줄여(운영체제별: 맥 sips -Z 240 · 그 밖 ImageMagick magick -resize 240) 다시 만든다');
