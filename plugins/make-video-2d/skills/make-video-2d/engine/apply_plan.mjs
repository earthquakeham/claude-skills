// 기획 → 설정 — 기획서 HTML 에서 복사한 «영상기획 {…}» 을 project.json 으로 옮긴다. 답이 영상에 «기계적으로» 반영되게.
//
//   node apply_plan.mjs <project.json> --plan <붙여 넣은 글 또는 그 글을 담은 파일> [--video 1] [--lang Eng] [--inbox <받는 폴더>]
//   ★ 언어를 여럿 골랐으면 언어마다 project.json 한 벌(예 v1/·v1-Eng/)에 --lang 을 바꿔 부른다 — 이름 꼬리(_Kor·_Eng)가 갈린다
//
// 옮기는 것(질문 id → project.json):
//   kind → kind · mode·episodes · 주제·한 문장(편마다 한 줄) → plan.episode{n,of,topic,message,kind} · plan.answers 의 topic·message 는 그 편 것 · 이름에 «-n편» · 시리즈물은 모양 한 벌, 다른 형식은 편마다
//   channels → ratio·safe · length → target·output · voice → narration · language → lang · constraints → notices
//   music·musicMood → music · cta·contact → contact.cta · logoSource → brand.logo(받는 폴더면 흰 바탕을 투명하게)
//   photoSource → inbox 목록(장면에 넣는 것은 장면 구성 때) · aiTier → aiTier · visual[n] → code
// ★ 글(주제·한 문장·강점·말투)은 장면 글을 쓸 때 반영한다 — verify ⑨ 가 화면 글에 실제로 들어갔는지 본다.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { basename, dirname, extname, join, resolve } from 'node:path';
import { ENGINE, LICENSES, OPTIONS, stringsFor } from './lib.mjs';
import { focusOf } from './prep.mjs';

const args = process.argv.slice(2);
const arg = (k) => (args.includes(k) ? args[args.indexOf(k) + 1] : null);
const file = resolve(args[0]);
const raw = existsSync(arg('--plan') ?? '') ? readFileSync(arg('--plan'), 'utf8') : arg('--plan');
if (!raw) { console.error('쓰는 법: node apply_plan.mjs <project.json> --plan <영상기획 {…}>'); process.exit(1); }
const plan = JSON.parse(raw.slice(raw.indexOf('{')));
const a = plan.answers;
const has = (id, s) => [].concat(a[id] ?? []).some((x) => String(x).includes(s));
const p = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : { scenes: [] };
const dir = dirname(file);
const notes = [];

// 모양 코드 — 시리즈는 같은 틀(모양 한 벌) · 주제만 다르게(2026-10-18 사용자 정의). --video n 은 n번째 편
const n = Number(arg('--video') ?? 1);
// 시리즈물은 모양 한 벌을 모든 편이 쓰고, 다른 형식은 편마다 모양이 따로다(visual[n-1])
const series = plan.series ?? null, of = plan.episodes ?? plan.visual.length;
if (n > of) throw new Error(`${of}편인데 ${n}편을 달라고 했다`);
p.code = series ? plan.visual[0] : plan.visual[n - 1] ?? plan.visual[0];
// 영상 종류(2026-10-29 범용화) — 장면 뼈대(questions.json branches)의 열쇠. 참고 영상에서 따르기로 고른 항목은 Claude 가 p.reference 에 직접 적는다
if (a.kind) p.kind = [].concat(a.kind)[0];
p.codeVersion = 2;   // 2026-10-19 — 글자 재배열 뒤의 코드(옛 코드 번역 대상이 아니다)
// 템플릿 — 고른 편의 전개(장면 순서·역할·구도)를 적는다. 장면 구성(4단계)이 branches 뼈대 대신 이것을 따른다(2026-10-29)
const tplId = [].concat(plan.templates ?? [])[series ? 0 : n - 1] ?? null;
if (tplId) {
  const T = JSON.parse(readFileSync(join(ENGINE, 'templates.json'), 'utf8')).templates[tplId];
  if (!T) { console.error(`모르는 템플릿 ${tplId}`); process.exit(1); }
  p.template = { id: tplId, name: T.name, skeleton: T.skeleton, refs: T.refs.map((r) => r.url) };
  if (p.code !== T.code) notes.push(`템플릿 ${tplId} 의 모양(${T.code})에서 바꾼 항목이 있다 — 전개는 템플릿, 모양은 고른 코드(${p.code})`);
} else delete p.template;
// 주제·한 문장은 편마다 한 줄(2026-10-18 사용자 지시) — n번째 편은 n번째 줄을 쓴다
const nth = (v) => { const arr = [].concat(v ?? []); return String(arr[n - 1] ?? arr[0] ?? '').trim() || null; };
const topicN = nth(a.topic), messageN = nth(a.message);
// 강점은 세트의 셋째 칸(2026-10-19 · 0~2개 « · » 로 이음). 편마다 «그 편 칸»만 쓴다 — 비어 있으면 그 편은 주제만(다른 편 것을 끌어오지 않는다)
const emphN = String([].concat(a.emphasis ?? [])[of > 1 ? n - 1 : 0] ?? '').split(/\s*·\s*/).map((x) => x.trim()).filter(Boolean).slice(0, 2);
const episode = of > 1 ? { n, of, topic: topicN, message: messageN, kind: series ? 'series' : 'format' } : null;
if (episode && p.name && !p.name.includes(`-${n}편`)) p.name = p.name.replace(/(?=(_v\d+)?_[A-Z][a-z]{2}$)/, `-${n}편`);

