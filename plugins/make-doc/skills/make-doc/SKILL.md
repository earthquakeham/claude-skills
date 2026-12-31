---
name: make-doc
description: 회의록·보고서·제안서·설명서·매뉴얼·해설 자료·블로그 글·홍보물·명세서·견적서 같은 문서를 만든다. 먼저 만들고 싶은 문서를 한 번 듣고 Claude 가 기획안 셋을 화면에 올려 고르게 하고(고칠 점을 받아 반복), 고른 안으로 종류·결과 형식(PDF·Word·PPTX·HTML·그림·엑셀)을 제안한 뒤, 개념 시각화 틀(핵심 문장 → 대상·추상화 → 정보 구조·그림체·동작 → 인코딩·강조·순서·톤 → 구현 도구)을 단계대로 적용한다. 문서 종류별 기본값을 먼저 채우고 바꿀 것만 묻는다. 앱 매뉴얼 PPTX(docs/manual 변경분 갱신·Revision History)·기술 해설 블로그 글(원문 확인·발행 후 확인, --audit 출처 감사)·앱·SW 개발비 견적서(수식 엑셀·0단계 질문)는 종류별 전용 절차(kinds/)로 쓴다. \"문서 만들어줘\", \"회의록 정리\", \"설명서 써줘\", \"보고서 만들어\", \"홍보 자료\", \"개념을 그림으로 설명\", \"매뉴얼 만들어줘\", \"사용자 가이드\", \"매뉴얼 업데이트\", \"블로그 써줘\", \"이 주제로 글 쓰자\", \"견적서 만들어줘\", \"개발비 산정\", \"이 앱 얼마 받아야 하나\", \"/make-doc\" 요청과 옛 이름 /make-manual·/make-blog·/app-estimate 요청에 쓴다. 영상은 make-video-2d, 이미 있는 docx·pdf·pptx·xlsx 파일 하나를 읽거나 고치는 일은 그 형식의 스킬, 품질이 중요한 발표 덱은 ppt-master 가 맡는다. (모든 프로젝트 공용)
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# 문서 만들기 — 개념을 그림으로 읽히게

## 이 스킬이 존재하는 이유

설명서·보고서 안에서 물리 개념·자연 법칙·알고리즘을 설명할 때, 그림의 «모양»(일러스트·차트·순서도)만 고르면 예뻐도 읽히지 않는다. 2026-11-19 대화에서 정리한 결론은 셋이다.

1. 그림 종류를 한 목록에 섞으면 기준이 섞인다(「일러스트」는 그림체, 「순서도」는 정보 구조). 축을 나눠 축마다 하나씩 고른다.
2. 모양 축 넷(정보 구조·그림체·동작·도구)만으로는 부족하다. 대상·추상화·인코딩·순서·톤이 «제대로 전달되는가»를 정한다.
3. 모든 축보다 앞서 **그림 한 장이 전달할 한 문장**을 정한다. 문장이 정해지면 나머지 축이 저절로 좁혀진다.

틀 전체와 예시는 `references/framework.md`, 문서 종류별 기본값은 `presets.json` 이 정본이다.

## 0. 화면 열기 · 화면 요청 처리 (2026-12-08 사용자: Contents 운영판에서 떼어 make-doc 자기 화면으로)

- **시작 (2026-12-09 사용자: 의견 듣기 → 기획안 고르기)**: 부르면 화면부터 열지 않는다.
  ① 인자가 없으면 채팅에서 «어떤 문서를 만들고 싶은지» 한 번만 묻는다(주관식 한 질문 — 누가 읽고 무엇을 하게 할 문서인지·떠오르는 내용·자료 위치를 편하게).
  ② 그 답(또는 처음부터 받은 인자)으로 큰 방향을 잡고 **서로 다른 기획안 셋**을 만든다. 셋은 독자·분량·형식·구성 중 하나 이상이 확실히 달라야 한다(같은 안의 말만 바꾼 셋 금지).
  ③ 기획안을 db `prep/pl_<에포크ms>` 에 `{tool:"make-doc", by:"claude", feedback:<들은 의견>, at, done:<시각>, plans:[…]}` 로 쓰고(`db_write`, 아티팩트 `MX5T6ECvFRX1DR4tppVXzC`), `open "https://claude.ai/artifact/MX5T6ECvFRX1DR4tppVXzC"` 로 화면을 연다. 채팅에는 «화면에 기획안 셋을 올렸다»와 세 안의 이름만 한 줄씩 적는다.
  - `plans[i]` 꼴: `{name, summary(한 줄), why, doc_type, formats[], audience, knowledge, medium, consume, length, lang[], abstraction, title, text[](목차·설명할 내용 한 줄씩), visuals[](그림으로 보일 개념 한 줄씩 · 2쪽에 1개 이하), refs[](읽을 자료 위치·링크)}`. 값은 전부 `presets.json` 의 `doc_types`·`criteria` 선택지 이름 그대로 쓴다(없는 이름은 화면이 버린다).
  ④ 사용자가 화면에서 하나를 고르면 그 안이 종류·형식·기획·내용 칸을 채운다. 고칠 점을 적고 «다시 받기»를 누르면 `[기획안]` 요청이 온다(아래). 마음에 들 때까지 반복한다.
  ⑤ 그 뒤 ② 종류/형식 → ③ 그림 → ④ 문서 다듬기 → 「문서 생성」으로 이어진다. 각 단계에서 「다음」을 누르면 Claude 가 미리 골라 채운다(`[그림 고르기]`·`[다듬기 고르기]`). 사용자는 보면서 고친다.
