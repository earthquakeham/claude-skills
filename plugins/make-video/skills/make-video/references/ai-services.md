# AI 서비스 비교 — 성능·가격 (미국·중국·한국 · 2026-10-17 조사)

⚠️ **가격·순위는 몇 주 단위로 바뀐다.** 붙이거나 고르기 전에 공식 가격표를 다시 본다. 표의 〔공〕은 공식 가격표,
〔3〕은 비교 사이트·중개사 값이다. 기계가 읽는 값은 `engine/ai/catalog.json` 이 정본이고, 이 문서는 근거와 맥락이다.
성능 = Artificial Analysis 아레나 점수(사람 투표 ELO · v2.1 판 — 판이 바뀌면 점수가 다시 매겨져 옛 점수와 견줄 수 없다).

## 2026-10-29 확정 — 쓰는 곳은 두 군데

사용자가 이미 돈을 낸 두 곳만 쓴다. 같은 일을 두 곳에 내지 않는다.

| 역할 | 제공사 | 연결 | 모델(등급표 정본은 catalog.json) | 근거 |
|---|---|---|---|---|
| 영상 | BytePlus ModelArk(선불) | API | Seedance 2.5 · 2.0 · 2.0 Fast · 2.0 Mini | 〔공〕 콘솔 가격표 K토큰당 $0.0035~0.0117 |
| 그림 | BytePlus ModelArk | API | Seedream 5.0 Pro · 5.0 Lite | 〔공〕 장당 $0.035~0.09 |
| 목소리 | ElevenLabs(구독) | API | eleven_v4 · flash v2.5 | 연결 시험 통과(받아쓰기 검증 포함) |
| 음악 | ElevenLabs | API | Music | 연결 시험 통과(10초 곡) |
| 아바타 | ElevenLabs | MCP 연결 도구 | OmniHuman 1.5 · VEED Fabric · HeyGen Avatar 4 | 공개 영상 API는 Pro 이상(402). BytePlus OmniHuman 은 기업 계정 전용(5011) |

쓰지 않는 것: Gemini 유료 호출(겹침) · ElevenLabs 안의 Seedance·Seedream(이중 지출).

## 원칙 — 무료가 먼저

| 하고 싶은 것 | 무료(맥 안) | 과금이 필요한 때 |
|---|---|---|
| 자막 | whisper.cpp(설치됨) — 한국어 충분 | 거의 없음 |
| 배경 지우기·초점 | macOS Vision(설치 없음) | 머리카락 등 정밀 경계 |
| 실사 손질 | ffmpeg(보정·잡음·무음 자르기) | — |
| 배경음악 | 엔진 곡 · 음악 폴더 · Mixkit | 영상 길이·분위기에 딱 맞춘 곡 |
| 목소리 | 없음(자막만) · macOS `say`(시안용 — 기계음) | 실제 내보낼 내레이션 |
| 캐릭터·그림 | 없음(맥 로컬 생성은 느리고 품질이 순위 70위권) | 캐릭터 만들기·없는 장면 |
| 영상 장면 | 없음(맥 로컬은 2초에 수십 분) | 찍을 수 없는 장면 |

## 영상 생성 (초당)

