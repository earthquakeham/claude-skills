#!/usr/bin/env node
/**
 * login-kit 온보딩 미리보기 — onboarding config.json 을 받아 onboarding-preview.html 에 채운 한 장짜리 HTML 을 쓴다.
 *
 *   node build-onboarding.mjs <config.json> <out.html>
 *
 * 종료코드: 0 만듦(하한선 위반 0) · 1 설정이 비었거나 하한선 위반(무엇인지 적는다) · 2 사용법 오류
 *
 * 왜 하한선을 여기서 재나 — 설정 단계(O1)에서 어긋난 순서·빠진 표기를 잡으면 코드를 짜기 전에 고친다.
 * 기계로 잴 수 있는 줄만 잰다(onboarding.md §4 의 1·6·8·11·12줄 + 웹 백그라운드 금지 · 받을 근거).
 * 나머지 줄은 «모름»으로 화면에 그대로 보여 준다 — 통과로 섞지 않는다.
 */
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, resolve, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const [, , cfgPath, outPath] = process.argv;
if (!cfgPath || !outPath) {
  console.error('사용법: node build-onboarding.mjs <config.json> <out.html>');
  process.exit(2);
}
const HERE = dirname(fileURLToPath(import.meta.url));
const cfg = JSON.parse(readFileSync(cfgPath, 'utf8'));
const problems = [];
const KINDS = ['splash', 'type', 'info', 'service', 'org', 'permission', 'consent'];
const PERMS = ['notify', 'location', 'battery', 'camera', 'other'];
const PERM_ORDER = { notify: 0, location: 1, battery: 2 };

for (const k of ['app', 'title', 'stack']) if (!cfg[k]) problems.push(`${k} 가 비었다${k === 'stack' ? ' — 앱 방식(expo · capacitor · native · web-only)' : ''}`);
if (cfg.stack && !['expo', 'capacitor', 'native', 'web-only'].includes(cfg.stack)) problems.push('stack 은 expo · capacitor · native · web-only 중 하나');
for (const k of ['canvas', 'panel', 'ink', 'mute', 'line', 'accent']) {
  if (!cfg.palette?.[k]) problems.push(`palette.${k} 가 비었다 — 프로젝트 토큰 파일에서 옮긴다`);
}
if (!cfg.palette?.dark) problems.push('palette.dark 가 비었다 — 다크가 없으면 라이트 값을 그대로 넣고 lede 에 적는다');
if (!Array.isArray(cfg.types) || cfg.types.length === 0) problems.push('types 가 비었다 — 계정 유형(하나뿐이면 하나)');

const floor = []; // { n, text, state: 'pass'|'fail'|'unknown', why }
const fail = (n, text, why) => floor.push({ n, text, state: 'fail', why });
const pass = (n, text) => floor.push({ n, text, state: 'pass' });

