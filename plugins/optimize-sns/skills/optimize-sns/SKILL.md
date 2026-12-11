---
name: optimize-sns
description: Use when 인스타그램·틱톡·쓰레드·유튜브 같은 SNS 계정의 설정(로고·이름·소개·링크·고정 게시물·하이라이트·공개 범위·태그·댓글)을 세팅·최적화할 때, 또는 Metricool 계정 전체·브랜드 설정(보안·알림·시간대·AI 지침·연결)을 점검·최적화하거나 SNS 계정을 Metricool 브랜드에 만들고 연결할 때. "인스타 세팅", "인스타 최적화", "틱톡 세팅", "쓰레드 최적화", "프로필 정리", "소개 글 바꿔줘", "Metricool 최적화", "Metricool 에 연결", "SNS 세팅" 요청에 쓴다. (모든 프로젝트 공용)
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

# /optimize-sns: SNS 계정과 Metricool 을 그 시점의 가장 좋은 세팅으로

## 목적

실행 한 번으로 대상 하나(SNS 계정 하나, 또는 Metricool 계정 전체)를 그 시점의 가장 좋은 세팅 상태까지 끝낸다. 대상마다 점검표(`catalog.json`)가 있다. 점검표로 지금 값을 읽고, 바꿀 것은 사용자 승인을 받아 바꾼 뒤, 다시 읽어 확인하고, 검사 도구가 종료 0 이 되면 끝난다.

게시물·스토리·영상을 만들거나 올리지 않는다. 결제·요금제 변경·비밀번호·인증 코드·OAuth 승인은 사용자가 한다.

## 대상 고르기

| 대상 | 절차 | 점검표 | 검사 | 진행표 |
|---|---|---|---|---|
| 인스타그램 계정 | `instagram/flow.md` | `instagram/catalog.json` | `instagram/tools/check_insta.py` | `instagram/state/<계정>.json` |
| Metricool 계정 전체·브랜드 | `metricool/flow.md` | `metricool/catalog.json` | `metricool/tools/check_metricool.py` | `metricool/state/account.json` |
| 틱톡 계정 | `tiktok/flow.md` | `tiktok/catalog.json` | `tools/check_sns.py tiktok` | `tiktok/state/<계정>.json` |
| 쓰레드 계정 | `threads/flow.md` | `threads/catalog.json` | `tools/check_sns.py threads` | `threads/state/<계정>.json` |
| 유튜브 채널 | `youtube/flow.md` | `youtube/catalog.json` | `tools/check_sns.py youtube` | `youtube/state/<핸들>.json` |
| 링크드인 등 | 아직 없음 | 없음 | 없음 | 없음 |

- 요청이 대상을 말하지 않으면 AskUserQuestion 으로 고르게 한다. 계정 이름도 함께 받는다.
- 아직 절차가 없는 SNS 는 바로 바꾸지 않는다. 먼저 인스타 `instagram/research.md` 의 방식으로 조사해 그 SNS 의 `catalog.json` 과 검사 도구를 만든다. 폴더는 그때 만든다(빈 폴더를 미리 만들지 않는다).
- SNS 계정을 Metricool 에 연결하는 일은 그 SNS 절차의 마지막 단계다. 절차는 `metricool/flow.md` 의 "연결" 절을 따른다. Metricool 계정 전체 점검은 따로 돌린다.

## 틱톡·쓰레드·유튜브

절차는 SNS 마다 `<sns>/flow.md` 가 정본이다(2026-11-13 분리). 판정 규칙은 인스타와 같고, 각 문서가 인스타 절차에서 쓰지 않는 단계와 그 SNS 만의 주의를 따로 적는다. 검사 `check_sns.py <sns> catalog|bio|init|done|researched|stamp`, 소개 글 한도 틱톡 80·쓰레드 150·유튜브 1000자.

X 는 브랜드 관리 대상이 아니다(2026-11-12 사용자 결정). 점검표·진행표·보고서에서 뺐다. 〔`check_sns.py` — sns 인자에 x 없음 · `metricool_sync.py` — twitterData 를 읽지 않음 · `sns_report.py` — X 열 없음〕

## 월간 갱신(2026-11-12 사용자 결정)

팔로워·조회를 늘리는 방법은 계속 바뀐다. 그래서 매달 1일을 조사 날로 박는다(2026-12-01, 2027-01-01 …). 모든 SNS(인스타·틱톡·쓰레드) 점검표가 같다. 따로 돌리는 예약 작업은 없다. **1일 이후 처음 optimize-sns 를 부를 때** 아래를 모두 한다.