| 등급 | 모델(국가) | 가격 | 성능 T2V / I2V | 비고 |
|---|---|---|---|---|
| 저가 | **Veo 3.1 Lite**(미) — *연결됨* | 720p $0.05 · 1080p $0.08, 소리 포함 〔공〕 | 순위 없음 | 이미 있는 Gemini 키 |
| 저가 | MiniMax H3 Max(중) | 480p $0.05 · 768p $0.08 〔공〕 | 1155(5위) / 1124(5위) | 가성비 최상위 · 새 계정 |
| 균형 | **Veo 3.1 Fast**(미) — *연결됨* | 720p $0.10 · 1080p $0.12 〔공〕 | 965(20위) / 1017(15위) | 클립 최대 8초 |
| 균형 | MiniMax H3(중) | 768p $0.08 · 2K $0.13 〔공〕 | 1159(4위) / **1141(I2V 1위)** | |
| 균형 | Gemini Omni Flash(미) | 720p 약 $0.10 〔공 환산〕 | 1132(8위) / 1134(3위) | 같은 키 · 토큰 과금 |
| 균형 | Kling 3.0(중) | 약 $0.11~0.17 〔3 ⚠ 출처마다 다름〕 | 1000 / 1019 | |
| 균형 | Vidu Q3 Pro(중) | 720p $0.10 · 1080p $0.12 〔공〕 | — | |
| 고품질 | Wan 3.0(중·알리바바) | 720p $0.10 · 1080p $0.20 〔공〕 | **1174(T2V 1위)** / 1127 | 최대 30초 |
| 고품질 | Seedance 2.5(중·ByteDance) | 1080p $0.569 〔공〕 | 1160(3위) / 1139(2위) | 비쌈 |
| 고품질 | Veo 3.1 표준(미) | $0.40 〔공〕 | 967 / 1031 | 가격 대비 낮음 |
| 제외 | OpenAI Sora | — | — | **API 2026-09-24 종료** 〔공〕 |
| — | 한국 | — | — | **영상 생성 API 없음** |

## 그림 생성·편집 (장당)

| 등급 | 모델 | 가격 | 성능 생성 / 편집 | 비고 |
|---|---|---|---|---|
| 저가 | **Nano Banana 2 Lite**(`gemini-3.1-flash-lite-image`) — *연결됨* | 1K $0.0336 〔공〕 | — | |
| 균형 | **Nano Banana 2.1**(`gemini-nano-banana-2.1`) — *연결됨* | 1K $0.0336 · 2K $0.0504 〔3 — 공식 표에 이름만 확인〕 | **1172(4위)** / 편집 3~5위 | 캐릭터 일관성 가성비 1위 |
| 균형 | Qwen-Image-3.0 / Pro(중) | $0.03 / $0.04 〔공〕 | 1069 / 1093 | |
| 균형 | Seedream 5.0 Pro(중) | $0.045~0.09 〔3 ⚠〕 | 1098 / 편집 5~11위 | 참조 사진 여러 장 |
| 균형 | Ideogram 4(미) | $0.03~0.10 〔3〕 | 30위권 | 글자 넣기 강점 |
| 고품질 | GPT Image 2.5(미) | 최고 품질 약 $0.21 〔3〕 | **1218(1위)** / 편집 1위 | |
| 고품질 | Nano Banana Pro(`gemini-3-pro-image`) — *연결됨* | $0.134 〔공〕 | 1114(13위) | 2.1 보다 비싸고 순위 낮음 |
| — | 한국 | — | — | 카카오 Karlo 종료 · **생성 API 없음** |

⚠️ 한글 글자를 그림 안에 굽는 품질은 검증 자료가 없다 — **글자는 엔진이 얹는다**(그림에 굽지 않는다).

## 목소리 (한국어)

| 등급 | 서비스 | 가격 | 한국어 |
|---|---|---|---|
| 무료 | macOS `say`(Yuna 등) | 0 | 기계음 — 시안용 |
| 무료 | Supertonic 3(Supertone · 로컬) | 0 | 지원 — 직접 들어 보고 정할 후보 |
| 저가 | **Gemini 3.8 Flash TTS** — *연결됨* | 10초당 $0.00225(2026년 말까지) · **무료 등급 있음** 〔공〕 | 지원 |
| 저가 | Gemini 3.8 Flash-Lite TTS — *연결됨* | 10초당 $0.0015 〔공〕 | 지원 |
| 균형 | Google Chirp 3 HD | $30/100만 자, 월 100만 자 무료 〔공〕 | 지원 |
| 균형 | Typecast(한국) | 약 $75/100만 자 〔공〕 | **강함**(감정 표현) · 무료 요금제는 상업 불가 |
| 고품질 | ElevenLabs v3 | $80/100만 자 〔공〕 | 평판 상위 |

⚠️ 한국어를 포함한 객관 순위는 없다(AA 다국어 표에 한국어 없음). 같은 대본으로 들어 보고 고른다.

## 배경음악