// 비율 — 세로 채널이 하나라도 있으면 9:16, 가로만이면 16:9, 피드만이면 4:5
const ch = [].concat(a.channels ?? []);
const vertical = ch.some((c) => /릴스|쇼츠|틱톡/.test(c));
p.ratio = vertical ? '9:16' : ch.every((c) => /피드/.test(c)) && ch.length ? '4:5' : ch.length ? '16:9' : (p.ratio ?? '9:16');
p.safe = vertical;

// 길이·출력
// 직접 적은 길이(「40초」·「1분 20초」)가 고른 것보다 앞선다
const typedLen = ((t) => { const m = String(t ?? '').match(/(?:(\d+)\s*분)?\s*(?:(\d+)\s*초)?/); const v = m ? (+(m[1] ?? 0)) * 60 + (+(m[2] ?? 0)) : 0; return v || null; })(a.length_text);
const target = typedLen ?? { '10초 이하': 10, '15초 안팎': 15, '30초 안팎': 30, '45초 안팎': 45, '60초 안팎': 60 }[a.length];
if (a.length === '영상 말고 그림') p.output = 'still'; else if (target) p.target = target;

// 목소리·언어
p.narration = has('voice', 'AI 내레이션');
// 언어는 여럿 고를 수 있다(2026-10-19 사용자 지시) — 언어마다 한 벌. --lang <코드> 로 그 벌을 고르고, 없으면 첫 언어.
//   코드는 파일 이름 꼬리이자 strings.json 의 키다(Kor·Eng·Jpn·Chn — 없는 키는 엔진 글만 영어로 나간다)
const LANG = { '한국어': 'Kor', '영어': 'Eng', '일본어': 'Jpn', '중국어(간체)': 'Chn', '한국어 + 영어 자막': 'Kor' };
const TYPED = { 베트남어: 'Vie', 태국어: 'Tha', 스페인어: 'Spa', 프랑스어: 'Fre', 독일어: 'Ger', 인도네시아어: 'Ind', 러시아어: 'Rus', 중국어: 'Chn', 번체: 'Cht' };
const typedLangs = String(a.language_text ?? '').split(/[,·\s]+/).filter(Boolean).map((w) => TYPED[w] ?? (/^[A-Z][a-z]{2}$/.test(w) ? w : (notes.push(`모르는 언어 「${w}」 — 세 글자 코드(예: Vie)로 적어 달라고 한다 · 이 언어는 빼고 옮겼다`), null))).filter(Boolean);
const langs = [...new Set([...[].concat(a.language ?? []).map((l) => LANG[l]).filter(Boolean), ...typedLangs])];
if (!langs.length) langs.push('Kor');
const wantLang = arg('--lang');
if (wantLang && !langs.includes(wantLang)) throw new Error(`--lang ${wantLang} 은(는) 고른 언어(${langs.join('·')})에 없다`);
p.lang = wantLang ?? langs[0];
p.languages = langs;
if (p.name) p.name = p.name.replace(/_[A-Z][a-z]{2}$/, `_${p.lang}`);   // 이름 꼬리를 그 벌의 언어로
if (langs.length > 1) notes.push(`언어 ${langs.length}벌(${langs.join('·')}) — 지금은 ${p.lang} 벌 · 나머지는 언어마다 project.json 을 따로 두고 --lang 으로 옮긴다 · 화면 글은 그 언어로 쓴다`);