for (const t of cfg.types ?? []) {
  if (!t.id || !t.label) problems.push('types[].id·label 이 비었다');
  if (!t.caption) problems.push(`types.${t.id}.caption 이 비었다 — 업종 이름을 박지 않은 범용 한 줄`);
  for (const plat of ['app', 'web']) {
    const steps = t.flow?.[plat];
    if (!Array.isArray(steps)) { problems.push(`types.${t.id}.flow.${plat} 가 비었다(그 플랫폼에 온보딩이 없으면 [])`); continue; }
    const tag = `${t.label}·${plat === 'app' ? '앱' : '웹'}`;
    steps.forEach((s, i) => {
      if (!KINDS.includes(s.kind)) problems.push(`${tag} ${i + 1}단계 kind 모름: ${s.kind}(가능: ${KINDS.join(', ')})`);
      if (s.kind !== 'splash' && !s.title) problems.push(`${tag} ${i + 1}단계 title 이 비었다`);
      if (s.kind === 'info' || s.kind === 'org') {
        for (const f of s.fields ?? []) {
          if (typeof f.required !== 'boolean') problems.push(`${tag} 칸 «${f.label}» required 가 없다 — (필수)/(선택)을 정해야 한다`);
          if (!f.usedBy) problems.push(`${tag} 칸 «${f.label}» usedBy 가 비었다 — 쓰는 시나리오·기능이 없으면 받지 않는다`);
        }
      }
      if (s.kind === 'permission') {
        if (!PERMS.includes(s.perm)) problems.push(`${tag} 권한 perm 모름: ${s.perm}`);
        if (!s.why) problems.push(`${tag} 권한 «${s.title}» why 가 비었다`);
        if (!s.without) problems.push(`${tag} 권한 «${s.title}» without 이 비었다 — «그래도 나중에» 팝업의 안 되는 기능`);
      }
      if (s.kind === 'consent' && !(s.items ?? []).every((c) => typeof c.required === 'boolean')) problems.push(`${tag} 약관마다 required 가 필요하다`);
      if (s.kind === 'service' && !['one', 'many'].includes(s.pick)) problems.push(`${tag} 서비스 pick 은 one · many`);
    });
    // 하한선 — 기계로 재는 줄
    const body = steps.filter((s) => s.kind !== 'splash');
    if (body.length) {
      const firstOk = cfg.types.length < 2 || body[0].kind === 'type';
      const lastOk = body[body.length - 1].kind === 'consent';
      const permAt = body.findIndex((s) => s.kind === 'permission');
      const infoAt = body.findIndex((s) => s.kind === 'info');
      const orderOk = permAt < 0 || infoAt < 0 || infoAt < permAt;
      if (firstOk && lastOk && orderOk) pass(1, `${tag} 유형 → 정보 → 설정 → 동의 순서`);
      else fail(1, `${tag} 유형 → 정보 → 설정 → 동의 순서`, [!firstOk && '첫 단계가 유형이 아니다', !lastOk && '마지막이 약관 동의가 아니다', !orderOk && '설정이 정보보다 앞이다'].filter(Boolean).join(' · '));
    }
    const perms = steps.filter((s) => s.kind === 'permission');
    if (plat === 'web' && perms.some((p) => p.perm === 'battery' || p.perm === 'location' && p.background)) {
      fail(6, `${tag} 백그라운드 권한 단계`, '웹에는 백그라운드 실행이 없다(onboarding.md §2) — 웹 흐름에서 뺀다');
    }
    if (plat === 'app' && perms.length) {
      const ord = perms.map((p) => PERM_ORDER[p.perm] ?? 9);
      const sorted = ord.every((v, i) => i === 0 || ord[i - 1] <= v);
      sorted ? pass(6, `${tag} 권한 순서 알림 → 위치 → 배터리`) : fail(6, `${tag} 권한 순서 알림 → 위치 → 배터리`, `지금: ${perms.map((p) => p.perm).join(' → ')}`);
    }
    if (plat === 'app' && steps.some((s) => s.kind === 'splash')) pass(5, `${tag} 시작 로고 있음 — 이음매는 화면으로`);
    if (steps.some((s) => s.kind === 'info' || s.kind === 'org')) pass(8, `${tag} 모든 칸에 (필수)/(선택) · 쓰는 곳`);
    if (steps.some((s) => s.kind === 'splash') && plat === 'web') fail(5, `${tag} 시작 로고`, '업무 웹에는 넣지 않는다 — 넣을 까닭이 있으면 webSplashWhy 에 적는다');
    for (const s of steps.filter((x) => x.kind === 'consent')) {
      s.allIncludesOptional === true ? pass(12, `${tag} 전체 동의 = 선택 포함`) : fail(12, `${tag} 전체 동의 = 선택 포함`, 'allIncludesOptional 이 true 가 아니다');
    }
    for (const s of steps.filter((x) => x.kind === 'service')) {
      if (t.id === 'operator' && s.pick !== 'one') fail(10, `${tag} 운영자 서비스 하나`, 'pick 이 one 이 아니다');
      else if (t.id === 'operator') pass(10, `${tag} 운영자 서비스 하나(화면) — 서버 거절은 계약으로`);
    }
  }
}
if (cfg.types?.some((t) => t.preselected)) fail(11, '계정 유형을 미리 골라 둠', 'preselected 를 지운다');
else if (cfg.types?.length > 1) pass(11, '계정 유형을 미리 골라 두지 않음');
// 웹 시작 로고는 까닭이 있으면 허용
if (cfg.webSplashWhy) for (const f of floor) if (f.n === 5 && f.state === 'fail') { f.state = 'pass'; f.why = `까닭: ${cfg.webSplashWhy}`; }
const measured = new Set(floor.map((f) => f.n));
for (const [n, text] of [[2, '이전·다음 · 첫 화면 이전 = 로그아웃'], [3, '아래 버튼이 시스템 바·키보드에 안 가림'], [4, '하드웨어 뒤로가기에 안 갇힘'], [7, '설명 화면 → OS 창 · 그래도 나중에'], [9, '번호 중복을 정보 단계에서'], [13, '드롭다운 부품 한 벌'], [14, '알림 허용 시만 토큰 · 채널 분리'], [15, '번역'], [16, '줄마다 계약 · 역검증'], [17, '프로젝트 토큰·기존 부품으로 — 디자인 가드']]) {
  if (!measured.has(n)) floor.push({ n, text, state: 'unknown', why: '설정으로는 못 잰다 — 구현 뒤 계약·화면으로' });
}
floor.sort((a, b) => a.n - b.n);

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
cfg._floor = floor;
const tpl = readFileSync(resolve(HERE, 'onboarding-preview.html'), 'utf8');
const html = tpl.replace('/*__CONFIG__*/null', JSON.stringify(cfg).replace(/</g, '\\u003c')).replace('__TITLE__', cfg.title.replace(/</g, '&lt;'));
writeFileSync(outPath, html);
const fails = floor.filter((f) => f.state === 'fail');
const unknown = floor.filter((f) => f.state === 'unknown').length;
console.log(`만듦: ${outPath} (${Math.round(Buffer.byteLength(html) / 1024)}KB) · 유형 ${cfg.types.length} · 하한선 통과 ${floor.filter((f) => f.state === 'pass').length} · 실패 ${fails.length} · 모름 ${unknown}`);
if (fails.length) {
  console.error(`하한선 실패 ${fails.length}건 — 미리보기는 만들었지만 설정을 고친다:\n- ${fails.map((f) => `${f.n}줄 ${f.text}: ${f.why}`).join('\n- ')}`);
  process.exit(1);
}
