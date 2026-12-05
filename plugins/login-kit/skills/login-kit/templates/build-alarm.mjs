#!/usr/bin/env node
/**
 * login-kit 경보 미리보기 — alarm config.json 을 받아 alarm-preview.html 에 채운 한 장짜리 HTML 을 쓴다.
 *
 *   node build-alarm.mjs <config.json> <out.html>
 *
 * 종료코드: 0 만듦(하한선 실패 0) · 1 설정이 비었거나 하한선 실패(무엇인지 적는다) · 2 사용법 오류
 *
 * 왜 설정 단계에서 재나 — 채널은 한 번 만들면 폰에서 못 바꾸고(alarm.md §3), 준비 항목의 자리를 잘못 두면
 * 가입이 늘거나 준비 안 된 폰이 출발한다. 코드를 짜기 전에 잡는다.
 * 잴 수 있는 줄(alarm.md §7 A1~A8)만 잰다. 코드에서만 보이는 것은 «모름» — floor-report.mjs 가 계약으로 판정한다.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const [, , cfgPath, outPath] = process.argv;
if (!cfgPath || !outPath) {
  console.error('사용법: node build-alarm.mjs <config.json> <out.html>');
  process.exit(2);
}
const HERE = dirname(fileURLToPath(import.meta.url));
const cfg = JSON.parse(readFileSync(cfgPath, 'utf8'));
const problems = [];
const one = (v, opts, at) => { if (!opts.includes(v)) problems.push(`${at} 는 ${opts.join(' · ')} 중 하나`); };

for (const k of ['app', 'title', 'stack']) if (!cfg[k]) problems.push(`${k} 가 비었다`);
one(cfg.stack, ['expo', 'capacitor', 'native', 'web-only'], 'stack');
for (const k of ['canvas', 'panel', 'ink', 'mute', 'line', 'accent', 'danger']) if (!cfg.palette?.[k]) problems.push(`palette.${k} 가 비었다 — 프로젝트 토큰 파일에서 옮긴다`);
if (!cfg.palette?.dark) problems.push('palette.dark 가 비었다');
const plats = cfg.platforms ?? [];
if (!plats.length) problems.push('platforms 가 비었다 — ios · android · web');
const app = cfg.stack !== 'web-only' && plats.some((p) => p !== 'web');
if (!Array.isArray(cfg.levels) || !cfg.levels.length) problems.push('levels 가 비었다 — 단계가 하나뿐이어도 적는다');
for (const l of cfg.levels ?? []) {
  if (!l.id || !l.label) problems.push('levels[].id·label 이 비었다');
  one(l.sound, ['on', 'off'], `levels.${l.id}.sound`);
  one(l.vibrate, ['off', 'short', 'long'], `levels.${l.id}.vibrate`);
  one(l.screen, ['list', 'banner', 'full'], `levels.${l.id}.screen`);
}
for (const c of cfg.channels ?? []) {
  if (!c.id || !c.name) problems.push('channels[].id·name 이 비었다');
  one(c.kind, ['alarm', 'quiet'], `channels.${c.id}.kind`);
  one(c.importance, ['max', 'high', 'default', 'low'], `channels.${c.id}.importance`);
  one(c.lockscreen, ['public', 'private', 'secret'], `channels.${c.id}.lockscreen`);
  if (typeof c.bypassDnd !== 'boolean') problems.push(`channels.${c.id}.bypassDnd 가 없다`);
}
for (const p of cfg.prep ?? []) {
  if (!p.key || !p.label) problems.push('prep[].key·label 이 비었다');
  one(p.readable, ['yes', 'android', 'no'], `prep.${p.key}.readable`);
  one(p.departure, ['block', 'once', 'no'], `prep.${p.key}.departure`);
  for (const k of ['userAction', 'onboarding', 'settings']) if (typeof p[k] !== 'boolean') problems.push(`prep.${p.key}.${k} 가 없다(true/false)`);
}
if (plats.includes('web')) one(cfg.web?.alarm, ['show', 'sound'], 'web.alarm');

const floor = [];
const put = (n, text, ok, why = '') => floor.push({ n, text, state: ok === null ? 'unknown' : ok ? 'pass' : 'fail', why });
const ch = cfg.channels ?? [];
const alarmCh = ch.filter((c) => c.kind === 'alarm');
const quietCh = ch.filter((c) => c.kind === 'quiet');
const loud = (cfg.levels ?? []).filter((l) => l.sound === 'on' || l.vibrate === 'long');
if (app) {
  if (plats.includes('android') && !ch.length) problems.push('channels 가 비었다 — 안드로이드는 채널이 소리·방해금지를 정한다');
  const why1 = [
    !alarmCh.some((c) => c.bypassDnd && c.importance === 'max') && '방해금지를 넘는 중요도 최고(max) 경보 채널이 없다',
    !quietCh.length && '조용한 안내 채널이 없다(전부 울리면 사용자가 알림을 끈다)',
    quietCh.some((c) => c.bypassDnd || c.sound) && '안내 채널이 소리를 내거나 방해금지를 넘는다',
    alarmCh.some((c) => c.lockscreen !== 'public') && '경보 채널이 잠금화면에 내용을 숨긴다',
    loud.length && !alarmCh.length && '소리 나는 단계가 있는데 경보 채널이 없다',
    plats.includes('ios') && !cfg.ios?.criticalAlert && cfg.ios?.silentNotice !== true && 'iOS 에 critical alert 가 없는데 «무음이면 못 듣는다» 안내(ios.silentNotice)가 없다',
  ].filter(Boolean);
  put('A1', '경보/안내 채널 분리 · 경보만 방해금지 · 잠금화면 공개', why1.length === 0, why1.join(' · '));
  const ids = new Set(ch.map((c) => c.id));
  const why2 = [
    ...ch.filter((c) => !/-v\d+$/.test(c.id)).map((c) => `«${c.id}» 끝에 판 번호(-v1)가 없다 — 설정을 바꾸면 ID 를 올려야 한다`),
    ...(cfg.serverChannelIds ?? []).filter((id) => !ids.has(id)).map((id) => `서버가 보내는 «${id}» 를 앱이 안 만든다 — 안드로이드가 조용히 버린다`),
    !Array.isArray(cfg.serverChannelIds) && 'serverChannelIds 가 없다 — 서버 payload 의 channelId',
  ].filter(Boolean);
  put('A2', '채널 ID 에 판 번호 · 서버 channelId ⊆ 앱 채널', why2.length === 0, why2.join(' · '));
  put('A3', '알림 소리 + 앱 사이렌·음성(무음을 넘는 길)', !!(cfg.companion?.siren && cfg.companion?.voice), cfg.companion?.siren && cfg.companion?.voice ? '' : 'companion.siren·voice 둘 다 true 여야 한다');
  const needWake = [plats.includes('ios') && 'ios', plats.includes('android') && 'android'].filter(Boolean);
  const noWake = needWake.filter((p) => cfg.wake?.[p] !== true);
  put('A4', '푸시가 잠긴 폰·뒤의 앱을 깨운다', noWake.length === 0, noWake.length ? `wake.${noWake.join('·')} 가 true 가 아니다` : '');
  const prep = cfg.prep ?? [];
  const why5 = [
    !prep.length && 'prep 이 비었다',
    ...prep.filter((p) => p.onboarding && (!p.userAction || p.test)).map((p) => `«${p.label}» — ${p.test ? '시험 단추' : '사용자가 손댈 것이 아닌 관찰값'}을 온보딩에 둠`),
    ...prep.filter((p) => p.test && !p.settings).map((p) => `«${p.label}» 시험 단추가 설정에 없다(심사 메모가 가리킬 자리)`),
    ...prep.filter((p) => !p.onboarding && !p.settings && p.departure === 'no').map((p) => `«${p.label}» 가 어디에도 안 보인다`),
  ].filter(Boolean);
  put('A5', '준비 항목 한 목록 · 온보딩은 손댈 것만 · 시험 단추는 설정', why5.length === 0, why5.join(' · '));
  // 항목이 걸리는 플랫폼(prep[].platforms · 없으면 전부) 중 기계가 못 읽는 곳이 있으면 사람 확인을 저장해야 한다
  const blind = (p) => (p.platforms ?? plats).some((x) => x !== 'web' && (p.readable === 'no' || (p.readable === 'android' && x !== 'android')));
  const why6 = prep.filter((p) => blind(p) && p.departure !== 'no' && p.humanConfirmSaved !== true).map((p) => `«${p.label}» — 기계가 못 읽는 폰이 있는데 사람 확인을 저장하지 않는다(나가면 사라진다)`);
  put('A6', '못 읽는 것은 «모름» · 사람 확인은 저장', why6.length === 0, why6.join(' · '));
  put('A7', '경보창은 최상위 · 같은 경보 한 번만', !!(cfg.overlay && cfg.dedupe), cfg.overlay && cfg.dedupe ? '' : 'overlay·dedupe 둘 다 true 여야 한다');
}
if (plats.includes('web')) {
  const w = cfg.web ?? {};
  put('A8', '웹은 사용자 동작 뒤에만 소리 · 안 쓰면 표시만', w.alarm === 'show' || (w.alarm === 'sound' && w.userGesture === true), w.alarm === 'sound' && w.userGesture !== true ? '브라우저는 사용자가 한 번 누르기 전 소리를 막는다 — web.userGesture:true(첫 누름에 소리를 깨우는 자리)' : w.alarm === 'show' ? '웹은 표시만 — 계약은 «소리·브라우저 알림을 부르지 않는다»로' : '');
}

if (problems.length) {
  console.error(`미리보기를 만들지 않았다 — ${problems.length}건:\n- ${problems.join('\n- ')}`);
  process.exit(1);
}
cfg._floor = floor;
const tpl = readFileSync(resolve(HERE, 'alarm-preview.html'), 'utf8');
const html = tpl.replace('/*__CONFIG__*/null', JSON.stringify(cfg).replace(/</g, '\\u003c')).replace('__TITLE__', cfg.title.replace(/</g, '&lt;'));
writeFileSync(outPath, html);
const fails = floor.filter((f) => f.state === 'fail');
console.log(`만듦: ${outPath} (${Math.round(Buffer.byteLength(html) / 1024)}KB) · 단계 ${cfg.levels.length} · 채널 ${ch.length} · 준비 ${(cfg.prep ?? []).length} · 하한선 통과 ${floor.length - fails.length} · 실패 ${fails.length}`);
if (fails.length) {
  console.error(`하한선 실패 ${fails.length}건 — 미리보기는 만들었지만 설정을 고친다:\n- ${fails.map((f) => `${f.n} ${f.text}: ${f.why}`).join('\n- ')}`);
  process.exit(1);
}