1. 점검표의 `next_research` 와 오늘을 비교한다(`catalog` 종료 3 「월간 조사 날짜 지남」).
2. 지났으면 조사부터 한다. **점검표가 있는 SNS 마다 따로** 한다(인스타·틱톡·쓰레드·유튜브, 2026-11-12 사용자: 틱톡·쓰레드도 항목 최적화 대상). 그 SNS 의 공식 발표·크리에이터 안내(인스타 creators.instagram.com·about.instagram.com, 틱톡 newsroom.tiktok.com·틱톡 크리에이터 센터, 쓰레드 about.fb.com 의 Threads 발표·Instagram 도움말의 Threads 절, 유튜브 support.google.com/youtube·blog.youtube)와 웹 글·사례에서 팔로워·조회를 늘리는 자료를 찾아 `instagram/research.md` 방식으로 분석한다. 한 SNS 를 조사했다고 다른 SNS 의 날짜를 올리지 않는다. **조사의 결과물은 새 항목 발굴이다**(2026-11-12 사용자) — 운영판 세팅 화면의 「항목」 줄로 아직 없는 설정·습관을 찾는다. 새 항목은 점검표에 바로 넣지 않고, 프로젝트에 `discover-refs` 가 있으면 그 기준 문서·세팅 제안(`step: 세팅`, `sns`·`axis` 준수/성장, 4-1)으로 올린다 — 운영판 Rule 「반영 제안」에서 사용자가 받은 것만 점검표에 `source_ref`·`added_by` 와 함께 들어간다(2026-11-17 사용자: 점검표로 들어가는 길을 하나로). 앱에서만 바꾸는 항목은 `app_confirm: true` 를 붙여 「앱에서 확인함」 한 번으로 판정에 넣는다. `discover-refs` 가 없는 프로젝트에서만 새 항목마다 「무엇·왜(why)·근거 등급·출처·계정 유형별 권장값」 카드로 묻고 넣기로 한 것을 `catalog.json` 에 `added_by: "사용자 <날짜> …"` 로 더한다. 기존 항목의 권장값 변경·삭제도 같은 카드로 묻는다. 바뀐 항목의 `verified` 를 오늘로 고치고, 끝나면 `researched` 로 날짜를 기록한다(다음 조사 날 = 다음 달 1일). 찾은 것이 없으면 「새 항목 없음」과 본 자료 목록을 보고한다.
3. 계정마다 진행표의 `catalog_applied`(그 계정을 어느 점검표로 점검했나)를 점검표 `last_research` 와 비교한다. 옛것이면 `done` 이 그 사이 바뀐 항목을 「다시 볼 항목」으로 낸다. 그 항목만 다시 읽고, 바꿀 것은 승인 카드로 받는다. 바뀐 권장값은 「모든 계정 일관성」(2026-11-12) 원칙대로 한 장의 카드로 전 계정에 함께 묻는다.
4. 계정을 다 보면 `stamp <계정>` 으로 `catalog_applied` 를 올린다.

〔SNS 별 조사: 점검표마다 `next_research` 가 따로 있어 `check_sns.py <sns> catalog` 가 그 SNS 만 「지남」으로 낸다 · `check_insta.py`·`check_sns.py` — `catalog`: 다음 조사 날 지남·기록 없음 모름 · `done`: 조사 밀림·점검표보다 옛 적용 모름(바뀐 항목 목록) · `stamp`: 조사가 밀렸으면 종료 1 · `catalog`: 새 항목에 added_by 사용자 없음 위반 · `researched`: 점검표 위반이면 기록 안 함 · 자체 검사(검사 도구를 고친 뒤) `python3 ${CLAUDE_SKILL_DIR}/instagram/tools/test_monthly.py`〕

## 쓸 SNS 확정(2026-11-12 사용자 결정)

브랜드마다 어느 SNS 를 쓸지 사용자와 확정한다. 쓰지 않기로 한 SNS 는 연결·최적화 대상이 아니다. 결정은 프로젝트에 `production/tools/brand_tool.py` 가 있으면 `brand_tool.py sns <브랜드> <네트워크> --use no --by "사용자 <날짜> …"` 로 등록표 `sns_scope` 에 적는다. 현황표 연동 표에서 그 칸은 「미연결」 대신 「-」(연결 대상 아님)로 보인다. 아직 정하지 않은 칸만 「미연결」이다. 다시 쓰기로 하면 `--use yes`.

〔`brand_tool.py sns` — by 에 사용자 없음 종료 1 · `sns_report.py` — 「-」로 정했는데 Metricool 에 연결돼 있으면 그 칸에 경고 · 진행표 `brand` 칸이 없고 Metricool 이름으로도 짝을 못 찾은 틱톡·쓰레드 계정은 종료 3(브랜드 모름)〕

## 모든 대상에 공통

- **범위는 웹이다(2026-11-12 사용자 결정).** 점검·변경·완료 판정은 웹(계정 센터 포함)에서 할 수 있는 항목만 한다. 점검표의 `where: app` 항목은 안내하지 않고 판정·결과에서 뺀다. 결과에는 「앱 최적화는 자동화되지 않는다」는 참고 한 줄만 남긴다. 사용자가 앱 작업을 따로 요청하면 그때만 기기를 먼저 묻고 한 단계씩 안내한다. 〔`check_insta.py`·`check_sns.py done` — app 항목을 세지 않고 「[참고] 앱 최적화는 자동화되지 않는다」 출력 · `sns_report.py` — app 항목을 표에서 빼고 머리말에 같은 참고 문구〕

