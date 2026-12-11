# 틱톡 계정 — 점검하고 · 고치고 · 검증하고 · 끝낸다

인스타 절차(`instagram/flow.md`)와 같은 판정 규칙을 쓰고, 순서와 다른 점은 이 문서가 정본이다. 점검표 `tiktok/catalog.json` · 검사 `tools/check_sns.py tiktok` · 진행표 `tiktok/state/<계정>.json`.

## 완료 기준

```bash
python3 ${CLAUDE_SKILL_DIR}/tools/check_sns.py tiktok done <계정>
```

종료 0 이 완료다. 판정 규칙(status 뜻, 종료 1·3 처리, 보류는 사용자 결정으로만)은 `instagram/flow.md` 「완료 기준」·「4 점검」의 status 표와 같다.

## 한 번 실행의 순서

계정이 여러 개면 0단계는 한 번, 1~8단계는 계정마다 한다. 운영판 세팅 화면 한 칸을 채우는 단계를 옆에 적었다.

| 단계 | 하는 일 | 끝나는 조건 | 채우는 칸 |
|---|---|---|---|
| 0 조사 | `check_sns.py tiktok catalog`. 종료 3 「월간 조사 날짜 지남」이면 SKILL.md 「월간 갱신」대로 조사부터 | 종료 0, 또는 종료 3 을 사용자가 승인 | 항목 줄 |
| 1 로그인 칸 | 프로젝트에 있으면 `python3 production/tools/check_env.py`. 그 계정 줄이 「?」면 사용자가 `.env` 에 직접 적게 안내(SKILL.md 「로그인 정보」) | 그 계정 줄이 없음, 또는 안내함 | 보고서 「로그인 칸」 |
| 2 대상 확인 | 계정·소유자·Metricool 브랜드를 AskUserQuestion 한 번으로. 타인 계정은 소유자 동의(`instagram/flow.md` 2단계 규칙) | 사용자 답 | |
| 3 진행표 | `check_sns.py tiktok init <계정> --brand <Metricool 브랜드 이름> --design-from <같은 브랜드 인스타 계정>(인스타가 없으면 빼고 설계서를 묻는다)` | 진행표에 brand·design 있음 | 브랜드 줄 · 설계서 |
| 4 로그인·점검 | 사용자가 로그인. 점검표 `where: web` 항목을 모두 읽어 status·value 를 적는다. `where: app` 은 읽지도 묻지도 않는다 | `unknown` 없음 | 항목 × 계정 칸 |
| 5 제안 | 승인 카드(현재 값 → 바꿀 값 · why · 근거 등급). 순서 growth → automation → safety → hygiene | 사용자 답 | |
| 6 적용·검증 | 웹에서 바꾸고 다시 열어 읽는다. 맞을 때만 `verified: true` | 승인 항목 모두 처리 | 항목 칸(적용) |
| 7 Metricool | `metricool/flow.md` 「연결」. 끝나면 `getBrandSettings` 를 읽고(결과를 `temporary/ops-board/metricool.json` 에 저장하고, 프로젝트에 있으면 `python3 production/tools/metricool_sync.py ingest temporary/ops-board/metricool.json`), 진행표 `metricool` 을 `{"status":"ok","note":"<날짜> getBrandSettings: <브랜드>(<번호>) tiktokData=<표시 이름>"}`, `automation.metricool_link` 를 같은 note 의 pass 로 | metricool ok 또는 skipped | 연동 표 · 자동화 줄 |
| 8 앱·계정 확인 | 틱톡 웹에는 2단계 인증·계정 상태·연결된 앱 화면이 없다. 한 번에 묻는다: 「앱 → 프로필 → 메뉴 → 설정 및 개인정보 → 보안(2단계 인증) · 계정 상태 · 보안 → 앱 권한(Metricool)」(메뉴 경로: 미확인). 사용자가 확인했다고 하면 `automation.two_factor`·`account_status`·`connected_app` 을 pass 로, note 에 「<날짜> 사용자 앱에서 확인(사용자 답: …)」. 문제가 있다면 blocked 와 이유 | 자동화 네 줄 unknown 없음 | 자동화 줄 |
| 9 완료 | `done` 종료 0. 요청한 계정이 다 끝나면 SKILL.md 「현황 보고서」 | 종료 0 또는 사용자 보류 결정 | 요약 카드 |

## 인스타 절차에서 쓰지 않는 것

- 계정 센터(`accounts_center`) 단계: 틱톡은 웹 프로필 편집과 `/setting` 에서 한다.
- 고정 게시물·하이라이트 구성안(`profile-design.md` 4~5번): 고정 영상은 `where: app` 이라 판정에서 뺀다.
- 로고 원형 미리보기는 같은 로고를 쓰면 생략한다(인스타에서 이미 판정).

## 틱톡만의 주의

- 웹 설정 화면에 메뉴가 없는 것은 `where: app` 이다(2026-11-12 웹 설정 화면 전체를 열어 확인): 계정 추천·듀엣/스티치·다운로드·팔로잉/좋아요 목록 공개·계정 유형·2단계 인증·소개 링크·고정 영상.
- 저장할 때 비밀번호를 다시 묻는 항목은 사용자 몫(todo, who=user)으로 넘긴다.
- 웹 프로필 저장(이름·소개)은 몇 분 늦게 반영된다(2026-11-12 실측, 여러 계정). 저장 응답이 200 이면 무시된 것이 아니다. 저장 직후 옛 값이 보여도 다시 저장하지 않는다. 몇 분 뒤 다시 열거나, 로그인된 탭에서 `fetch('/@<아이디>')` 결과의 `"nickname"`·`"signature"` 로 확인한다. 아직 옛 값이면 applied 로 두고 note 에 「반영 대기, <시각> 저장」. 보안 서명 차단은 우회하지 않는다.
- 이름은 7일, 아이디는 30일에 한 번 바꿀 수 있다. 저장하는 순간 제한이 시작되고, 다시 저장하면 다음 변경 가능 날짜만 밀린다. 화면에 날짜가 나오면 note 에 적는다.
- 사진 올리기: 숨은 `input[type=file]` 에 올린다. 올릴 파일은 세션이 읽을 수 있는 자리(스크래치패드)에 둔다.
- 개인정보 항목(맞춤 광고·데이터 공유)은 성장과 관계가 없다. 권장값을 밀지 말고 사용자가 고르게 한다.
- 비즈니스 인증: 모든 브랜드 계정이 인증 안 함(na, 사용자 2026-11-12).