| 등급 | 서비스 | 가격 | 상업 사용 |
|---|---|---|---|
| 무료 | 엔진 곡 · Mixkit | 0 | 가능(Mixkit 라이선스) |
| 무료 | Pixabay Music | 0 | 가능 — 일부 곡 Content ID 신고 가능 ⚠ |
| 저가 | **Lyria 3.5** — *연결됨* | 곡당 $0.08 · 30초 클립 $0.04 〔공〕 | Gemini API 약관 · 보이지 않는 워터마크(SynthID) |
| 균형 | ElevenLabs Music | 분당 $0.15 〔공〕 | 학습 데이터 라이선스 명시 |
| 제외 | Suno · Udio · MiniMax Music | — | 공개 API 없음·다운로드 막힘·신규 가입 불가 |

## 말하는 아바타·립싱크 (초당)

| 등급 | 서비스 | 가격 | 비고 |
|---|---|---|---|
| 저가 | sync.so lipsync-2 | $0.04 〔공〕 | 찍은 영상의 입 모양만 맞춤 |
| 균형 | VEED Fabric 1.0(fal) | 480p $0.08 · 720p $0.15 〔공〕 | 사진 한 장 → 말하는 영상 |
| 균형 | OmniHuman 1.5(ByteDance) | $0.12~0.16 〔공 ⚠〕 | |
| 고품질 | HeyGen Avatar IV | 분당 약 $4 〔공〕 | |
| 한국 | DeepBrain AI Studios | 비공개 | 한국어 아바타 강점 |

## 종류별 세 등급 (스킬이 실제로 고르는 표 — 정본은 `engine/ai/catalog.json` 의 `tiers`)

| 종류 | 최고 품질 (quality) | 최저 비용 (cheap) | 최고 가성비 (value · 기본) |
|---|---|---|---|
| 그림 | ⬜ GPT Image 2.5 · $0.21/장 | ✅ Nano Banana 2 Lite · $0.0336/장 | ✅ Nano Banana 2.1 · $0.0336/장 |
| 영상 | ⬜ Wan 3.0 · $0.10~0.20/초 | ✅ Veo 3.1 Lite · $0.05/초 | ⬜ MiniMax H3 · $0.08/초 (없으면 ✅ Veo 3.1 Fast) |
| 목소리 | ⬜ ElevenLabs v3 · $80/100만 자 | ✅ Gemini Flash-Lite TTS · 10초 $0.0015 | ✅ Gemini Flash TTS · 10초 $0.00225 |
| 음악 | ⬜ ElevenLabs Music · $0.15/분 | ✅ Lyria 3 Clip · $0.04 | ✅ Lyria 3.5 · $0.08 |
| 아바타 | ⬜ HeyGen Avatar IV · $4/분 | ⬜ sync.so · $0.04/초(입 모양만) | ⬜ VEED Fabric · $0.08/초 |

✅ 지금 쓸 수 있다 · ⬜ `~/.config/contents/.env` 의 키 칸을 채우고 어댑터를 붙여야 한다. 기본 등급은 같은 파일의 `MV_<종류>_TIER`.

## 워터마크 (2026-10-17 사용자 지시 — 보이는 워터마크 금지)

| 모델 | 보이는 표식 | 보이지 않는 표식 | 확인 |
|---|---|---|---|
| Veo 3.1 Lite (API) | **없음** | SynthID | 2026-10-17 실제 생성물 모서리까지 확인 |
| Nano Banana 2.1 (API) | **없음** | SynthID | 2026-10-17 실제 생성물 확인 |
| 그 밖의 Gemini API 모델 | 없음(공식 문서) | SynthID | 실물 미확인 — 처음 쓸 때 본다 |
| Lyria 3 / 3.5 | — | SynthID(들리지 않음) | 공식 문서 |

- 소비자 앱(Gemini 앱·Flow 등)은 보이는 워터마크를 붙이는 경우가 있다 — **이 스킬은 API 만 쓴다.**
- 미연결 모델을 붙일 때는 **무료 체험판·저가 요금제가 보이는 워터마크를 붙이는지** 먼저 확인해 `catalog.json` 에 적는다.
  기록이 없으면 plan 이 막는다.