- 화면 원본은 `board/page.html`, 빌드는 `python3 ${CLAUDE_SKILL_DIR}/board/build.py`(presets.json 을 `DOCP` 로 넣어 `board/out/index.html`). 화면을 고치거나 presets.json 을 바꾸면 빌드한 뒤 같은 주소로 다시 게시한다(Artifact `url` 위 주소, capabilities db·comments·user).
- 화면 요청은 이 아티팩트의 db(collection `prep`)에 쌓이고 댓글로 세션을 깨운다. 받으면 그 문서에 먼저 `ack` 를 적는다.
  - ⚠️ 댓글 깨우기는 **클라우드 세션만** 된다(2026-12-09 실측 — 로컬 CLI 는 게시 결과 `wake: not_armed, no_address`). 로컬 세션에서 화면을 열 때는 채팅에 «화면에서 보낸 뒤 채팅에 `답했다` 입력»을 한 줄 덧붙이고, `답했다`를 받으면 `db_list prep` 으로 `ack` 없는 요청을 찾아 처리한다. 화면도 «보냈습니다» 옆에 같은 안내를 바로 보인다.
  - `[기획안]` (`prep/pl_<시각>` `{feedback, base, pick}`): `base` 문서의 `plans`(사용자가 고른 것은 `pick` 번째)와 `feedback` 을 반영해 새 기획안 셋을 같은 문서에 `plans:[…]` 로 적고 `done`. `base` 가 비었으면 `feedback` 만으로 ②처럼 새로 만든다. 고른 안을 바탕으로 하되 셋은 서로 달라야 한다.
  - `[문서 만들기]` (`prep/tl_make-doc_<시각>`): 1~4단계 답 — `doc_type`·`formats`·기획 일곱 축(`audience`·`knowledge`·`medium`·`consume`·`length`·`lang`·`abstraction`)·`title`·`text`·`refs`(줄마다 `{t, v}` — `link` 는 열어 읽고, `path` 는 그 자리에서 읽고 복사하지 않고, `ask` 는 그 설명대로 찾아 출처를 남긴다)·`order`·`tone`·`template`·`color`·`visuals[]`. 그 답을 `doc-spec.json` 에 옮기고 굽기부터 한다. `out: "~/Downloads"` 면 완성 파일을 그 폴더에 `YYMMDD-<제목>_<언어>.<형식>`(언어·형식 조합마다 한 파일, 같은 이름이면 `_v2`, 덮어쓰지 않음)으로 둔다. 끝나면 `{done: <시각>, result: "만든 것과 전체 경로 한 줄"}`.
  - `[그림 고르기]`·`[다듬기 고르기]` (`prep/ap_make_doc_<시각>`): 기획안·종류/형식(1~2단계) 내용을 종합해 `presets.json` 의 `criteria`·`material_fit`·`doc_types.<종류>`·형식이 받는 동작 안에서 고른다. 그림이면 `picks:[{i, message, material, structure, look, motion, emphasis, encoding(데이터 그래프일 때만), why}]`, 다듬기면 `doc:{order, tone, template, color, why}` 를 적고 `done`·`result`. 확정은 사용자가 화면에서 고쳐 「다음」·「문서 생성」으로 한다.
  - `[자료 찾기]` (`prep/fd_<시각>`, `q`): «내 자료 위치»(`prep/fav` items)·웹 순으로 3~8건을 `found:[{name, v, why}]` 로 적고 `done`. 파일은 옮기거나 복사하지 않는다.
  - `[경로 고르기]` (`prep/fp_<대상>_<시각>` `{target, dir}`): `python3 ${CLAUDE_SKILL_DIR}/tools/resolve_pick.py --finder dir|file`(Bash timeout 600000)로 Finder 창을 띄워 고른 경로를 `{done, paths:[...]}` 로 적고 `prep/fav` items 에 `{path, name, kind, at}` 로 더한다(있으면 건너뜀). 취소면 `paths: []`.
  - `[경로 찾기]`: `prep/fav` 를 내려받아 `resolve_pick.py --fav <파일>` 로 빈 path 를 채워 다시 쓴다.