// 지킬 것 → 고지(끌 수 없다)
p.notices ??= [];
// 같은 뜻의 고지가 이미 있으면 더하지 않는다(시뮬레이션·예시 고지가 두 줄로 겹쳐 뜬 것 — 2026-10-17 실측)
const addNotice = (text, scenes, key) => { if (!p.notices.some((x) => x.text === text || (key && key.test(x.text)))) p.notices.push({ text, scenes }); };
// 시뮬·예시 고지 — 일반 선택지든 프로젝트 후보든 «뜻»으로 찾는다. 후보에 「원문」이 있으면 그 원문을 그대로 쓴다(의역 금지 고지)
const simC = [].concat(a.constraints ?? []).find((x) => /고지/.test(x) && /시뮬레이션|예시/.test(x));
const simQuote = simC?.match(/「([^」]+)」/)?.[1];
if (simC) addNotice(simQuote ? `※ ${simQuote}` : stringsFor(p.lang).simNotice, ['compare', 'grid', 'image', 'split'], /시뮬레이션|예시|Simulated|sample/i);
p.rules = { noHype: has('constraints', '과장'), noPrice: has('constraints', '가격'), noRealFace: has('constraints', '얼굴'),
  // 자막 양 → 장면 하나의 화면 글 한도(공백 빼고 · 끝화면 제외 · verify ⑨ 「자막 양」)
  sceneTextMax: has('subtitleDensity', '조금 자세히') ? 64 : has('subtitleDensity', '핵심만') ? 32 : null };

// 음악 — 분위기 → 엔진 곡
const MOOD = { '밝고 경쾌': 'music-happy-times.m4a', '세련·도시적': 'music-cat-walk.m4a', '차분·우아': 'music-just-keep-walking.m4a', '신나는': 'music-funkee-monkeee.m4a', '따뜻한 어쿠스틱': 'music-summer-fun.m4a' };
if (has('music', '음악 없음')) p.music = false;
else if (has('music', '무료 곡')) p.music = { file: MOOD[a.musicMood] ?? 'music-happy-times.m4a', start: 0 };
else if (has('music', 'AI 배경음')) p.music = { ai: { prompt: `${a.musicMood_text || a.musicMood || '밝고 경쾌'} 분위기의 가사 없는 배경음악, ${target ?? 30}초` } };
else if (has('music', '음악 폴더')) notes.push('음악: 음악 폴더(~/Music/make-video-2d/licenses.json)에서 분위기에 맞는 곡을 고른다');
else if (has('music', '내 음악 파일')) notes.push('음악: 받는 폴더의 음악 파일 + 라이선스를 music.license 에 적는다(없으면 검사 실패)');

// AI 등급
const TIER = { '최고 가성비(기본)': 'value', '최저 비용': 'cheap', '최고 품질': 'quality' }[a.aiTier];
if (TIER) p.aiTier = { image: TIER, video: TIER, voice: TIER, music: TIER, avatar: TIER };

