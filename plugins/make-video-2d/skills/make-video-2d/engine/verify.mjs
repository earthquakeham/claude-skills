// make-video-2d 검증 — 구운 결과가 약속을 지키는가. 사람이 보기 전에 기계가 먼저 본다.
//
// 쓰는 법:  node verify.mjs <out/이름.manifest.json> [--refs research.json]
// 종료코드:  0 통과 · 1 실패 · 3 모름(검사하지 못한 항목이 있다 — 통과가 아니다)
//
// 보는 것:
//   ① 파일   — 있고, 크기·해상도가 설정과 같은가 / 영상이면 길이가 시간표와 같은가(±0.3초)
//   ② 소리   — 영상이면 음량이 쇼츠 권장(-14 LUFS) 근처인가(-16 ~ -12) · 소리 트랙이 있는가
//   ②-1 테두리·다른 앱 흔적 — 가장자리 검은 띠, 결과·실사 원본 메타데이터의 편집·SNS 앱 이름(인스타가 덜 보이게 하는 릴스, 2026-11-17)
//   ③ 고지   — project.json 에 적힌 고지가 전부 화면에 올라갔는가(구간이 비지 않았나)
//   ④ 음원   — 배경음악에 라이선스가 적혀 있는가(없으면 실패 — 「써도 되나」에 아무도 답할 수 없다)
//   ⑧ 과금   — AI 를 썼으면 승인 기록이 있고 쓴 돈이 상한 안인가
//   ⑥ 음원 보관 — 쓴 곡이 맥 음악 폴더(~/Music/make-video-2d)에 라이선스와 함께 남았는가
//   ⑤ 모방   — 화면 글이 조사한 참고 사례의 문장을 베끼지 않았나(글자 5-gram 겹침).
//              참고 목록이 없으면 «모름» — 조사 단계를 건너뛰었다는 뜻이다.
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { resolve, dirname, basename, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { cover, lint as lintRules, TABLE } from './tools/base_rules.mjs';
import { OPTIONS } from './lib.mjs';
import { colorBorder, burnedLogo } from './frame_checks.mjs';

const args = process.argv.slice(2);
const m = JSON.parse(readFileSync(resolve(args[0]), 'utf8'));
const refsFile = args.includes('--refs') ? args[args.indexOf('--refs') + 1] : null;
const results = [];
const put = (name, state, note) => results.push({ name, state, note });   // state: pass · fail · skip

const has = (bin) => { try { execFileSync('which', [bin], { stdio: 'ignore' }); return true; } catch { return false; } };
const ff = has('ffprobe') && has('ffmpeg');

// ① 파일
for (const f of m.files) {
  if (!existsSync(f)) { put(`파일 ${f}`, 'fail', '없다'); continue; }
  if (!ff) { put(`파일 ${f}`, 'skip', 'ffprobe 없음'); continue; }
  const [w, h] = execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f]).toString().trim().split(',').map(Number);
  put(`해상도 ${f.split('/').pop()}`, w === m.width && h === m.height ? 'pass' : 'fail', `${w}×${h} (설정 ${m.width}×${m.height})`);
  if (m.output === 'video') {
    const d = Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]).toString());
    put('길이', Math.abs(d - m.total) <= 0.3 ? 'pass' : 'fail', `${d.toFixed(2)}s (시간표 ${m.total.toFixed(2)}s)`);
    const a = execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', f]).toString().trim();
    put('소리 트랙', a ? 'pass' : 'fail', a || '없다');
    // ② 음량
    // ebur128 은 결과를 stderr 로 낸다 — 요약 블록의 마지막 «I:» 가 전체 음량이다
    const all = execFileSync('sh', ['-c', 'ffmpeg -hide_banner -nostats -i "$0" -af ebur128 -f null - 2>&1 | tail -12', f]).toString();
    const I = Number((all.match(/I:\s+(-?[\d.]+) LUFS(?![\s\S]*I:)/) ?? [])[1]);
    if (Number.isNaN(I)) put('음량', 'skip', '측정값을 못 읽었다');
    else put('음량', I >= -16 && I <= -12 ? 'pass' : 'fail', `${I} LUFS (기준 -16~-12)`);
    // 검은 화면·멈춘 화면(2026-11-09) — 0.5초 넘는 검은 화면, 움직이는 영상 장면(clip·video) 안에서 1.5초 넘게 멈춘 화면은 실패
    try {
      const log = execFileSync('sh', ['-c', 'ffmpeg -hide_banner -nostats -i "$0" -vf "blackdetect=d=0.5:pix_th=0.10,freezedetect=n=0.003:d=1.5" -an -f null - 2>&1 | grep -E "black_start|freeze_start|freeze_end|black_end" || true', f]).toString();
      const blacks = [...log.matchAll(/black_start:([\d.]+) black_end:([\d.]+)/g)].map((x) => [+x[1], +x[2]]).filter(([a, b]) => !(a >= m.total - 1.2));   // 끝 페이드아웃은 뺀다
      const fs = [...log.matchAll(/freeze_start: ([\d.]+)/g)].map((x) => +x[1]), fe = [...log.matchAll(/freeze_end: ([\d.]+)/g)].map((x) => +x[1]);
      const moving = (m.timeline ?? []).filter((t) => /^(clip|video)$/.test(t.type));
      const freezes = fs.map((a, k) => [a, fe[k] ?? m.total]).filter(([a, b]) => moving.some((t) => Math.min(b, t.start + t.dur) - Math.max(a, t.start) >= 1.5));
      put('검은 화면', blacks.length ? 'fail' : 'pass', blacks.length ? blacks.map(([a, b]) => `${a.toFixed(1)}~${b.toFixed(1)}s`).join(' · ') : '0.5초 넘는 검은 화면 없음');
      put('멈춘 화면', freezes.length ? 'fail' : 'pass', freezes.length ? freezes.map(([a, b]) => `${a.toFixed(1)}~${b.toFixed(1)}s`).join(' · ') + ' — 영상 장면이 멈춤' : '영상 장면 안 1.5초 넘는 정지 없음');
    } catch (e) { put('검은·멈춘 화면', 'skip', `ffmpeg 검사 실패: ${String(e).slice(0, 80)}`); }
    // 테두리(2026-11-17, 기준 문서 p-261116-01: 인스타는 테두리 있는 릴스를 덜 보인다) — 실사·영상 장면(clip·video) 구간만 잰다.
    // 디자인 장면의 단색 바탕은 테두리가 아니다(완성본 63개 전수에서 31개 오탐, 2026-11-17). 장면마다 검은·흰 띠(색 뒤집어 같은 방법)가 2% 넘으면 실패
    // 검은·흰 띠는 cropdetect, 그 밖의 색 띠는 frame_checks.colorBorder(양쪽 같은 두께·같은 색이 장면 내내)로 잰다(2026-11-17 규칙 실행)
    try {
      const mv = (m.timeline ?? []).filter((t) => /^(clip|video)$/.test(t.type) && !t.design && t.dur >= 0.8)   // design — 코드로 그린 자산 영상(원리 그래픽)은 실사가 아니다(2026-12-05 사용자 선택카드);
      const det = (t, pre) => execFileSync('sh', ['-c', `ffmpeg -hide_banner -nostats -ss ${t.start + 0.2} -t ${Math.max(0.4, t.dur - 0.4)} -i "$0" -vf "fps=2,${pre}cropdetect=limit=24:round=2:reset=0" -an -f null - 2>&1 | grep -o "crop=[0-9:]*" | tail -1 || true`, f]).toString().trim();
      // 진짜 띠는 위·아래(또는 왼·오른쪽) 양쪽에 비슷한 두께로 생긴다 — 한쪽만 어두운 장면(어두운 옷·그늘)은 띠가 아니다(ExampleB 4편 오탐, 2026-11-17)
      const lost = (c) => { const [cw, ch, x, y] = (c.match(/crop=(\d+):(\d+):(\d+):(\d+)/) ?? []).slice(1).map(Number); if (!cw) return null;
        const pair = (a, b, n) => (a / n > 0.01 && b / n > 0.01 && Math.abs(a - b) / n < 0.01 ? (a + b) / n : 0);
        return Math.max(pair(y, h - ch - y, h), pair(x, w - cw - x, w)); };
      const bad = mv.map((t) => ({ t, l: Math.max(lost(det(t, '')) ?? 0, lost(det(t, 'negate,')) ?? 0, colorBorder(f, t.start, t.dur)) })).filter((x) => x.l > 0.02);
      if (!m.timeline) put('테두리', 'skip', '장면 기록이 없다(옛 렌더) — 실사 구간을 모른다');
      else put('테두리', bad.length ? 'fail' : 'pass', bad.length ? bad.map((x) => `${x.t.id ?? x.t.type} ${x.t.start}s 띠 ${(x.l * 100).toFixed(0)}%`).join(' · ') + ' — 실사를 화면에 꽉 채운다(fit cover·reframe, p-261116-01)' : `실사·영상 장면 ${mv.length}개에 테두리 띠 없음`);
    } catch (e) { put('테두리', 'skip', `ffmpeg 검사 실패: ${String(e).slice(0, 80)}`); }
  }
}

