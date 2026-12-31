# project.json — 영상 한 편의 설정

견본: `samples/demo/project.json`. 경로는 **project.json 이 있는 폴더 기준**(절대 경로도 된다).

```json
{
  "name": "261017-공방-신상소개-쇼츠_Kor",   // H1.6.5 틀(YYMMDD-<자료명>_<언어>) · 날짜 없이 적으면 render 가 오늘 날짜와 "_Kor" 를 붙인다
  "lang": "Kor",                             // 화면 글의 언어 — 파일 이름 꼬리
  "languages": ["Kor", "Eng"],                // 기획에서 고른 언어 전부 — 언어마다 project.json 한 벌(apply_plan --lang) · verify ⑨ 「언어 벌」
  "code": "A3-C3-D2-E3-H5-J2-G1-L1-I1-B1-K2-F1",   // 모양 코드 A~L — 빠진 항목은 C(분위기)의 기본값 · 글자는 묶음 순서(A 형식 · B 첫 장면 · C 분위기 · D 색 · E 글꼴 · F 사진 틀 · G 장식 · H 자막 · I 자막 글씨체 · J 전환 · K 속도 · L 끝화면 · 2026-10-19)
  "plan": { "answers": {…}, "status": {…}, "visual": ["…"], "scenesConfirmed": true },   // 기획서 → apply_plan · 없으면 본 굽기 거부
  "target": 30, "rules": { "noHype": true, "noPrice": false },   // apply_plan 이 채운다 — verify ⑨ 가 본다
  "inboxMedia": [ { "file": "…", "kind": "image", "focus": {…} } ],   // 받는 폴더의 내 사진·영상(초점 자동)
  "ratio": "9:16",                          // 9:16 · 1:1 · 4:5 · 16:9
  "safe": true,                             // 세로 앱 안전영역(기본: 영상이면 켬)
  "safeMargins": true,                      // 엄격한 세로 안전 여백 — 위 12%·아래 18%(인스타·릴스 UI 띠)에 글·말풍선·고지가 들어가면 render 배치 검사가 실패한다. 없으면 경고만(옛 프로젝트 영향 없음)
  "palette": { "accent": "#2f6b4f" },       // D6 또는 덮고 싶은 색 토큰(core.css :root 이름)
  "brand": { "name": "…", "logo": "logo.png", "logoMono": "logo-mono.png", "tagline": "…" },
  "contact": { "link": "https://…(QR 끝화면 L5·L6·L7)", "offer": { "head": "…", "sub": "…" }, "lines": [ { "icon": "pin", "size": "big", "text": "…" }, "---" ], "cta": { "icon": "dm", "text": "…" },
               "cta2": { "icon": "phone", "text": "…(L20 두 단추)" }, "tags": ["…(L18 해시태그)"], "review": { "text": "…", "by": "…(L16)" }, "icons": [ { "icon": "dm", "text": "…(L13 — 없으면 cta·전화·핀 줄에서 찾는다)" } ] },
  "notices": [ { "text": "※ …", "scenes": ["compare", "grid"] } ],   // 끌 수 없다 · "*" = 전 장면
  "music": { "file": "music-cat-walk.m4a", "start": 0 },              // 이름 → 엔진 곡 · 음악 폴더 곡 순으로 찾는다 · 또는 경로 + "license"·"title"·"author"(license 필수) · false = 없음
  "narration": false, "voice": { "name": "Leda", "pitch": 1.06, "mustHear": [] },
  "sfx": true,
  "references": [ { "source": "https://…", "text": "그 사례에서 본 문구" } ],  // 모방 검사용
  "stillScene": 0,                          // A4(사진 1장)일 때 몇 번째 장면을 찍나
  "characters": [ { "id": "mina", "prompt": "…", "poses": ["정면 미소", "손 흔들기"] } ],   // 과금 — 장면에서 "char:mina:0"
  "music": { "ai": { "prompt": "밝은 어쿠스틱 30초" } },                                    // 과금 — Lyria
  "scenes": [ … ]
}
```

## 장면 열 가지

공통 칸: `caption`(자막) · `dur`(초 — 없으면 화면 글 읽는 시간으로 계산) · `say`(내레이션 켰을 때) · `id`(고지 지정용) · `overlap`.