- 게시·과금·삭제는 채팅에서 한 번 더 확인한다.
〔`tools/check_board.py` — out/index.html 의 DOCP 가 presets.json 과 다르면 위반·빌드 없음 모름 · 요청에 done 을 적었는지: ⚠️ 미강제〕

## 순서 (네 단계)

화면(make-doc 화면)과 채팅 질문이 같은 순서·같은 선택지를 쓴다. 정본은 `presets.json`(`steps`·`criteria`·`templates`·`visual_defaults`).

| 단계 | 정하는 것 | 단위 | 기록 |
|---|---|---|---|
| 1 기획안 | 채팅으로 들은 의견 → Claude 가 기획안 셋(화면) → 하나 고르기 · 고칠 점 적고 다시 받기(반복) → 고른 안의 기본 정보·제목·설명할 내용·그림으로 보일 개념·참고 자료를 다듬는다(옛 «내용» 단계). 참고 자료는 «내 자료 위치»에서 체크한 폴더·파일 + Claude 가 찾아 «쓰기» 누른 것. 그림 개념은 한 줄에 하나 = 시각물 하나, 상한 2쪽에 1개 | 문서 | `prep/pl_*` · `title`·`refs[]`·`visuals[].where` |
| 2 종류/형식·기획 | 고른 기획안이 미리 채운 값을 확인·고친다(2026-12-09 사용자: Claude 가 제안). 종류·형식과 옛 «기획» 일곱 축(독자 · 아는 정도 · 보는 환경 · 읽는 방식 · 분량 · 언어(여럿 가능 — 언어마다 문서를 따로 만든다) · 추상화)을 한 화면에서. 종류는 목적 하나로 나눈 여덟 가지: 회의록·기록 · 보고서 · 제안서·기획서 · 설명서·매뉴얼 · 해설·교육 자료 · 홍보물 · 명세서 · 견적서·계약서(영상이면 make-video-2d). 형식은 pdf · docx · pptx · html · png · xlsx(여럿 가능, 동작과 양식을 거른다) | 문서 | `doc_type`·`formats`·`doc.audience`·`knowledge`·`medium`·`consume`·`length`·`lang`·`abstraction` |
| 3 그림 | 시각물마다(화면은 탭 하나) 핵심 문장(기본은 개념 글 그대로) → 소재(그리기·데이터 그래프·실제 사진·회사 자료·AI 생성) → 정보 구조·그림체(소재에 맞는 것만, `material_fit`) → 동작 → 눈이 먼저 갈 곳 → 값을 보이는 방법(데이터 그래프일 때만) | 시각물 | `visuals[i].message`·`material`·`structure`·`look`·`motion`·`emphasis`·`encoding` |
| 4 문서 다듬기 | 순서·톤 · 양식(Canva 디자인 포함) · 색·글꼴 → 「문서 생성」으로 굽기·검증 | 문서 | `doc.order`·`tone`·`template`·`doc.style`·`checks` |

