---
name: make-tester-guide
description: 앱 내부 테스터(안드로이드 Play 내부 테스트 · 아이폰 TestFlight)에게 «참여 → 설치 → 업데이트» 방법을 알려 주는 안내서 PDF 2종을 만든다. 공용 원본 1벌에 프로젝트 값만 채우고, 화면 그림은 실기기 캡처로 넣는다. "테스터 안내서", "테스트 참여 방법 문서", "TestFlight 설치 안내", "내부 테스트 설명서" 요청에 쓴다. (앱 프로젝트 공용)
argument-hint: "[선택: android | ios | all (기본 all)]"
allowed-tools: Bash, Read, Write, Edit, AskUserQuestion
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /make-tester-guide — 내부 테스터 참여 안내서(PDF · 안드로이드/아이폰)

## 의도
테스터는 개발자가 아니다. «링크를 열면 끝»이 아니라 **계정 확인 → 참여 → 설치 → 업데이트 → 막힐 때**를
화면 그림과 함께 순서대로 보여 줘야 한다. 절차(Play 스토어·TestFlight 화면)는 앱마다 같고 다른 것은
앱 이름·링크·문의처뿐이다 → **원본 1벌 + 프로젝트별 빈칸**. 화면이 바뀌면 원본 한 곳만 고친다.

## 자리 (한 곳에서 정해진다 — 여기에 다시 적지 않는다)
| 무엇 | 어디 |
|---|---|
| 원본(글·구성) | `${CLAUDE_SKILL_DIR}/shared/scripts/tester-guide/android.html` · `ios.html` |
| 실행부(빈칸 채우기·PDF 인쇄) | `${CLAUDE_SKILL_DIR}/shared/scripts/tester-guide/build.py` — 사용법은 파일 머리말 |
| 프로젝트 값 | `<루트>/docs/manual/tester-guide.json` |
| 실기기 캡처 | `<루트>/docs/manual/shots/tester/<이름>.png` — 이름은 원본의 `{{SHOT:이름}}` 그대로 |
| 산출물 | `<루트>/docs/manual/<YYMMDD>-테스터안내서-<안드로이드\|아이폰>_v<판>_Kor.pdf` (+ 같은 이름 .html) — 날짜는 만든 날(H1.6.5 v3.10) |

## 절차
1. **값 채우기** — `docs/manual/tester-guide.json` 이 없으면 만든다. 값은 짐작하지 않고 실물에서 읽는다:
   - `android_join_link` — Play 콘솔 › 테스트 › 내부 테스트 › 테스터 탭 «링크 복사»(또는 프로젝트 배포 이력).
   - `ios_invite_note` — TestFlight 그룹 이름·자동 배정 여부(App Store Connect API `betaGroups`).
   - `app_name` · `contact` · `icon`(앱 아이콘 경로) · `guide_version`.
2. **실기기 캡처** — 원본의 `{{SHOT:이름}}` 목록을 하나씩 찍는다. ⚠️ **사용자가 손을 움직이는 절차라
   한 단계씩**(전역 규칙 4단계 이상) — 「이 화면을 띄워 주세요」 → 찍기 → 확인 → 다음.
   - 안드로이드: USB 디버깅으로 연결된 폰 → `bash ${CLAUDE_SKILL_DIR}/shared/scripts/cap.sh phone <이름>` → 찍힌 파일을
     `shots/tester/<이름>.png` 로 옮긴다.
   - 안드로이드는 화면 넘기기도 맥에서 한다 — `adb shell uiautomator dump` 로 요소 경계를 읽고 `adb shell input tap`.
     ⚠️ **동의 버튼은 누르지 않는다**(Play 안내 「확인」·초대 「Accept invite」) — 사용자가 누른다.
   - 아이폰: **맥의 「iPhone 미러링」**(macOS 15+)으로 화면을 넘기고 창을 찍어 폰 화면만 잘라 쓴다
     (Spotlight 는 미러링의 ⌘3, 홈은 ⌘1). USB `idevicescreenshot` 은 iOS 17+ 에서 잘 안 잡힌다(2026-10-14 실측).
     ⚠️ 미러링에 키 입력을 보낼 때 창이 앞에 있지 않으면 글자가 맥의 다른 앱으로 샌다 — 보내기 직전 활성화.
   - 초대 메일 그림은 싣지 않는다 — 테스터마다 메일 앱이 달라 한 장이 오히려 헷갈린다(메일 제목·버튼 이름을 글로).
   - 찍은 그림은 **반드시 열어 본다** — 개인 정보(전화번호·다른 앱 알림·실명 주소)가 보이면 다시 찍거나 가린다.
     이메일·전화번호 글자 칸은 자동으로, 프로필 사진·이름·다른 앱 목록은 눈으로 보고 흐리게 가린다.
3. **굽기** — `python3 ${CLAUDE_SKILL_DIR}/shared/scripts/tester-guide/build.py <루트> [android|ios|all]`
   - 종료코드 **0 = 완성 · 2 = 캡처 빠짐(붉은 «캡처 필요» 상자) · 1 = 설정 누락/인쇄 실패.**
   - **2 인 PDF 는 배포하지 않는다.** 빠진 이름을 보고 2단계로 돌아간다. 〔build.py 종료코드〕
4. **확인** — PDF 를 이미지로 떠서(`pdftoppm -r 45 -png`) 모든 쪽을 눈으로 본다. 그림이 쪽 사이에서
   잘리거나, 캡처와 설명이 어긋나면(버튼 이름이 다르면) 원본 글을 고친다 — 화면이 진실이다.
   - 문체: `python3 ${CLAUDE_SKILL_DIR}/shared/tools/check_ai_tells.py --skip bold <pdf…>` 종료코드 0. 버튼·화면 문구는 굵게 쓰므로 볼드 한도만 끈다.
     1이면 원본 글을 고친다(R_Writing_Style — 버튼·화면 문구 인용은 큰따옴표 하나, 이모지 대신 "주의:", 단계 번호는 1. 2.). 2(모름)는 통과가 아니다 〔check_ai_tells.py 종료코드〕
5. **공유** — 어디에 올릴지(커뮤니티 글·메일·문자)는 사용자에게 묻는다(외부 게시).

## 하지 않는 것
- 원본(`${CLAUDE_SKILL_DIR}/shared/scripts/tester-guide/*.html`)을 프로젝트 사정으로 고치지 않는다 — 프로젝트 차이는 json 값으로만.
  원본을 고치면 모든 프로젝트 안내서가 바뀐다(그것이 의도일 때만).
- 캡처 없이 «완성»이라 하지 않는다(종료코드 2).
- 테스터 목록·링크를 콘솔에서 바꾸지 않는다 — 읽기만 한다.
