---
name: make-video-avatar
description: 사진 한 장과 대사로 «말하는 사람» 영상(아바타·립싱크)을 만든다 — 모델을 고르고 견적을 받아 금액 승인을 받은 뒤 ElevenLabs 연결 도구로 만들고, 대사를 받아써 확인하고 기계 검사까지 한다. 과금이 있다(초당 약 500원 · 승인 없이는 생성이 막힌다). "말하는 아바타 만들어줘", "이 사진이 말하게 해줘", "립싱크 영상", "사람이 설명하는 영상", "가상 진행자", "아바타 영상" 요청에 쓴다. 사람이 나오지 않는 글자·사진·앱 화면 영상은 make-video-2d, 3D 는 make-video-3d, 찍은 영상 자르기는 make-video-edit 가 맡는다. (범용)
hooks:
  PreToolUse:
    - matcher: "mcp__.*ElevenLabs__creative_generate_video|mcp__.*ElevenLabs__creative_run_flow_nodes|mcp__.*ElevenLabs__creative_generate_in_flow"
      hooks:
        - type: command
          command: "python3 ${CLAUDE_SKILL_DIR}/tools/gate.py"
          timeout: 30
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

# /make-video-avatar — 묻고 · 견적 내고 · 승인받고 · 만들고 · 확인한다

**만드는 것** — 사진 속 사람이 대사를 말하는 영상 조각(mp4). 글자·자막·끝화면을 얹은 완성 영상은 6단계에서 make-video-2d 로 굽는다.
`E=~/.claude/skills/make-video-2d/engine` — 모델 고르기·금액 승인·목소리·결과 검사는 그 엔진의 것을 빌려 쓴다(그 스킬이 함께 있어야 한다).

> **과금이다.** 2026-10-29 실측(OmniHuman 1.5 · 1080p): 초당 약 970 크레딧 ≈ $0.35 ≈ 500원 · 7초 6,787 크레딧($2.47) · 만드는 데 장면당 약 6분.
> 2026-12-31 견적(생성 안 함 · 같은 모델 · 5초): 4,848 크레딧 · 서비스 표시 가격 $0.88 — 크레딧 양은 같고 달러 환산만 낮아졌다. 금액은 늘 그때의 견적으로 말한다.
> 값이 0원인 대안은 «사진 + 자막(말하는 사람 없이)»이다 — 승인 질문에 늘 함께 내놓는다.

## 순서

1. **묻는다**(채팅 객관식 한 번, 요청에 답이 있으면 묻지 않는다) — 누구 사진인가 · 대사 · 목소리 · 비율.
   - 사진은 **본인이거나 쓸 권한이 있는 사람**만. 실존 유명인·남의 얼굴로 만들지 않는다. 가상 인물이면 사진부터 만든다(그것도 과금 — make-video-2d 의 캐릭터 절).
   - 목소리 견본은 본인이나 사용 권한이 있는 목소리만 쓴다.
2. **`project.json` 을 쓴다** — 말하는 장면마다 실사 장면 하나.
   ```json
   { "name": "이름", "ratio": "9:16", "voice": { "name": "<voice_id>", "model": "elevenlabs-v4" },
     "scenes": [ { "type": "clip", "audio": true, "say": "대사",
                   "ai": { "kind": "avatar", "image": "사진.jpg", "seconds": 7 } } ] }
   ```
   `seconds` 는 대사 길이에 맞춘다(아바타 길이 = 소리 길이). 정본은 make-video-2d `references/project-schema.md`.
3. **모델을 고르고 견적을 낸다** — `node $E/ai.mjs choose <project.json>` → `node $E/ai.mjs plan <project.json>`.
   plan 표에 아바타는 `⚙ MCP 전용` 으로 찍힌다(공개 API 는 Pro 요금제 이상이라 엔진이 직접 부르지 못한다 · 402 · 2026-10-29).
   표 단가가 비어 있으므로 **연결 도구로 견적을 받는다(0원)**: 흐름을 만들고 사진과 같은 길이의 무음 소리(ffmpeg `anullsrc`)를 올려 영상 노드를 `estimate_only` 로 부른다 — 사진·소리 없이는 견적도 거절된다.