- 소재가 정해지면 그리는 방법은 Claude 가 고른다(2026-11-21 사용자: 도구 8가지는 구현 세부라 묻지 않는다) — 그리기 → SVG 직접·다이어그램, 데이터 그래프 → 차트 코드, 실제 사진 → 사진·캡처, 회사 자료 → 연결 자료, AI 생성 → make-video-2d `ai.mjs`(금액 승인 뒤). 입체는 그림체 «3D», 움직임은 «동작». Canva 는 양식 «Canva 디자인»일 때만.
- 종류를 고르면 3~4단계(그림·다듬기)가 그 종류 기본값(`doc_types`·`visual_defaults`)으로 채워진다. 바꿀 것만 고친다.
- 굽기·검증: 원본 → 결과 형식으로 굽고, 화면으로 열어 겹침·잘림·글자 깨짐·핵심 문장이 3초 안에 읽히는가, 단순화하다 사실이 틀어지지 않았는가를 본다.
- **묻는 법**(2026-11-20 사용자 · 2026-12-09 기획안이 먼저): 단계를 번호로 보이고 한 단계씩 묻는다 · 설명은 붙이지 않는다 · 가능하면 객관식(AskUserQuestion) · 선택지마다 고르는 기준 한 줄(`presets.json criteria` 그대로 — 기준 없는 선택지를 만들지 않는다) · 양식은 `templates` 를 그림으로 보여 고르게 한다(AskUserQuestion `preview` 에 blocks 를 글자 그림으로). 글로만 답할 수 있는 것(제목·설명할 내용·참고 자료)만 주관식이다.
- 한 단계 안의 질문은 한 번에 묶는다(최대 4개). 축 열 개를 하나씩 묻지 않는다.
- 시각화 요구가 형식을 정하는 경우(「직접 만져 보게 하고 싶다」 → html)는 형식만 4단계 뒤로 미룬다. 그때도 `formats` 를 적은 뒤에 굽는다.
- 브랜드 문서면 그 브랜드의 색·글꼴·로고를 스타일 토큰으로 쓴다(Contents 프로젝트는 설계서 「브랜드 시각 기준」).
- 언어가 여럿이면(`doc.lang` 목록) 같은 사양으로 언어마다 문서를 따로 만든다 — 파일 이름 끝 `_<언어>`(ko·en·ja), 그림 안 글자도 그 언어로 바꾼다. 한 파일에 여러 언어를 섞지 않는다(2026-11-20 사용자).
- 참고 자료(2026-11-20 사용자): `find` 가 있으면 그 글대로 더 찾아 쓴다. `link` 는 열어 원문을 읽고, `path` 는 그 폴더·파일을 읽고(폴더면 전체 목록을 먼저 훑는다 · 경로는 «관련 자리»로 기억만 하고 복사·업로드하지 않는다 — 필요할 때 그 자리에서 읽는다), `ask` 는 그 설명대로 찾아 쓸 만한 자료를 고른 뒤 고른 출처를 `doc-spec.json refs` 에 `link`·`path` 줄로 더한다. 읽지 못한 것은 보고한다.
- make-doc 화면에서 온 요청은 0절대로 처리한다 — 답이 이미 들어 있으니 빈 칸만 객관식으로 묻는다. 채팅으로만 진행하더라도 기획안 셋은 화면에 올려 고르게 한다(같은 순서·같은 선택지).

## 종류별 전용 절차 (kinds/)

문서 종류는 목적으로만 나눈다(2026-11-20 사용자: 기존 스킬과 무관하게 범용 기준으로). 옛 스킬 make-manual·make-blog·app-estimate 는 2026-11-20 사용자 결정으로 이 스킬 안으로 합쳤다. 1~4단계를 끝낸 뒤 아래 조건에 맞으면 그 절차 문서를 열어 그대로 쓰고 굽는다. 조건이 하나라도 다르면 일반 절차(아래 「굽는 법」)로 굽는다.

| 조건 | 절차 문서 | 그 절차만 하는 것 |
|---|---|---|
| 설명서·매뉴얼 + pptx + 프로젝트 저장소의 `docs/manual` (옛 `/make-manual`) | `kinds/manual/PROCEDURE.md` | 변경분 감지 · Revision History · 화면 캡처 · `${CLAUDE_SKILL_DIR}/shared/tools/build_manual.py` |
| 해설·교육 자료 + html + 블로그에 공개 (옛 `/make-blog`, `--audit` 포함) | `kinds/blog/PROCEDURE.md` | 원문 확인한 자료로만 쓰기 · 「이 글의 근거」 · 도해 검사(공용 `tools/figure/render.mjs`) · 게시 후 확인 |
| 견적서·계약서 + 앱·SW 개발비 견적 (옛 `/app-estimate`) | `kinds/estimate/PROCEDURE.md` | 0단계 질문(대체 제외 예외) · 작업별 시간 × 단가 수식 엑셀(`kinds/estimate/scripts/`) · 산출 기록 `docs/reference/app-estimate.json` |