// 다른 앱 흔적(2026-11-17, p-261116-01: 다른 앱 워터마크가 든 릴스는 덜 보인다) — 결과와 실사 원본의 메타데이터에 편집·SNS 앱 이름이 있으면 실패
// 화면에 그려진 로고는 실사 원본(timeline orig)만 본다 — 결과에는 우리 엔진의 로고가 있어 픽셀로 구분하지 못한다(2026-11-17 규칙 실행)
if (ff && m.output === 'video') {
  const APPS = /capcut|tiktok|douyin|inshot|kinemaster|vllo|剪映/i;
  const srcs = [...new Set([...m.files, ...(m.timeline ?? []).map((t) => t.orig).filter(Boolean)])].filter(existsSync);
  const hits = srcs.flatMap((f) => { try { const tg = execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format_tags:stream_tags', '-of', 'default=nw=1', f]).toString(); const x = tg.match(APPS); return x ? [`${f.split('/').pop()}: ${x[0]}`] : []; } catch { return []; } });
  const origs = [...new Set((m.timeline ?? []).filter((t) => /^(clip|video)$/.test(t.type)).map((t) => t.orig).filter(Boolean))].filter(existsSync);
  // 화면 녹화의 고정 메뉴도 «움직이는 칸 안 멈춘 무늬»라 구분하지 못한다(원본 58개 중 6개가 모두 화면 녹화, 2026-11-17) — 막지 않고 모름으로 올린다
  const logos = origs.flatMap((o) => { try { const L = burnedLogo(o); return L?.length ? [`${o.split('/').pop()}: ${L.join(', ')}`] : []; } catch { return []; } });
  put('그린 로고', logos.length ? 'skip' : 'pass', logos.length ? logos.slice(0, 3).join(' / ') + ' — 모서리에 멈춘 무늬, 다른 앱 워터마크인지 눈으로 본다(p-261116-01)' : `실사 원본 ${origs.length}개 모서리에 멈춘 무늬 없음`);
  put('다른 앱 흔적', hits.length ? 'fail' : 'pass', hits.length ? hits.slice(0, 3).join(' / ') + ' — 그 앱의 워터마크·끝화면이 들었는지 보고 원본을 바꾼다(p-261116-01)' : `결과·원본 ${srcs.length}개 메타데이터에 편집·SNS 앱 이름 없음`);
}

// ③ 고지
const shown = new Map((m.notices ?? []).map((n) => [n.text, n]));
for (const t of m.requiredNotices ?? []) {
  const n = shown.get(t);
  put(`고지 「${t.slice(0, 18)}…」`, n && n.to > n.from ? 'pass' : 'fail', n ? (n.runs ?? [[n.from, n.to]]).map(([a, b]) => `${a.toFixed(1)}~${b.toFixed(1)}s`).join(' · ') : '화면에 없다');
}

// ④ 음원 라이선스
if (m.output === 'video') {
  // 효과음 라이선스(2026-11-08 표준 v2): 장면 sfx 마다 license 가 있어야 한다
  const sfxRows = m.sfx ?? [];
  if (sfxRows.length) { const bad = sfxRows.filter((x) => !x.license); put('효과음 라이선스', bad.length ? 'fail' : 'pass', bad.length ? `${bad.map((x) => x.file).join(', ')} 에 라이선스가 없다` : `${sfxRows.length}개 전부 라이선스 있음`); }
  if (m.music === null) put('음원 라이선스', 'pass', '배경음악 없음');
  else put('음원 라이선스', m.music?.license ? 'pass' : 'fail', m.music?.license ? `${m.music.title ?? m.music.file} — ${m.music.license}` : `${m.music?.file} 에 라이선스가 안 적혀 있다(project.json music.license)`);
  // ⑥ 음원 보관
  if (m.music) put('음원 보관', m.music.saved && existsSync(m.music.saved) ? 'pass' : 'fail', m.music.saved ?? '음악 폴더에 남지 않았다(라이선스 없음 또는 복사 실패 — 렌더 로그를 본다)');
}

// ⑤ 모방 — 글자 5-gram 겹침
const refs = refsFile ? JSON.parse(readFileSync(refsFile, 'utf8')) : m.references;
if (!refs?.length) put('문장 모방', 'skip', '참고 사례 목록이 없다 — 조사 단계의 references 를 project.json 에 남긴다');
else {
  const grams = (s) => { const t = String(s).replace(/\s/g, ''); const g = new Set(); for (let i = 0; i + 5 <= t.length; i++) g.add(t.slice(i, i + 5)); return g; };
  const mine = grams(m.text);
  let worst = { r: 0, src: '' };
  for (const ref of refs) {
    const g = grams(ref.text ?? ''); if (!g.size || !mine.size) continue;
    let hit = 0; for (const x of mine) if (g.has(x)) hit++;
    const r = hit / mine.size;
    if (r > worst.r) worst = { r, src: ref.source ?? ref.url ?? '?' };
  }
  put('문장 모방', worst.r < 0.15 ? 'pass' : 'fail', `가장 많이 겹친 사례 ${(worst.r * 100).toFixed(0)}% (${worst.src}) · 기준 15% 미만`);
}

// ⑧ 과금 — AI 를 썼으면 승인 기록이 있고, 쓴 돈이 상한 안인가(고지는 ③ 이 이미 본다 — AI 고지는 requiredNotices 에 저절로 든다)
if (m.ai) {
  // 💳 과금 보고는 필수다(2026-10-17 사용자 지시) — 장부가 비면 보고할 수 없으니 실패
  put('과금 보고', m.ai.items + m.ai.failed > 0 && m.ai.estimateKrw != null ? 'pass' : 'fail', m.ai.items + m.ai.failed > 0 && m.ai.estimateKrw != null ? `예상 ${m.ai.estimateKrw?.toLocaleString() ?? '?'}원 · 실제 ${m.ai.totalKrw.toLocaleString()}원` : m.ai.estimateKrw == null ? '예상 과금이 기록되지 않았다 — ai.mjs run 으로 승인 기록을 다시 쓴다' : 'AI 결과가 쓰였는데 장부(ai/ledger.json)가 비었다 — 쓴 돈을 보고할 수 없다');
  if (!m.ai.approved) put('과금 승인', 'fail', 'AI 결과가 쓰였는데 승인 기록(ai/approved.json)이 없다');
  else put('과금 상한', m.ai.budgetKrw == null || m.ai.totalKrw <= m.ai.budgetKrw ? 'pass' : 'fail', `쓴 돈 ${m.ai.totalKrw.toLocaleString()}원 / 상한 ${m.ai.budgetKrw?.toLocaleString() ?? '?'}원 · 생성 ${m.ai.items}건 · 실패 ${m.ai.failed}건`);
}

// ⑩ 배치 — 글이 화면 밖으로 나가거나 작은 로고·고지와 겹치지 않았나(render 가 장면마다 잰 값)
if (m.layout) put('배치', m.layout.length ? 'fail' : 'pass', m.layout.length ? m.layout.slice(0, 4).join(' / ') + (m.layout.length > 4 ? ` 외 ${m.layout.length - 4}` : '') : '모든 장면의 글이 화면 안 · 겹침 없음');
else put('배치', 'skip', '배치 검사 기록이 없다(옛 렌더)');

// ⑪ 안전 여백 — safeMargins 를 켠 프로젝트는 위 12%·아래 18% 안의 글이 ⑩ 배치에서 이미 실패다. 꺼진 옛 프로젝트는 경고 수만 적는다(통과 · 2026-11-08)
// 가독성(2026-11-09) — render 가 잰 대비·글자 크기·얼굴 가림. 옛 매니페스트(측정 없음)는 모름
if (m.legibility) put('가독성', m.legibility.length ? 'fail' : (m.legibilityUnknown ?? []).length ? 'skip' : 'pass', m.legibility.length ? m.legibility.slice(0, 4).join(' / ') + (m.legibility.length > 4 ? ` 외 ${m.legibility.length - 4}` : '') : (m.legibilityUnknown ?? []).length ? m.legibilityUnknown.slice(0, 3).join(' / ') : '모든 글이 배경 대비·크기 기준 통과, 얼굴 안 가림');
else put('가독성', 'skip', '측정 기록 없음(가독성 검사 전에 구운 결과) — 다시 굽는다');
if (m.safeMargins) { const v = (m.layout ?? []).filter((x) => /안전 여백/.test(x)); put('안전 여백(엄격)', v.length ? 'fail' : 'pass', v.length ? v.slice(0, 3).join(' / ') : '위 16%·아래 18%(82% 아래) 안에 글 없음'); }
else if (Array.isArray(m.safeHints)) put('안전 여백', 'pass', m.safeHints.length ? `경고 ${m.safeHints.length}건(safeMargins 미설정 — 옛 프로젝트는 실패로 세지 않는다): ${m.safeHints[0]}` : '위 16%·아래 18%(82% 아래) 안에 글 없음');

// ⑨ 기획 반영 — 기획서의 답이 영상에 실제로 들어갔나(2026-10-17 사용자 지시 「그 내용이 영상에 반영되어야 한다」)
if (m.plan) {
  // 낱말 비교는 글자·숫자만 남기고 한다 — 열쇠말은 「·」 같은 기호를 떼는데 화면 글은 그대로라 「리터치·문자」를 못 찾았다(2026-10-18 실측)
  const A = m.plan.answers ?? {}, txt = String(m.text ?? '').replace(/\s/g, ''), txtN = txt.replace(/[^가-힣A-Za-z0-9]/g, '');
  const sel = (id) => [].concat(A[id] ?? []);
  const unconfirmed = Object.entries(m.plan.status ?? {}).filter(([, v]) => !v).length;
  put('기획 확인', m.plan.scenesConfirmed ? 'pass' : 'fail', m.plan.scenesConfirmed ? `확인 전 선택 질문 ${unconfirmed}개(필수는 모두 확인)` : '장면 구성표 확인 전');
  // 비율 ↔ 채널
  const vertical = sel('channels').some((c) => /릴스|쇼츠|틱톡/.test(c));
  if (sel('channels').length) put('반영 · 채널 비율', (vertical ? m.height > m.width : m.width >= m.height) ? 'pass' : 'fail', `${m.width}×${m.height} (채널 ${sel('channels').join(', ')})`);
  // 길이
  if (m.target && m.total) put('반영 · 길이', Math.abs(m.total - m.target) / m.target <= 0.35 ? 'pass' : 'fail', `${m.total.toFixed(1)}초 (목표 ${m.target}초 ±35%)`);
  // 화면 글 언어 — 이 벌의 언어로 실제로 쓰였나(2026-10-19 언어 복수 선택). 글자 종류를 센다 — 고유명사(로고·주소)의 로마자는 섞여도 된다
  const L = m.lang ?? 'Kor', T0 = String(m.text ?? '');
  const cnt = (re) => (T0.match(re) ?? []).length, hanN = cnt(/[가-힣]/g), kanaN = cnt(/[\u3040-\u30ff]/g), cjkN = cnt(/[\u4e00-\u9fff]/g), latN = cnt(/[A-Za-z]/g);
  const allN = hanN + kanaN + cjkN + latN, share = (n) => (allN ? n / allN : 0), pct = (n) => `${(share(n) * 100).toFixed(0)}%`;
  const mix = `한글 ${pct(hanN)} · 가나 ${pct(kanaN)} · 한자 ${pct(cjkN)} · 로마자 ${pct(latN)}`;
  const bilingual = sel('language').includes('한국어 + 영어 자막');
  const langOk = !allN ? null : L === 'Kor' ? (bilingual ? hanN > 0 && latN > 0 : share(hanN) >= 0.5) : L === 'Eng' ? share(latN) >= 0.9 : L === 'Jpn' ? kanaN > 0 && share(hanN) <= 0.05
    : L === 'Chn' || L === 'Cht' ? cjkN > 0 && !kanaN && share(hanN) <= 0.05 : share(hanN) <= 0.05 ? true : false;
  put(`반영 · 화면 글 언어(${L}${bilingual && L === 'Kor' ? '+Eng' : ''})`, langOk == null ? 'skip' : langOk ? 'pass' : 'fail', allN ? mix : '화면 글이 없다 — 사람이 본다');
  if (m.languages?.length) put('반영 · 언어 벌', m.languages.includes(L) ? 'pass' : 'fail', `이 벌 ${L} · 고른 언어 ${m.languages.join('·')}`);
  // ★ 번역판(한국어가 아닌 벌)에는 기획의 한국어 글(한 문장·강점·주제)이 그대로 있을 수 없다 — 기계가 못 견주므로 «모름»으로 둔다(통과로 세지 않는다)
  const korText = L === 'Kor';
  if (!korText && (A.message || sel('emphasis').length || m.plan.episode?.topic)) put('반영 · 한 문장·강점·주제', 'skip', `${L} 벌 — 기획 글은 한국어라 화면 글과 견줄 수 없다 · 번역이 뜻을 지켰는지 사람이 본다`);
  // 한 문장 — 글자 5-gram 의 60% 이상이 화면 글에
  const g5 = (s) => { const t = String(s).replace(/\s/g, ''); const g = []; for (let i = 0; i + 5 <= t.length; i++) g.push(t.slice(i, i + 5)); return g.length ? g : [t]; };
  if (korText && A.message) { const g = g5(A.message); const hit = g.filter((x) => txt.includes(x)).length / g.length; put('반영 · 한 문장', hit >= 0.6 ? 'pass' : 'fail', `「${A.message}」 — 화면 글에 ${(hit * 100).toFixed(0)}%`); }
  // 강점 — 고른 것마다 가장 긴 낱말이 화면에
  const emph = [...sel('emphasis'), ...String(A.emphasis_text ?? '').split(/[,·\n]/)].map((x) => x.trim()).filter(Boolean);
  // 조사·꼬리를 떼고 찾는다(「비대칭까지」→「비대칭」) — 화면 글은 같은 뜻을 다른 꼬리로 쓴다
  const stem = (w) => w.replace(/[^가-힣A-Za-z0-9]/g, '').replace(/(까지|부터|에서|으로|로|은|는|이|가|을|를|도|의|과|와|만|에)$/, '');
  if (korText && !emph.length && m.plan.episode) put(`반영 · ${m.plan.episode.n}/${m.plan.episode.of}편 강점`, 'pass', '이 편 세트에 강점이 없다 — 주제만(기획대로)');
  for (const e of korText ? emph : []) { const key = stem(e.split(/\s+/).sort((a, b) => b.length - a.length)[0]); put(`반영 · 강점 「${e.slice(0, 14)}」`, key && txtN.includes(key) ? 'pass' : 'fail', `「${key}」 이(가) 화면 글에 ${key && txtN.includes(key) ? '있다' : '없다'}`); }
  // 편 주제 — 이 편의 주제 낱말이 화면에(가장 긴 낱말 두 개 중 하나)
  const ep = m.plan.episode;
  if (korText && ep?.topic) { const keys = ep.topic.split(/\s+/).map(stem).filter((w) => w.length >= 2).sort((a, b) => b.length - a.length).slice(0, 2);
    put(`반영 · ${ep.n}/${ep.of}편 주제`, keys.some((k) => txtN.includes(k)) ? 'pass' : 'fail', `「${ep.topic}」 — ${keys.map((k) => `${k} ${txtN.includes(k) ? '있음' : '없음'}`).join(' · ')}`); }
  // 말투 — 문장 끝
  // 말투 — 문장 끝(요 / 니다·다)을 센다. 문장 끝이 하나도 없으면 «모름»(통과 아님)
  const T = String(m.text ?? '');
  const yo = (T.match(/요(?=[\s.!?♡~,]|$)/g) ?? []).length, da = (T.match(/(니다|[^가-힣]다|[가-힣]다)(?=[\s.!?~,]|$)/g) ?? []).filter((x) => !/요/.test(x)).length;
  if (/존댓말|말투/.test(A.tone ?? '') || A.tone) {
    if ((m.lang ?? 'Kor') !== 'Kor') put('반영 · 말투', 'skip', `말투 검사는 한국어 문장 끝(~요·~다)만 센다 — ${m.lang} 은 사람이 본다`);
    else if (!yo && !da) put('반영 · 말투', 'skip', '문장 끝이 없다(명사형 자막뿐) — 사람이 본다');
    else if (A.tone === '친근한 존댓말(~해요)') put('반영 · 말투', yo >= da ? 'pass' : 'fail', `~요 ${yo} · ~다 ${da}`);
    else if (A.tone === '정중한 존댓말(~합니다)') put('반영 · 말투', da >= yo ? 'pass' : 'fail', `~다 ${da} · ~요 ${yo}`);
  }
  // 행동 유도
  // 행동 유도 — 여럿이면 하나하나 끝화면에 있는지 본다
  // 끝화면을 엔진 outro 가 아니라 마지막 장면으로 만든 영상(예: QR 두 개 판)은 프로젝트가 endingAs 로 종류를 알린다(2026-11-27 사용자 승인)
  const END = m.ending === 'none' && m.endingAs ? m.endingAs : m.ending;
  const lines = (m.contact?.lines ?? []).join(' ') + ' ' + (m.contact?.cta?.text ?? '') + ' ' + (m.contact?.link ?? '');
  const ok1 = (c) => c === 'DM 보내기' ? /dm|DM/.test(m.contact?.cta?.icon + lines) : c === '전화하기' ? /\d{2,4}-\d{3,4}-\d{4}/.test(lines) : c === '링크·예약하기(QR)' ? /qr/.test(END) : c === '방문하기' ? lines.trim().length > 0 : true;
  // 직접 적은 단추 글은 «화면에 뜨는 자리»에 있어야 한다 — QR 끝화면은 머리글, 그 밖은 단추
  if (String(A.cta_text ?? '').trim()) { const want = A.cta_text.trim(), seen = m.ending === 'qr' ? m.contact?.qr?.head : m.contact?.cta?.text;
    put('반영 · 단추 글(직접)', !korText ? 'skip' : seen === want ? 'pass' : 'fail', !korText ? `${L} 벌 — 「${want}」 의 번역 「${seen ?? '없음'}」 이 같은 뜻인지 사람이 본다` : `「${want}」 — 끝화면 ${m.ending === 'qr' ? 'QR 머리글' : '단추'} 「${seen ?? '없음'}」`); }
  for (const c of [].concat(A.cta ?? []).filter((x) => x !== '행동 유도 없음'))
    put(`반영 · 행동 유도 「${c}」`, ok1(c) && END !== 'none' ? 'pass' : 'fail', `끝화면 ${END}${m.contact?.cta ? ' · 단추 ' + m.contact.cta.text : ''}`);
  // 주 목적 ↔ 끝화면 — 첫째로 고른 목적이 끝화면을 정한다(2026-10-19). 뜻을 낱말로 가른다 — 프로젝트 후보(「…업체에 처음 알리기」)도 같은 낱말을 쓴다
  const main = m.plan.purpose?.main ?? sel('purpose')[0];
  // 끝화면 21종을 네 갈래로 — qr(찍는 것) · cta(하라는 것) · contact(연락처) · logo(이름만). 새 끝화면을 더하면 여기에도 넣는다
  const endGroup = (e) => /qr/.test(e ?? '') ? 'qr' : /^(cta|word|follow|offer|review|two|next|checklist)$/.test(e) ? 'cta' : /^(contact|phone|address|icons|hours|social|tags)$/.test(e) ? 'contact' : /^(logo|name)$/.test(e) ? 'logo' : e;
  if (main) { const want = /예약|가입|설치|링크|구매/.test(main) ? ['qr', 'cta'] : /방문|문의|연락/.test(main) ? ['contact', 'cta', 'qr'] : /알리|소개|설명|분위기|신뢰|후기/.test(main) ? ['contact', 'cta', 'qr', 'logo'] : null;
    put('반영 · 주 목적 ↔ 끝화면', !want ? 'skip' : want.includes(endGroup(END)) ? 'pass' : 'fail', want ? `주 목적 「${main}」 → 끝화면 ${want.join('·')} 중 하나여야 한다 · 지금 ${END}` : `주 목적 「${main}」 — 낱말로 종류를 못 가른다 · 사람이 본다`); }
  // 연락처 — 적은 줄이 끝화면(연락처 줄·링크·QR 아래 글)에 있나
  const contactWant = String(A.contact ?? '').split(/\n+/).map((x) => x.trim()).filter(Boolean);
  if (contactWant.length && m.ending !== 'none') { const pool = [...(m.contact?.lines ?? []), m.contact?.link ?? '', m.contact?.qr?.label ?? ''].join(' ');
    const missC = contactWant.filter((x) => !pool.includes(x.replace(/^https?:\/\//, '')));
    put('반영 · 연락처', missC.length ? 'fail' : 'pass', missC.length ? `끝화면에 없다: ${missC.join(' / ')}` : `${contactWant.length}줄 모두 끝화면에`); }
  // 자막 양 — 장면 하나의 화면 글(공백 빼고)이 한도 안인가 · 끝화면 제외
  if (m.rules?.sceneTextMax) { const tl = (m.timeline ?? []).filter((t, i, a) => t.type !== 'outro' && !(m.endingAs && i === a.length - 1));   // 장면으로 만든 끝 화면(endingAs — 끝 카드·QR 판)도 끝화면이라 뺀다(2026-12-03 ExampleC E05 끝 카드 65자)
    if (!tl.some((t) => typeof t.text === 'string')) put('반영 · 자막 양', 'skip', '장면별 글 기록이 없다(옛 렌더) — 다시 굽는다');
    else { const over = tl.filter((t) => String(t.text ?? '').replace(/\s/g, '').length > m.rules.sceneTextMax);
      put('반영 · 자막 양', over.length ? 'fail' : 'pass', over.length ? `한도 ${m.rules.sceneTextMax}자 넘는 장면: ${over.map((t) => `${t.id ?? t.type}(${String(t.text).replace(/\s/g, '').length}자)`).join(', ')}` : `모든 장면 ${m.rules.sceneTextMax}자 이하`); } }
  // AI 사용 — 「만들지 않는다」를 골랐는데 AI 결과가 쓰였으면 실패(과금 승인과 별개로 기획과 어긋난 것)
  const aiSel = sel('aiAssets');
  if (aiSel.length) put('반영 · AI 사용', aiSel.includes('만들지 않는다(무료)') && m.ai ? 'fail' : 'pass', aiSel.includes('만들지 않는다(무료)') ? (m.ai ? '「만들지 않는다」인데 AI 결과가 쓰였다' : 'AI 결과 없음(기획대로)') : `고른 것: ${aiSel.join(', ')}${m.ai ? '' : ' · 실제로 쓴 AI 결과는 없다'}`);
  // 지킬 것 — 금지어·가격
  if (m.rules?.noHype) { const bad = ['완벽', '최고', '100%', '보장', '무조건', '확실'].filter((w) => (m.text ?? '').includes(w)); put('반영 · 과장 금지', bad.length ? 'fail' : 'pass', bad.length ? `금지어: ${bad.join(', ')}` : '금지어 없음'); }
  if (m.rules?.noPrice) { const bad = (m.text ?? '').match(/\d[\d,]*\s*(원|만원)|₩/g); put('반영 · 가격 금지', bad ? 'fail' : 'pass', bad ? `가격 표기: ${bad.join(', ')}` : '가격 없음'); }
  // 로고·음악·목소리·첫 장면
  if (A.logoSource) put('반영 · 로고', /로고 없이/.test(A.logoSource) ? !m.hasLogo ? 'pass' : 'fail' : m.hasLogo ? 'pass' : 'fail', A.logoSource);
  if (A.music) put('반영 · 음악', /음악 없음/.test(A.music) ? (m.music === null ? 'pass' : 'fail') : m.music ? 'pass' : 'fail', `${A.music} → ${m.music?.title ?? m.music?.file ?? '없음'}`);
  if (A.voice) put('반영 · 목소리', /AI 내레이션/.test(A.voice) === !!m.narrationOn ? 'pass' : 'fail', `${A.voice} → 내레이션 ${m.narrationOn ? '켬' : '끔'}`);
  const J = m.pick?.B, want = OPTIONS.B.options[J]?.scene;   // B 첫 장면 — 선택지의 scene 이 정본(2026-10-19 글자 재배열)
  if (want) put('반영 · 첫 장면', m.timeline?.[0]?.type === want ? 'pass' : 'fail', `${J}(${want}) → 실제 ${m.timeline?.[0]?.type}`);
}

// ⑦ 무료 손질 — 하라고 했는데 못 한 것(Vision·whisper 없음 등)은 «모름»
for (const w of m.warnings ?? []) put('손질', 'skip', w);

// ⑨ 첫 3초·썸네일 — 모든 영상의 기본 규칙(rules/base-rules.json B01·B02). 완성 파일을 직접 재서 잘 된 영상 바닥선과 비교
{
  const py = (args) => { try { return { code: 0, out: execFileSync('python3', [resolve(dirname(fileURLToPath(import.meta.url)), 'tools/hook3.py'), ...args], { encoding: 'utf8' }) }; } catch (e) { return { code: e.status ?? 3, out: String(e.stdout ?? '') + String(e.stderr ?? '') }; } };
  const st = (c) => (c === 0 ? 'pass' : c === 1 ? 'fail' : 'skip');
  const short = (o) => o.trim().split('\n').filter((l) => !l.startsWith('[통과]')).join(' · ').slice(0, 300) || '바닥선 모두 넘음';
  for (const v of m.files.filter((f) => /\.(mp4|mov)$/i.test(f) && existsSync(f))) {
    const h = py(['check', v]); put('첫 3초', st(h.code), `${v.split('/').pop()} — ${short(h.out)}`);
    const d = dirname(v), b = basename(v).replace(/\.[^.]+$/, '').normalize('NFC');
    const t = readdirSync(d).map((f) => f.normalize('NFC')).find((f) => f.startsWith(b + '-썸네일') && /\.(jpe?g|png)$/i.test(f));
    if (!t) put('썸네일', 'skip', `${b}-썸네일 그림이 아직 없다 — 게시 전에 만들어 다시 검사`);
    else { const ti = py(['img', join(d, t)]); put('썸네일', st(ti.code), `${t} — ${short(ti.out)}`); }
  }
}

// ⑩ 기본 규칙표 — 위 검사가 모두 표의 규칙에 속하는가, 표의 강제 규칙이 모두 검사를 가졌나(B15)
{
  const lost = [...new Set(results.map((r) => r.name).filter((n) => !cover(n)))];
  const bad = lintRules();
  put('기본 규칙표', lost.length || bad.length ? 'fail' : 'pass', lost.length || bad.length ? [...lost.map((n) => `표에 없는 검사 «${n}»`), ...bad].join(' · ') : `규칙 ${TABLE.rules.length}개 · 미강제 ${TABLE.rules.filter((r) => !r.enforced).map((r) => r.id).join('·') || '없음'}`);
}

const mark = { pass: '✓', fail: '✗', skip: '?' };
for (const r of results) console.log(`${mark[r.state]} ${r.name} — ${r.note}`);
const code = results.some((r) => r.state === 'fail') ? 1 : results.some((r) => r.state === 'skip') ? 3 : 0;
console.log(`\n판정: ${['통과', '실패', , '모름(검사 못 한 항목 있음)'][code]} (exit ${code})`);
process.exit(code);
