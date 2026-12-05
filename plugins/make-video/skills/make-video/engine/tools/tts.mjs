// 내레이션 한 줄 → WAV (ElevenLabs 또는 구글 Gemini TTS) — 만든 뒤 «받아써서» 원문과 같은지 검증한다.
// ★ 2026-10-29: 카탈로그 provider 가 elevenlabs 인 모델(elevenlabs-v4 등)은 ElevenLabs 로 만든다.
//   음성 고르기: project voice.name 에 ElevenLabs voice_id(20자) → 없으면 env ELEVENLABS_VOICE_ID → 없으면 기본 제공 다국어 목소리 첫째.
// ★ 2026-11-22: provider 가 omnivoice 인 모델(omnivoice-local)은 내 맥의 omnivoice-infer 로 0원에 만든다 — voice.name 이 .wav 면 견본 복제.
//
// 쓰는 법(단독):  node tools/tts.mjs "<문장>" <출력.wav> [음성이름]
// render.mjs 는 synth() 를 불러 장면마다 한 줄씩 만든다.
//
// ★ 키는 env.mjs 가 읽는다 — 환경변수 → ~/.config/contents/.env → 작업 폴더 .env.local(채팅·코드에 적지 않는다).
// ★ 같은 문장·음성·가공은 다시 부르지 않는다 — 결과를 해시 이름으로 캐시한다(과금 0회).
// ⚠️ 유료 키다. 한 줄 몇 원 수준이지만, 문장을 바꿀 때마다 그 줄만 새로 청구된다.
//
// ⚠️⚠️ **말투 지시문을 넣지 않는다**(2026-09-28 실측 — 두 번 바꾼 끝의 결론).
//   · 한국어 지시문 → 지시문을 소리 내 읽었다(14초).
//   · 영어 지시문(긴 것) → 긴 문장은 대체로 됐으나 **짧은 문장에서 앞 12초를 딴소리로 채웠다**,
//     한 번은 아예 없는 대사(「…빼드리려고 하는데 괜찮으시겠어요?」)를 지어냈다.
//   · 영어 지시문(짧은 것) → 영어를 그대로 읽었다.
//   · systemInstruction → 이 모델은 받지 않는다(400 「Developer instruction is not enabled」).
//   · **지시문 없음 → 6번 중 6번 깨끗했다.** 대신 목소리가 조금 낮아(230→213Hz) 뒤에서
//     반음 올린다(rubberband · 음색 보존). 「러블리」는 지시문이 아니라 여기서 만든다.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { secret, SKILL_ENV } from '../env.mjs';
import * as elevenlabs from '../providers/elevenlabs.mjs';

const CATALOG = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), '../ai/catalog.json'), 'utf8'));
const isEleven = (model) => CATALOG.models[model]?.provider === 'elevenlabs';
const isOmni = (model) => CATALOG.models[model]?.provider === 'omnivoice';
const OMNI_DEFAULT = 'female, young adult, moderate pitch';   // 견본도 설명도 없을 때의 목소리 설명

/** OmniVoice(내 맥 · 0원) — voice 가 .wav 경로면 그 목소리를 복제(같은 이름 .txt = 견본 대사), 아니면 목소리 설명으로 쓴다.
 *  2026-11-22 실측: 복제는 원본과 블라인드 구분 안 됨 · 견본 없는 그냥 읽기는 ElevenLabs 에 0승 3패 → 견본이 있을 때 쓴다 */
function omniArgs(voice) {
  if (voice && /\.wav$/i.test(voice)) {
    const txt = voice.replace(/\.wav$/i, '.txt');
    if (!existsSync(voice) || !existsSync(txt)) throw new Error(`OmniVoice 견본이 없다: ${voice} 와 같은 이름의 .txt(견본 대사)가 둘 다 있어야 한다`);
    return ['--ref_audio', voice, '--ref_text', readFileSync(txt, 'utf8').trim()];
  }
  const looksLikeId = !voice || /^[A-Za-z0-9]{20}$/.test(voice) || /^[A-Z][a-z]+$/.test(voice);   // ElevenLabs id·Gemini 이름은 설명이 아니다
  return ['--instruct', looksLikeId ? OMNI_DEFAULT : voice];
}