- 옛 이름으로 불리면(「/make-manual」·「매뉴얼 업데이트」 등) 1단계 종류·2단계 형식을 그 조건으로 채운 뒤 나머지 빈 칸만 묻는다.
- 각 절차의 대체 제외 예외 게이트(견적 0단계 질문 등)는 생략하지 않는다.
- 프로젝트에 남긴 기록 파일 이름(`docs/manual/…`, `docs/reference/app-estimate.json`)은 바꾸지 않는다 — 이미 있는 프로젝트가 그 이름으로 이어 쓴다.

〔`tools/check_kinds.py` — 표의 절차 문서·도구 파일이 없거나 옛 스킬 경로(`skills/make-manual` 등)가 공용 문서에 남아 있으면 위반〕

## 공용 자료 (2026-11-21 사용자: 문서 만들기에 쓰는 도구·문서는 중복 없이 한 곳)

| 자리 | 무엇 | 쓰는 종류 |
|---|---|---|
| `presets.json` | 종류·형식·선택지·기준·양식·소재 맞춤표·기본 정보(작성자 기본 작성자) | 전부(make-doc 화면도 이것을 읽는다) |
| `references/framework.md` | 개념 시각화 틀(다섯 단계) | 전부 |
| `references/figure-system.md` · `tools/figure/render.mjs` | 그림 글자 배치 규약과 겹침·잘림·넘침 검사기(`selftest/`) | 그림이 든 모든 문서 |
| `references/content-standards.md` · `references/verification.md` | 근거 등급·인용 범위·출처 검증 절차 | 출처를 다는 모든 문서(해설·보고서·제안서) |
| `kinds/*/PROCEDURE.md` | 그 종류만의 추가 절차 | 조건에 맞는 종류만 |

| `tools/style/` (`styles.mjs`·`render.mjs`) | 그림체 20가지를 AI 없이 그리는 도구 — 장면 하나를 점 목록으로 정의하고 그림체마다 색·선·필터·투영(3D·아이소메트릭은 자체 투영 엔진)만 바꾼다. 사진·캡처는 실물을 `--image` 로 넣는다 | 그림 소재 «그리기»·«회사 자료» |

- **흰 바탕**(2026-11-21 사용자: 출력을 고려해): 모든 문서·그림은 흰 바탕이다. 어두운 화면 모드·색 바탕 전체 칠을 넣지 않는다. 〔`check_spec.py` — 결과 html 에 어두운 화면 모드 위반, `outputs` 없음 모름 · `tools/style/render.mjs --selftest` — 화면 전체를 덮는 색 바탕 위반 · pdf·docx·pptx 바탕색: ⚠️ 미강제〕
- **기본 정보**: 모든 문서 첫 장(머리말)에 작성자·작성일·판·상태를 보인다. 작성자 기본값은 `presets.json meta.author`. 〔`check_spec.py` — 빈칸 모름, 작성일 꼴 틀림 위반〕

## 형식 거르기

| 형식 | 고를 수 있는 동작 | 시각물 넣는 법 | 함정 |
|---|---|---|---|
| pdf | 정적 | SVG 는 벡터 그대로, 사진은 300DPI | 한글 글꼴을 파일에 심는다 |
| docx | 정적 | 그림(PNG 300DPI) · 고칠 도형이 필요하면 SVG | 편집용인지 보기용인지 먼저 정한다 |
| pptx | 정적 · 순서대로 등장 · 움직임 | 그림 · 슬라이드 도형 | 한 장에 메시지 하나 |
| html | 정적 · 순서대로 등장 · 움직임 · 눌러 보기 · 값 바꿔 보기 | 인라인 SVG · 캔버스 · 차트 | 흰 바탕만(어두운 화면 모드 넣지 않음) |
| png | 정적 | 그대로 | 인쇄면 300DPI, 화면이면 2배 |
| xlsx | 정적 | 표·차트(엑셀 안) | 숫자는 수식으로 남긴다 |

〔`tools/check_spec.py` — 형식이 못 받는 동작을 고르면 위반〕

## 굽는 법

- 원본은 **HTML + 인라인 SVG** 하나로 쓴다. 다이어그램(순서도·상태도·시퀀스도)도 SVG 로 직접 그린다(이 맥에는 Mermaid·Graphviz 가 없다 — 설치하지 않는다).
  - archify 와 블라인드 비교(2026-12-05 · 같은 개념 3개 · 5개 잣대): 손 SVG 74 : archify 37, 세 개념 모두 손 SVG 승. archify 는 회색 바탕·고정폭 한글·제목 없는 SVG 내보내기·약 3pt 글씨로 문서 그림에 맞지 않았다. 문서 그림은 손 SVG 로 그린다. archify 는 눌러 보는 HTML 그림이나 코드 구조 진단이 따로 필요할 때만 `/archify` 로 쓴다.