// 행동 유도 → 끝화면 단추
p.contact ??= {};
// 행동 유도는 여럿 고를 수 있다(2026-10-18) — 첫째가 끝화면 단추, QR 을 고르면 QR 끝화면(H5)
const ctas = [].concat(a.cta ?? []).filter((x) => x !== '행동 유도 없음');
const icon = { 'DM 보내기': 'dm', '전화하기': 'phone', '방문하기': 'pin', '링크·예약하기(QR)': 'web', '팔로우·저장': 'heart' }[ctas[0]];
const CTA = icon && [icon, stringsFor(p.lang).cta[icon]];
if (CTA && !p.contact.cta) p.contact.cta = { icon: CTA[0], text: CTA[1] };
// 직접 적은 단추 글이 있으면 그 글이 끝화면 단추가 된다(2026-10-18 사용자 지시 「항목에서 직접 입력」)
if (String(a.cta_text ?? '').trim() && p.lang !== 'Kor') notes.push(`직접 적은 단추 글 「${a.cta_text.trim()}」 은 한국어 — ${p.lang} 벌에는 그 언어로 번역해 contact.cta.text(QR 이면 contact.qr.head)에 적는다 · 지금은 엔진 기본 글`);
if (String(a.cta_text ?? '').trim() && p.lang === 'Kor') { p.contact.cta = { icon: CTA?.[0] ?? 'web', text: a.cta_text.trim() };
  // QR 끝화면은 단추 대신 머리글이 그 말을 한다 — 안 하면 적은 글이 화면에 안 뜬다(2026-10-18 실측)
  p.contact.qr = { ...(p.contact.qr ?? {}), head: a.cta_text.trim() }; }