- 관점(lens): 항목마다 `growth`·`automation`·`safety`·`hygiene` 중 하나다. 카드는 `growth` → `automation` → `safety` → `hygiene` 순서로 보여 준다(정본 `instagram/flow.md` 「두 관점」, 2026-11-13 두 문서가 달라 그쪽에 맞춤). 〔각 검사 도구의 `catalog`: lens 가 없거나 모르는 값이면 위반〕
- 근거 등급: `official`·`screen`·`blog`·`case`·`claim`. `claim` 은 「효과 검증 안 됨」이라고 적고 효과를 약속하지 않는다.
- 승인: 바꾸기 전에 「현재 값 → 바꿀 값 · 이유(why) · 근거 등급」 카드를 AskUserQuestion 으로 보여 주고 승인받는다. 승인은 카드에 적힌 대상·항목에만 유효하다.
- 확인: 저장한 뒤 화면을 새로 열어 다시 읽고, 맞은 항목만 `"verified": true` 로 적는다.
- 로그인 정보: 로그인이 필요한 대상이면 시작할 때 `python3 production/tools/check_env.py`(프로젝트에 있으면)를 돌리고, 프로젝트 루트 `.env` 의 `<브랜드>_<SNS>_ACCOUNT` 로 어느 계정으로 들어가는지 확인한다. `<브랜드>_<SNS>_PASSWORD` 값이 `FACEBOOK_MAIN_PASSWORD`·`GOOGLE_MAIN_PASSWORD` 면 페이스북·구글로 로그인하는 계정이다. 그 값은 비밀번호가 아니라 공통 칸 이름이니, 짝인 `FACEBOOK_MAIN_ACCOUNT` 같은 칸을 다시 읽어 어느 계정으로 들어갈지 사용자에게 알린다. 비밀번호 값은 읽어 출력하지 않고, 입력은 사용자가 한다(위 목적 절). `KAKAO_MAIN_PASSWORD`·`LINE_MAIN_PASSWORD` 는 카카오·라인 로그인 표시일 뿐 공통 칸이 없다(2026-11-12 사용자: 카카오·라인 공통 칸 필요 없다) — 그 앱으로 로그인하도록 사용자에게 알린다. 칸이 비었거나 `.env` 가 없으면 만들지 말고 사용자에게 파일에 직접 적게 안내한다. `.env` 가 없는 프로젝트는 이 줄을 건너뛴다. 〔`production/tools/check_env.py`(프로젝트에 있으면) — 연결된 계정의 칸 없음·값 빔 모름, 없는 공통 칸을 가리킴 위반 · 끝날 때: 현황표가 함께 돌림(Stop 훅이 강제) · 시작할 때 실행: ⚠️ 미강제〕
- 최종 단계: 요청한 계정을 모두 끝낸 뒤 마지막에, 프로젝트에 `production/tools/sns_report.py` 가 있으면 `python3 production/tools/sns_report.py` 를 한 번 실행해 계정 세팅 완료 판정과 로그인 칸 검사(`check_env.py`)를 돌린다. 창은 띄우지 않는다(2026-11-22 사용자: 따로 뜨던 현황표 창은 더 필요 없다 — 현황은 그 프로젝트 운영판에서 본다). 종료 1 이면 로그인 칸 위반, 종료 3 이면 못 읽은 계정이 있다는 뜻이니 「채울 것」 줄과 함께 보고에 적는다. 그 도구가 없는 프로젝트에서는 `python3 ${CLAUDE_SKILL_DIR}/tools/summary.py` 로 SNS × 계정 판정 표를 채팅에 보인다. 〔`sns_report.py` 종료코드 · 실행 여부: ⚠️ 미강제〕
- 사용자 몫: 사용자가 할 일이 4개 이상이면 하나씩 안내하고 결과를 확인한다. 웹에서 읽을 수 있는 값은 내가 읽고, 사용자에게는 판단만 받는다.
- 완료: 그 대상의 검사 도구 `done` 이 종료 0 이면 완료다. 앱에서만 보이는 항목(`app_confirm` 미확인·틱톡 자동화 2단계 인증·계정 상태·연결된 앱)은 「앱 확인 n」으로 따로 세고 완료를 막지 않는다(2026-11-18 사용자: 웹은 모두 끝나야 다음 단계, 앱은 아니다). 종료 3 이면 남은 일을 처리하거나, 사용자가 보류를 정해야 끝난다.
- 화면이 다를 때: 점검표의 메뉴 경로가 실제 화면과 다르면 점검표를 화면대로 고친다. 고친 날은 `verified` 에 적는다.