| type | 칸 | 쓰임 |
|---|---|---|
| `title` | `kicker` `head` `sub` `latin` `chip` `logo`(false 로 숨김) `logoSize` `big` | 첫 장면·표지 |
| `kinetic` | `words`: ["…", {"text":"…","hl":true}] `step` | 큰 글자가 하나씩 — 첫 2초 훅 |
| `image` | `src` `focus`{x,y,zoom,from} `fit`(contain) `aspect`(가로/세로 — 넓은 문서·표 조각은 틀을 그 비율로) + 머리글 | 사진 한 장 · 켄 번스 |
| `compare` | `before` `after` `labels`[전,후] `revealAt` + 머리글 | 전·후 닦아 보이기 |
| `grid` | `items`[{src,label,focus}] `cols` `tileRatio` + 머리글 | 모음·선택지 |
| `list` | `items`["…"] `marks` `step` + 머리글 | 강점·순서·특징 |
| `stat` | `value` `prefix` `suffix` `from` `countFor` `kicker` `head` `sub` | 숫자 올라감(근거 있는 숫자만) |
| `quote` | `text` `by` | 후기·한마디 |
| `clip` | `src`(mp4·mov) `from` `to` `audio`(원음) `volume` `full`(false = 칸 안) + 머리글 | 실사 |
| (모든 장면) | `tag`: {n, text} | 장면 위 «N편 · 주제» 머리 — **선택**. 그 영상이 원할 때만 적는다(검사가 요구하지 않는다) |
| `outro` | `head` `sub` | 끝화면 — 생김새는 H(contact·logo·cta)가 정한다. 없으면 자동으로 붙는다(L4 제외) · L5(QR)는 `contact.qr.name`(이름) · `contact.qr.lines`(연락 줄 — 전화·메일 아이콘 `phone`·`mail`)를 함께 보인다 · 위 작은 로고는 `badge: false` 로 끈다 |
| `split` | `left`/`right`: {src,label,focus} `dir`(h·v) + 머리글 | 나란히 두 장 |
| `collage` | `items`[{src,label}] (최대 5) + 머리글 | 기울어진 사진 쌓기 |
| `chart` | `bars`[{label,value,hl}] `unit` + 머리글 | 막대가 자란다(근거 있는 숫자만) |
| `screen` | `src`(긴 캡처) `device`(phone·laptop) `scroll`(false 로 멈춤) + 머리글 | 앱·웹 화면 |
| `timeline` | `steps`[{when,text}] `step` + 머리글 | 단계·순서 |
| `character` | `poses`[그림 또는 "char:id:n"] `swap`(초) `bubble` `side`(left) `cutout`(false 로 배경 유지) `bg`(배경 그림 경로 — 장면 전체에 cover 로 깐다) + 머리글 | 캐릭터 — 배경은 Vision 으로 지운다. `bg` 가 있는데 배경을 못 지웠으면 «모름»(흰 상자) |
|  | `bubble` 의 `\n` 은 줄바꿈이다(한 줄 9~10자). `safeMargins` 세로에서 말풍선은 얼굴 오른쪽 위, 폭 44vmin 까지 펴지고(2026-11-08: 폭을 안 주면 캐릭터 상자 남은 폭에 갇혀 한 낱말씩 접혔다), `tag` 가 있는 장면은 머리글이 22vh 로 내려오며, `bg` 가 있으면 캐릭터가 내용 칸 바닥에 선다(공중에 뜨지 않게) | |

## 무료 손질 칸 (맥 안 · 과금 0)

| 장면 | 칸 | 하는 일 |
|---|---|---|
| `image`·`compare`·`grid`·`collage` | (안 적으면 자동) `focus` | 얼굴 → 주목 영역 순으로 초점을 잡는다(macOS Vision) |
| `image` | `cutout: true` | 배경을 지운다(macOS 14+ · 못 하면 «모름») |
| `clip` | `stabilize: true` | 흔들림 보정(vidstab) |
| `clip` | `cutSilence: true` | 말 없는 구간(0.6초+)을 잘라낸다 — 소리·영상 함께 |
| `clip` | `reframe` | 화면 비율이 다르면 **기본 켬** — 피사체를 따라 자른다. `false` 면 가운데 |
| `clip` | `subtitles: true` · `lang` | 말소리 → 자막(whisper) — 지금 말하는 낱말을 강조 |
| `clip` | `captions: [{from, to, text}]` | **시각 자막**(2026-11-08) — 샷 대본의 자막을 장면 시작 기준 `from`~`to` 초에만 띄운다. 있으면 `caption` 은 안 그린다 |
| 모든 장면 | `sfx: [{file, at, volume?, license?}]` | **장면 효과음**(2026-11-08) — 공통 창고 `production/common/sfx/` 의 파일을 장면 시작 `at` 초에 섞는다. 파일이 없으면 render 가 멈춘다. manifest `sfx[]` 에 기록 |
| `clip` | `audio: true` · `denoise: true` · `volume` | 원음을 싣고 잡음을 줄인다 |