- pdf · png: playwright 로 원본 HTML 을 굽는다(`<작업 폴더>/.venv/bin/python` 의 playwright, PNG 는 device_scale_factor 3). 브라우저는 `chromium.launch(channel="chrome")` 로 설치된 Chrome 을 쓴다 — venv 의 playwright 판이 찾는 내장 브라우저가 없어 기본값으로는 실패한다(2026-12-05 확인 · `tools/*/render.mjs` 도 같은 방식).
- docx: `docx`, pptx: `pptx`(claude.ai 동기화 판 스킬) 를 불러 만들고, 시각물은 위 PNG·SVG 를 넣는다. 확인용 PDF 는 `soffice --headless --convert-to pdf`.
- html: 그대로 결과다. 남에게 보일 문서면 Artifact 로 게시를 제안한다.
- 글꼴: 한글은 설치된 Gothic A1 · 나눔명조 중에서 고른다(`fc-list :lang=ko`).

## 남기는 것

문서 폴더 하나에 아래를 둔다. 자리는 1단계에서 사용자와 정한다 — 프로젝트에 `docs/reports` 같은 표준 자리가 있으면 그곳.

| 파일 | 내용 |
|---|---|
| `doc-spec.json` | 위 표의 모든 결정(검사 대상) |
| `src/` | 시각물 원본(SVG·HTML·데이터 CSV). 결과를 다시 뽑을 때 여기서 뽑는다 |
| `<이름>.<형식>` | 결과물 |

- 데이터·인용에는 출처를 적는다(`visuals[i].source_note`). AI 로 만든 그림은 상업 사용권을 적는다(홍보물).
- 임시 렌더·캡처는 세션 스크래치패드에 만들고 끝나면 지운다.

`doc-spec.json` 꼴:

```json
{"doc_type": "설명서·매뉴얼", "formats": ["pdf"], "template": "steps", "title": "…", "pages": 6,
 "meta": {"author": "작성자", "date": "2026-11-20", "version": "v1.0", "status": "초안"},
 "doc": {"audience": "일반인", "knowledge": "처음", "medium": "모니터", "consume": "정독", "length": "보통", "lang": ["한국어"], "abstraction": "직관(비유)",
         "order": "전체 → 부분", "tone": "친근·유쾌", "style": {"palette": "…", "font": "Gothic A1", "line": "2px", "icon": "라인"}},
 "visuals": [{"id": "v1", "where": "2쪽 원리", "message": "폰을 떨어뜨린 것과 사람이 떨어진 것은 신호 모양이 다르다",
              "structure": "비교", "look": "도식", "motion": "정적", "encoding": ["위치·길이", "색"],
              "emphasis": "표시", "emphasis_note": "낙마 파형의 정지 구간", "material": "데이터 그래프", "alt": "…", "source": "src/v1.svg", "source_note": "phyphox 실측 2026-11"}],
 "checks": {"viewed": "2026-11-20 PDF 를 열어 3쪽까지 확인"}}
```

## 검사

```bash
python3 ${CLAUDE_SKILL_DIR}/tools/check_spec.py <doc-spec.json>   # 0 통과 · 1 위반 · 3 모름(빈 칸·화면 확인 안 함)
python3 ${CLAUDE_SKILL_DIR}/tools/check_spec.py --selftest
python3 ${CLAUDE_SKILL_DIR}/tools/check_kinds.py              # 종류별 절차 온전·옛 스킬 경로 없음 0 · 1 위반 · 3 모름
```

〔`check_spec.py` — 없는 양식·고른 형식을 받지 않는 양식, 형식·동작 충돌, 핵심 문장 없음·두 문장, 대체 글 없음, 원본 파일 없음, 시각물이 2쪽에 1개를 넘음은 위반 · 문서 공통 칸 빈칸, 화면으로 본 기록(`checks.viewed`) 없음은 모름 · 핵심 문장이 3초 안에 읽히는지·사실이 틀어지지 않았는지는 사람 눈: ⚠️ 미강제〕

완료는 `check_spec.py` 종료 0 과 결과물을 화면으로 연 확인이다. 종료 3 이면 남은 칸을 보고하고 끝내지 않는다.