const HERE = dirname(fileURLToPath(import.meta.url));

export const TTS_MODEL = 'gemini-3.8-flash-tts';
export const DEFAULT_VOICE = 'Leda';
export const DEFAULT_PITCH = 1.06;   // 반음 위(음색은 보존)
const RECIPE = 'v2';                 // 가공 방식이 바뀌면 올린다 — 캐시가 옛 소리를 돌려주지 않게

function apiKey() {
  const k = secret('GEMINI_API_KEY');
  if (!k) throw new Error(`GEMINI_API_KEY 가 없다 — ${SKILL_ENV} 에 채운다`);
  return k;
}

/** 24kHz·16bit·mono PCM 에 WAV 머리를 붙인다 */
function wav(pcm, rate = 24000) {
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVE', 8);
  h.write('fmt ', 12); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22);
  h.writeUInt32LE(rate, 24); h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34);
  h.write('data', 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}
const ff = (...args) => execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...args]);
// 음 높이 바꾸기에 쓰는 rubberband 명령 — 없으면 설치 안내와 함께 멈춘다(connect_test 도 같은 것을 본다)
const rbOK = () => { try { execFileSync('rubberband', ['--version'], { stdio: 'ignore' }); } catch { throw new Error('음 높이를 바꾸려면 rubberband 명령이 필요하다 — brew install rubberband'); } };

/* ★★ 검증 — 받아쓰기(whisper)로 원문과 견주고, 소리 길이로 «원문 밖의 소리»를 잡는다.
 *   판정은 셋이다 — 통과 · 불합격(다시 만든다) · **모름**(whisper 가 없다 → 멈춘다).
 *   모름을 통과로 치면 검사가 꺼진 줄 모르고 지나간다. */