- 보이지 않는 표식은 지우지 않는다 — 지우는 것은 AI 생성물을 감추는 일이다. 화면의 «AI로 생성» 고지와 함께 남긴다.

## 연결 상태

- **지금 연결됨(키 하나)**: Gemini API — 그림(Nano Banana 2.1·2 Lite·Pro) · 영상(Veo 3.1 Lite·Fast·표준) · 목소리(3.8 Flash TTS) · 음악(Lyria 3.5) · 받아쓰기.
  2026-10-17 모델 목록 조회로 이름을 확인했다(조회는 무료). 같은 날 그림·영상·음악 실제 호출을 시험했다(합계 383원 · 음악 첫 시도 1회 실패 후 재시도 성공).
- **미연결(새 계정 필요)**: MiniMax · Alibaba(Wan·Qwen) · ByteDance(Seedance·OmniHuman) · OpenAI(GPT Image) · ElevenLabs · Typecast · fal(VEED Fabric).
  키 칸은 `~/.config/contents/.env` 에 미리 비워 두었다(2026-10-17) — 사용자가 채우고, 어댑터를 `ai.mjs` 에 더한 뒤 `catalog.json` 의 models 로 옮긴다.
- **키 자리**: `~/.config/contents/.env` 한 파일(권한 600). Gemini 키는 2026-10-17 ExampleApp `.env.local` 에서 복사했다(원본은 그 프로젝트 스크립트 8개가 써서 남겨 둠).

## 출처

- 순위: [AA 영상 T2V](https://artificialanalysis.ai/video/leaderboard/text-to-video) · [AA 영상 I2V](https://artificialanalysis.ai/video/leaderboard/image-to-video) · [AA 그림 생성](https://artificialanalysis.ai/image/leaderboard/text-to-image) · [AA 그림 편집](https://artificialanalysis.ai/image/leaderboard/editing) · [AA TTS](https://artificialanalysis.ai/text-to-speech/leaderboard)
- 공식 가격: [Gemini](https://ai.google.dev/gemini-api/docs/pricing) · [MiniMax 영상](https://platform.minimax.io/docs/guides/pricing-video) · [Wan 3.0](https://www.alibabacloud.com/help/en/model-studio/wan3-0-video) · [BytePlus](https://ai.byteplus.com/ark/region:ap-southeast-1/docs/ModelArk/1544106) · [Vidu](https://platform.vidu.com/docs/pricing) · [OpenAI](https://developers.openai.com/api/docs/pricing) · [Sora 종료](https://developers.openai.com/api/docs/deprecations) · [Qwen-Image-3.0](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-image-3-0) · [ElevenLabs](https://elevenlabs.io/pricing/api) · [Typecast](https://typecast.ai/pricing/api/) · [Google Cloud TTS](https://cloud.google.com/text-to-speech/pricing) · [sync.so](https://sync.so/docs/models/lipsync) · [VEED Fabric](https://fal.ai/models/fal-ai/veed/fabric) · [HeyGen](https://help.heygen.com/en/articles/11269603-heygen-avatar-iv-complete-guide) · [fal](https://fal.ai/pricing)
- 3자: [Kling](https://www.atlascloud.ai/blog/tips/kling-3.0-review-features-pricing-ai-alternatives) · [Seedream 5.0](https://www.atlascloud.ai/blog/ai-updates/seedream-5-0-pro-price) · [GPT Image 2.5](https://www.cometapi.com/gpt-image-2-5-price-api-cost-per-image/) · [Ideogram](https://developer.puter.com/tutorials/ideogram-api-pricing/) · [음악 라이선스](https://blog.dubspot.com/ai-music-licensing-explained-2026) · [맥 로컬 영상](https://lilting.ch/en/articles/ltx2-wan22-mac-local-video-gen) · [한국 업체](https://presenc.ai/research/korean-ai-llm-companies-2026) · [Karlo 종료](https://devtalk.kakao.com/t/kogpt-karlo-api-notice-end-of-support-for-kogpt-karlo-apis/139024)
