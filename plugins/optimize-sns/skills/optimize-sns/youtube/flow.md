# 유튜브 채널 — 점검하고 · 고치고 · 검증하고 · 끝낸다

인스타 절차(`instagram/flow.md`)와 같은 판정 규칙을 쓰고, 순서와 다른 점은 이 문서가 정본이다. 점검표 `youtube/catalog.json` · 검사 `tools/check_sns.py youtube` · 진행표 `youtube/state/<계정>.json`.

## 완료 기준

```bash
python3 ${CLAUDE_SKILL_DIR}/tools/check_sns.py youtube done <계정>
```

종료 0 이 완료다. 판정 규칙(status 뜻, 종료 1·3 처리, 보류는 사용자 결정으로만)은 `instagram/flow.md` 「완료 기준」·「4 점검」의 status 표와 같다.

## 한 번 실행의 순서

계정이 여러 개면 0단계는 한 번, 1~8단계는 계정마다 한다. 운영판 세팅 화면 한 칸을 채우는 단계를 옆에 적었다.

| 단계 | 하는 일 | 끝나는 조건 | 채우는 칸 |
|---|---|---|---|
| 0 조사 | `check_sns.py youtube catalog`. 종료 3 「월간 조사 날짜 지남」이면 SKILL.md 「월간 갱신」대로 조사부터 | 종료 0, 또는 종료 3 을 사용자가 승인 | 항목 줄 |
| 1 로그인 칸 | 프로젝트에 있으면 `python3 production/tools/check_env.py`. 그 계정 줄이 「?」면 사용자가 `.env` 에 직접 적게 안내(SKILL.md 「로그인 정보」) | 그 계정 줄이 없음, 또는 안내함 | 보고서 「로그인 칸」 |
| 2 대상 확인 | 계정·소유자·Metricool 브랜드를 AskUserQuestion 한 번으로. 타인 계정은 소유자 동의(`instagram/flow.md` 2단계 규칙) | 사용자 답 | |
| 3 진행표 | `check_sns.py youtube init <계정> --brand <Metricool 브랜드 이름> --design-from <같은 브랜드 인스타 계정>` | 진행표에 brand·design 있음 | 브랜드 줄 · 설계서 |
| 4 로그인·점검 | 사용자가 로그인. 점검표 `where: web` 항목을 모두 읽어 status·value 를 적는다. `where: app` 은 읽지도 묻지도 않는다 | `unknown` 없음 | 항목 × 계정 칸 |
| 5 제안 | 승인 카드(현재 값 → 바꿀 값 · why · 근거 등급). 순서 growth → automation → safety → hygiene | 사용자 답 | |
| 6 적용·검증 | 웹에서 바꾸고 다시 열어 읽는다. 맞을 때만 `verified: true` | 승인 항목 모두 처리 | 항목 칸(적용) |
| 7 Metricool | `metricool/flow.md` 「연결」. 끝나면 `getBrandSettings` 를 읽고(결과를 `temporary/ops-board/metricool.json` 에 저장하고, 프로젝트에 있으면 `python3 production/tools/metricool_sync.py ingest temporary/ops-board/metricool.json`), 진행표 `metricool` 을 `{"status":"ok","note":"<날짜> getBrandSettings: <브랜드>(<번호>) youtubeData=<표시 이름>"}`, `automation.metricool_link` 를 같은 note 의 pass 로 | metricool ok 또는 skipped | 연동 표 · 자동화 줄 |
| 8 앱·계정 확인 | 연결된 앱은 구글 계정 웹(myaccount.google.com → 보안 → 타사 연결)에서 Metricool 이 있는지 읽는다. 2단계 인증(`yt_2fa`)과 전화 인증(`yt_feature_eligibility`)은 비밀번호·코드가 필요해 사용자 몫(`user_only`)이다. 화면은 내가 읽고 켜는 것만 사용자가 한다. 계정 상태는 YouTube 스튜디오 → 채널 위반 표시가 없음을 읽는다 | 자동화 네 줄 unknown 없음 | 자동화 줄 |
| 9 완료 | `done` 종료 0. 요청한 계정이 다 끝나면 SKILL.md 「현황 보고서」 | 종료 0 또는 사용자 보류 결정 | 요약 카드 |

## 인스타 절차에서 쓰지 않는 것

- 계정 센터(`accounts_center`) 단계: 유튜브는 YouTube 스튜디오(studio.youtube.com)에서 한다.
- 하이라이트·고정 게시물 구성안: 대신 홈 탭(예고편·추천 동영상·섹션)이 같은 역할이다. 맞는 영상이 없으면 `handoff`.

## 유튜브만의 주의

- 진행표 파일 이름은 `@` 뺀 핸들이다.
- 이름·핸들은 14일에 두 번까지 바꿀 수 있고, 인증 배지가 있는 채널은 이름을 바꾸면 배지가 사라진다. 카드에 이 두 가지를 적는다.
- 점검표 초안(2026-11-12)은 공식 도움말만 보고 만들었다. 채널 설명 1000자 한도, 댓글 관리·권한의 웹 경로는 첫 채널 화면에서 확인해 점검표를 고치고 `status: unconfirmed` 를 지운다. 〔`check_sns.py youtube catalog` — 화면 미확인 항목 모름〕
- 업로드 기본설정은 브라우저 업로드에만 적용된다(공식). Metricool 게시에도 적용되는지는 첫 예약 게시 뒤 그 영상의 값으로 확인한다.
- 타인 계정(ExampleC)은 비밀번호를 받지 않고 채널 권한 초대로 들어간다.
