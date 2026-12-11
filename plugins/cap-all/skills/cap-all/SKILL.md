---
name: cap-all
description: Use when 붙어 있는 안드로이드 기기 여러 대의 화면을 한꺼번에 보고 비교해야 할 때 — "화면 다 찍어", "기기 전부 캡처", "폰·태블릿 같이 보여줘", "/cap-all". 한 대만이면 /cap-mob·/cap-pad. 붙어 있는 기기 전부 화면을 찍어 temporary/shots/ 에 떨구고 바로 본다. (안드로이드 기기 공용)
argument-hint: "[선택: 파일이름에 붙일 꼬리표 — 예: home, topbar]"
allowed-tools: Bash, Read
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /cap-all — 붙어 있는 기기 전부 화면 찍기

## 의도
붙어 있는 안드로이드 **붙어 있는 기기 전부** 화면을 찍어 저장소의 `temporary/shots/` 에 떨구고,
찍은 사진을 **곧바로 읽어** 무엇이 보이는지 말한다. 사용자가 사진을 옮겨 줄 필요가 없다.

## 실행

```bash
bash ${CLAUDE_SKILL_DIR}/shared/scripts/cap.sh all "$ARGUMENTS"
```

그리고 **출력에 찍힌 경로를 Read 로 전부 연다.** 찍고 끝내지 않는다 —
보려고 찍는 것이라 열지 않으면 아무 일도 안 한 것이다.

## 규칙 (한 곳에서 정해진다)
판별·깨우기·파일명·자리는 전부 `${CLAUDE_SKILL_DIR}/shared/scripts/cap.sh` 가 쥔다.
이 파일에는 그 규칙을 적지 않는다 — 두 곳에 적으면 한쪽만 고쳐진다.

- **기기 구분** — `ro.build.characteristics`(phone/tablet). 모델명 대조표가 없다.
- **화면이 꺼져 있으면 깨우고 찍는다.** 잠금이 걸려 있으면 잠금화면이 찍히고
  스크립트가 그 사실을 알린다 — 그때는 **기기를 풀어 달라고 말하고 다시 찍는다.**
- **파일명에 시각이 붙어 쌓인다** — `cap-mob·pad-<모델>-<꼬리표>-YYYYMMDD-HHMMSS.png`.
  고치기 전/후를 나란히 볼 수 있다.
- **자리는 `temporary/shots/`** — 통째로 비워도 안전한 한 자리(D-053).
  찍기 전에 `cap.sh` 가 그 저장소의 `.gitignore` 에 `temporary/*` 가 있는지 확인하고, 없으면 넣는다
  〔`${CLAUDE_SKILL_DIR}/shared/tools/ensure_temporary_ignored.sh` — 2026-10-29〕.

## 안 되면
- `✗ 붙어 있는 기기가 없다` → USB 를 꽂거나 `adb connect <ip>:<port>`.
- `✗ 한 장도 찍지 못했다` → 기기는 붙었으나 촬영이 막혔다. 화면 잠금·USB 디버깅 권한을 본다.
- `✗ adb 를 찾지 못했다` → Android SDK platform-tools 설치.