const WHISPER_MODEL = process.env.WHISPER_MODEL ?? join(homedir(), '.cache/whisper-models/ggml-large-v3-turbo.bin');
const norm = (s) => s.replace(/[^가-힣0-9a-zA-Z\u3040-\u30ff\u4e00-\u9fff]/g, '');   // 일본어 가나·한자도 남긴다(2026-11-29: 일본어 문장이 빈 글이 돼 닮음 0)
// 프로젝트 언어(Kor·Jpn·Eng…) → 목소리 생성·받아쓰기 언어 코드. 모르는 값은 한국어
export const langCode = (l) => ({ kor: 'ko', ko: 'ko', jpn: 'ja', ja: 'ja', eng: 'en', en: 'en', chn: 'zh', zh: 'zh' })[String(l ?? 'ko').toLowerCase()] ?? 'ko';
const SEC_PER_CHAR = { ko: 0.33, ja: 0.6, zh: 0.6, en: 0.15 };   // 한자 한 글자는 여러 박으로 읽는다
function bigrams(s) { const m = new Map(); for (let i = 0; i < s.length - 1; i++) { const b = s.slice(i, i + 2); m.set(b, (m.get(b) ?? 0) + 1); } return m; }
function dice(a, b) {
  const A = bigrams(a), B = bigrams(b); let hit = 0, n = 0;
  for (const [k, v] of A) { hit += Math.min(v, B.get(k) ?? 0); n += v; }
  for (const v of B.values()) n += v;
  return n ? (2 * hit) / n : 0;
}
export function verifySpeech(wavFile, text, { mustHear = [], lang = 'ko' } = {}) {
  if (!existsSync(WHISPER_MODEL)) throw new Error(`받아쓰기 검증을 못 한다(모름) — whisper 모델이 없다: ${WHISPER_MODEL}`);
  const tmp = join(tmpdir(), `tts-verify-${process.pid}.wav`);
  ff('-i', wavFile, '-ar', '16000', '-ac', '1', tmp);
  const heard = execFileSync('whisper-cli', ['-m', WHISPER_MODEL, '-l', lang, '-nt', '-np', '-f', tmp], { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim();
  rmSync(tmp, { force: true });
  const a = norm(text), b = norm(heard);
  const score = dice(a, b);
  // ⚠️ 소리 길이도 본다 — 짧은 문장 앞을 영어 딴소리로 채웠는데 whisper(한국어)가 그 부분을 버려
  //    닮음 1.0 으로 통과한 적이 있다. 한국어는 초당 3음절보다 느리게 읽지 않는다.
  const seconds = (readFileSync(wavFile).length - 44) / (24000 * 2);
  const maxSeconds = 1.5 + a.length * (SEC_PER_CHAR[lang] ?? 0.33);
  // 고유명사는 «그 글자 그대로» 들려야 한다 — 닮음 점수는 「화곡역→화공역」 한 글자를 못 잡는다
  const missing = mustHear.filter((w) => a.includes(norm(w)) && !b.includes(norm(w)));
  const ok = score >= 0.6 && b.length <= a.length * 1.4 && seconds <= maxSeconds && !missing.length;
  return { ok, score: Number(score.toFixed(2)), seconds: Number(seconds.toFixed(1)), maxSeconds: Number(maxSeconds.toFixed(1)), missing, heard };
}

let defaultElevenVoice = null;
async function elevenVoiceId(voice) {
  if (voice && /^[A-Za-z0-9]{20}$/.test(voice)) return voice;
  const env = secret('ELEVENLABS_VOICE_ID');
  if (env) return env;
  if (!defaultElevenVoice) {
    const v = (await elevenlabs.listVoices()).voices;
    const pick = v.find((x) => x.category === 'premade' && /multilingual/i.test(JSON.stringify(x.labels ?? {}) + JSON.stringify(x.verified_languages ?? []))) ?? v.find((x) => x.category === 'premade') ?? v[0];
    console.warn(`  · ElevenLabs 목소리를 지정하지 않아 「${pick.name}」(${pick.voice_id})로 만든다 — project voice.name 이나 ELEVENLABS_VOICE_ID 로 바꾼다`);
    defaultElevenVoice = pick.voice_id;
  }
  return defaultElevenVoice;
}

async function generate(text, voice, out, model = TTS_MODEL, lang = 'ko') {
  if (isOmni(model)) {
    const bin = CATALOG.models[model].bin ?? 'omnivoice-infer';
    const src = `${out}.src.wav`;
    try {
      execFileSync(bin, ['--language', lang, '--text', text, '--output', src, ...omniArgs(voice)], { stdio: ['ignore', 'ignore', 'pipe'] });
    } catch (e) {
      if (e.code === 'ENOENT') throw new Error(`${bin} 가 없다 — uv tool install omnivoice`);
      throw new Error(`OmniVoice 실패: ${String(e.stderr ?? e.message).split('\n').filter(Boolean).slice(-2).join(' ')}`);
    }
    ff('-i', src, '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', out);   // 검증·길이 계산이 24kHz WAV 를 전제한다
    rmSync(src, { force: true });
    return out;
  }
  if (isEleven(model)) {
    const mp3 = `${out}.src.mp3`;
    await elevenlabs.tts({ voiceId: await elevenVoiceId(voice), text, model: CATALOG.models[model].apiModel, language: lang, out: mp3 });
    ff('-i', mp3, '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', out);   // 검증·길이 계산이 24kHz WAV 를 전제한다
    rmSync(mp3, { force: true }); rmSync(mp3.replace(/\.mp3$/, '') + '.timing.json', { force: true });
    return out;
  }
  for (let attempt = 1; ; attempt++) {
    const res = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`,
      {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-goog-api-key': apiKey() },
        body: JSON.stringify({
          contents: [{ parts: [{ text }] }],
          generationConfig: {
            responseModalities: ['AUDIO'],
            speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: voice } } },
          },
        }),
      },
    );
    // 분당 한도(429)는 기다리면 풀린다 — 실패로 치지 않는다
    if (res.status === 429 && attempt <= 6) {
      const wait = Number((await res.text()).match(/retry in ([\d.]+)s/i)?.[1] ?? 20) + 2;
      console.warn(`  … 분당 한도 — ${wait.toFixed(0)}초 기다린다`);
      await new Promise((r) => setTimeout(r, wait * 1000));
      continue;
    }
    if (!res.ok) throw new Error(`TTS ${res.status}: ${(await res.text()).slice(0, 300)}`);
    const body = await res.json();
    const data = body.candidates?.[0]?.content?.parts?.find((p) => p.inlineData)?.inlineData?.data;
    if (!data) throw new Error(`TTS 응답에 음성이 없다: ${JSON.stringify(body).slice(0, 300)}`);
    writeFileSync(out, wav(Buffer.from(data, 'base64')));
    return out;
  }
}

/** 앞뒤 무음을 걷는다(길이 판정과 장면 시간표가 «말 길이»만 보게) */
function trim(src, dst) {
  ff('-i', src, '-af',
    'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,'
    + 'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse',
    '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', dst);
}

export async function synth(text, { voice = DEFAULT_VOICE, pitch, mustHear = [], cacheDir, tries = 4, model = TTS_MODEL, stats = null, lang = 'ko' }) {   // stats — {hit, made:[파일]} 캐시 재사용·새 생성을 부른 쪽이 장부에 적는다(2026-11-27)
  pitch ??= isEleven(model) || isOmni(model) ? 1.0 : DEFAULT_PITCH;   // 반음 올리기는 Gemini Leda 보정용 — ElevenLabs·OmniVoice 는 원음 그대로
  // ★ model — 등급(ai.mjs pickModel)이 고른 모델. 2026-10-17 까지는 TTS_MODEL 로 고정돼 있어 «최저 비용» 등급이 먹지 않았다
  const key = createHash('sha1').update([RECIPE, model, voice, pitch, text, ...(lang === 'ko' ? [] : [lang])].join('\u0000')).digest('hex').slice(0, 16);
  const out = join(cacheDir, `${key}.wav`);
  if (existsSync(out)) { if (stats) stats.hit++; return out; }
  if (stats) stats.made.push(out);
  mkdirSync(cacheDir, { recursive: true });
  for (let i = 1; i <= tries; i++) {
    const raw = await generate(text, voice, `${out}.raw${i}.wav`, model, lang);
    const cut = `${out}.cut${i}.wav`;
    trim(raw, cut);
    rmSync(raw);
    const v = verifySpeech(cut, text, { mustHear, lang });
    if (v.ok) {
      // 음 높이는 rubberband 명령으로 바꾼다 — Homebrew ffmpeg 에는 rubberband 필터가 빠져 있다(2026-10-29 실측 · 라이브러리·명령은 깔려 있다)
      // -f 배율 · -F 음색(포먼트) 보존 · -3 고음질 엔진. 명령이 없으면 rbOK 가 멈춰 세운다(조용히 원음으로 넘기지 않는다)
      ff('-i', cut, '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', pitch === 1 ? out : `${out}.pre.wav`);
      if (pitch !== 1) { rbOK(); execFileSync('rubberband', ['-q', '-3', '-F', '-f', String(pitch), `${out}.pre.wav`, out], { stdio: ['ignore', 'ignore', 'pipe'] }); rmSync(`${out}.pre.wav`); }
      rmSync(cut);
      return out;
    }
    console.warn(`  ↻ 검증 불합격(닮음 ${v.score} · ${v.seconds}s/최대 ${v.maxSeconds}s${v.missing.length ? ` · 안 들림: ${v.missing}` : ''}) — 다시 만든다 ${i}/${tries}: 「${v.heard}」`);
    rmSync(cut);
  }
  throw new Error(`${tries}번 만들어도 원문과 다르게 읽었다: 「${text}」`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [text, dst, voice] = process.argv.slice(2);
  const p = await synth(text, { voice: voice ?? DEFAULT_VOICE, cacheDir: dirname(resolve(dst)) });
  writeFileSync(resolve(dst), readFileSync(p));
  console.log('→', dst);
}