4. **금액 승인을 받는다** — AskUserQuestion 으로 «장면 · 길이 · 모델 · 크레딧 · 원화»를 보이고 묻는다. 선택지에 «첫 장면만» · «아바타 없이(사진 + 자막 · 0원)»를 넣는다.
   남은 크레딧은 API 키 권한이 없어 못 본다(401) — 그렇다고 말한다.
   승인되면 `node $E/ai.mjs run <project.json> <승인 코드>` — 승인된 작업이 지시서(`~/.cache/make-video-2d/mcp-pending.json`)에 적힌다.
   **지시서가 없으면 생성 도구 호출이 막힌다**(이 스킬의 머리말 훅 `tools/gate.py`).
5. **만든다** —
   1. 대사 소리를 먼저 만든다: `tools/tts.mjs` 의 `synth(say, { voice, model })`(받아쓰기 검증 포함). 단독 실행(`node tools/tts.mjs …`)은 Gemini 로 가므로 쓰지 않는다. 앞 0.4초 쉼 + 뒤를 무음으로 채워 장면 길이에 맞춘다(뒤 무음 동안 입은 닫혀 있다).
   2. ElevenLabs 연결 도구: `creative_create_flow` → 사진·소리 올리기(`creative_create_asset_upload` → PUT → `creative_finalize_asset_upload`) → `creative_get_model_guide('bytedance-omnihuman-v1.5')` 를 읽고 → 영상 노드에 두 재료를 잇고 실행 → `creative_get_flow_run_status` 로 끝날 때까지 기다린다 → plan 표의 출력 경로(`ai/avatar-<id>.mp4`)에 내려받는다.
   3. **같은 생성을 두 번 부르지 않는다** — 두 번 청구된다. 실패했으면 상태부터 읽는다.
   4. 대안 모델: `veed-fabric-1-fast`(싼 것) · `heygen-avatar4`(입 모양이 자연스러운 것).
6. **확인하고 넘긴다** —
   - 기계 검사: `node $E/tools/check_video.mjs <avatar.mp4> --seconds <초> --audio` — 종료 0 통과 · 1 실패 · 3 모름.
   - 대사 확인: `node $E/prep.mjs subs <avatar.mp4>` 로 받아써 대본과 견준다. 틀리면 다시 만들지 말고 먼저 보고한다(다시 만들면 또 청구된다).
   - 눈으로: 몇 장 뽑아 얼굴·입·손이 무너지지 않았는지 본다. 워터마크가 없는지 본다.
   - 조각만 원하면 여기서 전달한다. 자막·로고·끝화면을 얹으려면 같은 `project.json` 으로 make-video-2d 의 굽기(5절)로 넘어간다 — 장면의 `"audio": true` 가 원음을 쓰고 배경음을 낮춘다.
7. **과금을 보고한다** — 장부(`ai/ledger.json`)에 `krw: 0, note: "ElevenLabs 크레딧(MCP)"` 한 줄과 원화 환산(`usd × fx`)을 남기고, **예상 과금과 실제 과금을 함께** 보고한다.

## 지키는 것

〔금액 승인 없는 생성: `tools/gate.py`(머리말 훅 · 자체 시험 9건) — 지시서 없으면 종료 2 · 결과 영상: `check_video.mjs` 종료코드 · 대사가 맞는가: 받아쓰기 대조 · 얼굴이 자연스러운가·사진을 쓸 권한이 있는가: ⚠️ 미강제〕

- 영상에 AI 로 만든 사람이 나오면 올릴 때 SNS 의 «AI 생성» 표시를 켠다.
- 실제 사람 사진을 스킬 폴더·git 에 복사하지 않는다.