// 끝화면에 넣을 연락·장소 → 연락처 줄(한 줄에 하나) · 주소처럼 생긴 줄은 링크(QR 이 가리키는 곳)로도(2026-10-19 — 그전엔 이 답을 아무도 읽지 않았다)
const contactLines = String(a.contact ?? '').split(/\n+/).map((x) => x.trim()).filter(Boolean);
if (contactLines.length) { p.contact.lines = contactLines;
  const url = contactLines.find((x) => /^(https?:\/\/)?[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(x));
  if (url && !p.contact.link) p.contact.link = /^https?:/.test(url) ? url : `https://${url}`; }
if (ctas.includes('링크·예약하기(QR)') && !/qr/.test(OPTIONS.L.options[(p.code.match(/L\d+/) ?? [])[0]]?.ending ?? '')) notes.push('행동 유도가 QR 인데 끝화면에 QR 이 없다(L5·L6·L7) — 모양 코드를 확인한다');

// 받는 폴더 — 로고·사진·음악
const inbox = arg('--inbox');
const media = inbox && existsSync(inbox) ? readdirSync(inbox).filter((f) => !f.startsWith('.')).map((f) => join(inbox, f)) : [];
// 기획서에서 고른 역할(_roles.json) — 로고·사진·영상·음악·쓰지 않음. 없으면 이름·종류로 짐작한다
const rolesF = inbox ? join(inbox, '_roles.json') : null;
const roles = rolesF && existsSync(rolesF) ? JSON.parse(readFileSync(rolesF, 'utf8')) : {};
const roleOf = (f) => roles[basename(f)] ?? (/logo|로고/i.test(basename(f)) ? '로고' : null);
const usable = media.filter((f) => !basename(f).startsWith('_') && roleOf(f) !== '쓰지 않음');
const imgs = usable.filter((f) => /\.(png|jpe?g|webp|heic|gif)$/i.test(f)), clips = usable.filter((f) => /\.(mp4|mov|m4v)$/i.test(f)), sounds = usable.filter((f) => /\.(mp3|m4a|wav|aac)$/i.test(f));
// 로고 칸에 파일 경로를 적었으면 그 파일을 받는 폴더 그림처럼 쓴다
const typedLogo = String(a.logoSource_text ?? '').trim().replace(/^['"]|['"]$/g, '');
if (typedLogo && existsSync(typedLogo)) { imgs.unshift(typedLogo); roles[basename(typedLogo)] = '로고'; a.logoSource = '내 로고 파일'; }
else if (typedLogo) notes.push('로고 경로가 없다: ' + typedLogo);
if (has('logoSource', '로고 없이')) { p.brand = { ...p.brand, logo: null, logoMono: null }; }
else if (has('logoSource', '내 로고')) {
  const logos = imgs.filter((f) => roleOf(f) === '로고');
  const lf = logos.find((f) => !/mono/i.test(basename(f))) ?? logos[0] ?? imgs.find((f) => /logo|로고/i.test(basename(f)) && !/mono/i.test(basename(f))) ?? imgs[0];   // 모노그램 파일은 prep_logo 가 옆에서 찾는다
  if (!lf) throw new Error('「내 로고 파일」인데 받는 폴더에 그림이 없다: ' + inbox);
  // 흰 바탕을 투명하게(무료) — 이미 투명하면 그대로
  const out = join(dir, 'brand'); mkdirSync(out, { recursive: true });
  try { execFileSync('python3', [join(ENGINE, 'tools/prep_logo.py'), lf, out], { stdio: 'pipe' }); p.brand = { ...p.brand, logo: join(out, 'logo.png'), logoMono: join(out, 'logo-mono.png') }; }
  catch { p.brand = { ...p.brand, logo: lf, logoMono: lf }; notes.push('로고 투명 처리를 못 해 원본을 그대로 쓴다'); }
}
if (has('photoSource', '내 사진')) {
  p.inboxMedia = [...imgs.filter((f) => roleOf(f) !== '로고'), ...clips].map((f) => {
    const isClip = /\.(mp4|mov|m4v)$/i.test(f);
    let focus = null; if (!isClip) try { focus = focusOf(f); } catch {}
    return { file: f, kind: isClip ? 'clip' : 'image', focus: focus && { x: +focus.x.toFixed(3), y: +focus.y.toFixed(3), by: focus.by } };
  });
  if (!p.inboxMedia.length) notes.push('「내 사진·영상」인데 받는 폴더가 비었다');
}
if (has('music', '내 음악') && sounds[0]) p.music = { file: sounds[0], start: 0, license: p.music?.license };

// 그 밖에 직접 적은 답 — 장면 글·구성에서 반영한다(목적·채널·말투·사진·언어·덧붙임)
for (const k of ['channels', 'purpose', 'tone', 'photoSource', 'music', 'language', 'extras']) if (String(a[k + '_text'] ?? '').trim()) notes.push(`직접 적은 답 — ${k}: ${a[k + '_text'].trim()}`);

if (episode?.kind === 'series') notes.push(`시리즈 ${n}/${of}편 — 주제 「${episode.topic}」 로 장면 글을 쓴다(모양·음악·끝화면은 1편과 같게)`);
if (episode?.kind === 'format') notes.push(`다른 형식 ${n}/${of}편 — 모양 ${p.code}`);

// 목적 — 첫째 = 주 목적(끝화면을 정한다 · verify ⑨ 「주 목적 ↔ 끝화면」) · 나머지 = 보조(장면 글에서 Claude 판단 · 검사 없음)
const purposes = [...[].concat(a.purpose ?? []), ...String(a.purpose_text ?? '').split(/[,·\n]/).map((x) => x.trim()).filter(Boolean)];
if (purposes.length > 2) notes.push(`목적 ${purposes.length}개 — 한 편 = 말 하나라 주 목적 「${purposes[0]}」 위주로 쓰고 나머지는 스치듯`);
p.plan = { ...plan, answers: { ...a, topic: topicN, message: messageN, emphasis: emphN, emphasis_text: undefined }, purpose: purposes.length ? { main: purposes[0], others: purposes.slice(1) } : null, video: n, episode, appliedAt: new Date().toISOString(), scenesConfirmed: p.plan?.scenesConfirmed ?? false };
writeFileSync(file, JSON.stringify(p, null, 1));
console.log(`→ ${file}\n  code ${p.code} · ratio ${p.ratio} · 목표 ${p.target ?? '-'}초 · 내레이션 ${p.narration ? '켬' : '끔'} · 음악 ${p.music === false ? '없음' : p.music?.file ? basename(p.music.file) : p.music?.ai ? 'AI' : '?'} · 고지 ${p.notices.length} · 받는 폴더 그림 ${imgs.length}·영상 ${clips.length}·소리 ${sounds.length}`);
for (const x of notes) console.log('  ⚠', x);