## 과금 칸 — `ai.mjs plan` → 승인 → `run` 뒤에만 굽힌다

| 자리 | 칸 | 결과 |
|---|---|---|
| 장면(`image`·`clip` 등) | `"ai": { "kind": "image"\|"video", "prompt", "model"?, "refs"?, "image"?, "seconds"?, "resolution"?, "aspect"? }` | `src` 를 채운다 |
| `grid`·`collage` 항목 · `split` 좌우 | 같은 `"ai"` | 그 항목의 `src` |
| 최상위 `characters` | `id` `prompt` `poses`[] `model`? `tier`? · **`sheet: false`**(사진형 가상 인물 — 같은 사람·같은 구도에서 `poses` 의 한 곳만 바꾼다 · 전·후 시뮬레이션용) · `same`(바꾸지 않을 것 지시문) · `aspect` | 첫 자세를 참조 그림으로 나머지를 만든다(같은 사람) · 장면 `src`·`before`·`after`·`items[].src`·`poses` 에서 `"char:<id>:<n>"` 으로 부른다 |
| 최상위 `music.ai` | `prompt` `model`? | 배경음 — 라이선스는 catalog 에서 |
| `narration: true` | 장면 `say` | 목소리 — 승인 기록이 있어야 render 가 부른다 |
| 장면 `voice`: {name, pitch} | 그 장면만 다른 목소리(캐릭터마다) — 없으면 프로젝트 `voice` | 2026-11-08 |

`model` 을 안 적으면 **등급**으로 정한다 — 장면 `"tier"` > project `"aiTier": {"image"|"video"|"voice"|"music"|"avatar": "quality"|"cheap"|"value"}` >
키 파일 `MV_<종류>_TIER` > `value`. 등급표는 `node engine/ai.mjs tiers`. 결과는 `<project>/ai/` 에, 쓴 돈은 `ai/ledger.json` 에.
AI 결과가 쓰인 장면에는 «AI로 생성» 고지가 저절로 붙는다.

머리글 = `kicker`(작은 윗줄) · `head`(제목) · `sub`(설명). 줄바꿈은 `\n`.
아이콘: `pin` `subway` `parking` `phone` `dm` `web` `clock` `heart` `sparkle`.

## 쓴 곡 보관

음악이 들어간 영상을 구우면 그 곡이 `~/Music/make-video-2d/` 로 복사되고 `licenses.json` 에 출처·라이선스·`usedIn`(쓰인 영상)이 적힌다.
다른 자리로 바꾸려면 환경변수 `MAKE_VIDEO_MUSIC`. 라이선스 없는 곡은 남기지 않는다(verify ⑥ 실패).

## 길이 계산

장면 길이 = max(종류별 최소, 0.8 + 글자수/6 + 0.6 + 항목 보정, 말 길이). 장면끼리 0.35초 겹친다.
**문구를 줄이면 영상이 짧아진다** — 길이가 목표보다 길면 장면을 빼거나 글을 덜어낸다(`dur` 로 누르지 않는다 — 못 읽는다).

## 2026-10-29 추가 — 종류·참고 영상

| 칸 | 값 | 누가 쓰나 |
|---|---|---|
| `kind` | 홍보·광고 · 앱·서비스 소개 · 설명·교육 · 이야기·감성·브이로그 | apply_plan(답 kind) |
| `reference` | `{ source, follow: ["length"·"pace"·"subtitle"·"narration"·"color"·"palette"·"font"·"layout"], values: {…} }` — refscan·refstill 의 suggestions 중 사용자가 고른 것 | Claude(3단계) |
| `template` | `{ id, name, skeleton: [{ type, role, layout, sec }], refs: [url] }` — 고른 템플릿(templates.json)의 전개. 장면 구성의 뼈대 | apply_plan(기획 `templates`) |
