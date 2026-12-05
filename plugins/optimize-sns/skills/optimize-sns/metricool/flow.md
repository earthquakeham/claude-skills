# Metricool — 계정 전체 점검과 SNS 연결

이 문서는 두 일을 맡는다.
- 계정 전체 점검: Metricool 계정·브랜드 설정을 점검표로 진단하고 최적화한다. `/optimize-sns` 에서 대상으로 Metricool 을 고르면 이 일을 한다.
- 연결: SNS 계정 하나를 브랜드에 만들고 연결한다(아래 1~7절). 각 SNS 절차의 마지막 단계로 부른다.

## 계정 전체 점검

| 단계 | 하는 일 | 끝나는 조건 |
|---|---|---|
| 1 점검표 확인 | `python3 ${CLAUDE_SKILL_DIR}/metricool/tools/check_metricool.py catalog`. 종료 3(30일 넘은 항목·오늘 조사 안 함)이면 공식 도움말(help.metricool.com)·What's new 를 다시 조사해 점검표를 고친다 | 종료 0, 또는 사용자가 낡은 목록으로 계속하기로 함 |
| 2 진행표 | `check_metricool.py init` 으로 `metricool/state/account.json` 을 만들거나 새 항목을 더한다 | — |
| 3 읽기 | 항목의 `path` 에서 지금 값을 읽어 적는다. 브랜드·네트워크 항목은 `brands: {<브랜드>: {status, value}}` 로 브랜드마다 적는다. 브랜드 목록·시간대·참여율·연결은 MCP `getBrandSettings` 로 먼저 읽는다 | `unknown` 없음 |
| 4 카드 | 권장과 다른 항목을 "현재 → 바꿀 값 · why · 근거 등급"으로 AskUserQuestion 카드에 담는다. 바로 바꿀 것과 선택 기능(과금·새 페이지가 따르는 것)을 다른 질문으로 나눈다. 고르지 않은 선택 기능은 `deferred` 로 적는다 | 사용자 답을 받음 |
| 5 적용 | 승인된 웹 항목은 직접 바꾼다. 2단계 인증·OAuth·결제는 사용자 몫이다. 브랜드 AI 지침은 브랜드 설계서(brief.json)나 인스타 진행표 `design` 에 있는 사실만 쓰고, 근거가 없는 브랜드는 비워 둔다 | 승인 항목 처리 |
| 6 확인 | 페이지를 새로 열거나 MCP 로 다시 읽어 맞은 것만 `applied` + `verified: true` | 불일치 0 |
| 7 완료 | `check_metricool.py done` | 종료 0, 또는 사용자가 남은 일을 보류 |

실측 메모(2026-11-09):
- 설정 화면은 직접 주소로 열면 "Loading"이 오래 걸린다. 9초 정도 기다리고, 그래도 안 뜨면 탭을 눌러 이동한다.
- 직접 주소로 열었을 때 로그아웃 화면("You are not authenticated anymore")이 나오면 사용자가 다시 로그인해야 한다.
- 플래너 시간대를 바꾸면 "브랜드 시간대와 오토리스트 시각도 바뀐다"는 확인 창이 뜬다. 바뀌는 것은 그 브랜드뿐이다.
- AI 지침 칸은 `textarea` 하나다. 입력한 뒤 "Save"를 누르고, 새로고침한 뒤 글자 수로 저장을 확인한다. "Generate with AI"는 최근 게시물을 읽어 바로 저장해 버리므로 누르지 않는다.

## 연결

인스타 세팅이 끝난 뒤에 한다. 사용자가 Metricool 을 쓰지 않으면 건너뛰고 진행표의 `metricool` 을 `skipped` 로 적는다. 상태 값은 `instagram/flow.md` 9단계의 표를 따른다.

## 1 현재 상태 읽기

`https://app.metricool.com/` 의 Brand settings 를 연다. 로그인이 안 되어 있으면 사용자가 로그인한다. 다음을 읽는다.

- 브랜드 수와 요금제 한도(`Brands N of M`)
- 모든 브랜드의 연결 계정. 대상 인스타가 다른 이름의 브랜드에 이미 연결되어 있을 수 있으니 이름으로만 찾지 않는다
- 대상과 같은 이름의 브랜드가 있는지
- 연결된 계정이 대상과 같은지. 표시 이름이 달라도 프로필 그림과 팔로워·팔로잉이 같으면 사용자 이름 변경 전 표시일 수 있다. 확실하지 않으면 "다른 계정"으로 보고 묻는다

## 2 경우별 처리

| 현재 상태 | 처리 |
|---|---|
| 같은 계정이 맞는 브랜드에 연결됨 | 4번으로 간다 |
| 대상 계정이 다른 브랜드에 연결됨 | 멈추고 묻는다. 새 브랜드를 만들지 않는다 |
| 브랜드는 있고 인스타 연결 없음 | 3번으로 간다 |
| 브랜드 없음, 한도 남음 | 승인 후 Add brand 로 만들고 3번으로 간다 |
| 브랜드 없음, 한도 초과 | 멈춘다. 요금제 변경은 과금이다. 비어 있는 브랜드의 재사용을 선택지로 묻는다 |
| 다른 계정이 연결됨 | 멈추고 묻는다. 연결을 끊지 않는다 |

브랜드 삭제와 연결 해제는 기록을 잃을 수 있다. 사용자가 명시적으로 승인할 때만 안내한다.

## 3 인스타 연결

Connections → Instagram → Connect an Instagram professional account. Meta 로그인과 권한 승인은 사용자가 직접 한다. 연결 전에 프로 계정인지 확인한다.

연결 창이 이전 연결 방식을 알려 주면("was connected directly through Instagram" 같은 안내) 그 방식을 그대로 쓰고 묻지 않는다. 안내가 없는 첫 연결일 때만 연결 방식을 AskUserQuestion 으로 고른다.

| 방식 | 조건 | 기능 |
|---|---|---|
| Facebook 경유 | 인스타가 Facebook 페이지에 연결되고, 그 페이지의 관리 권한이 있음 | 전체 분석, 경쟁 분석, 제품 태그, 게시물 광고 |
| Instagram 로그인 | 페이지 불필요 | 예약·게시와 기본 지표. 경쟁 분석·협업 분석·광고 지표 제외 |

2026-11-07 웹 실측(example_account): 브랜드는 `app.metricool.com/evolution/instagram?blogId=<브랜드 id>&userId=<사용자 id>` 로 바로 연다. 왼쪽 "Instagram ⊕" → "Connect Instagram" → 대화상자에 "Connect via Instagram(Limited access)"와 "Connect via Facebook(Recommended)" 두 칸. Instagram 쪽은 안내문의 "Accept"를 먼저 누른 뒤 "Connect". **"Connect"는 인스타 승인 창을 별도 팝업 창으로 띄우는데, 그 창은 크롬 확장의 탭 묶음 밖이라 내게 보이지 않는다** — 탭에는 아무 변화가 없고 `window.open` 가로채기에도 잡히지 않는다. 세 번 누르지 말고 한 번 누른 뒤 사용자에게 "Instagram 창이 떴는지"를 묻고, 사용자가 그 창의 대상 계정 이름("metricool-IG에서 <계정> 계정에 대한 액세스를 요청합니다")을 확인하고 "허용"을 누른다. 확인은 `getBrandSettings` 의 `networksData.instagramData` 와 인스타 `/accounts/manage_access/` 의 metricool-IG 승인 날짜로 한다.

방식을 나중에 바꾸면 새 연결이 되어 과거 기록을 잃는다. 재연결할 때는 같은 방식을 쓴다. 같은 방식으로 끊고 다시 연결했을 때 기존 기록이 남는 것을 확인했다(2026-11-06, 한 계정). 연결이 끝나면 뜨는 Facebook 연결 안내는 사용자가 Facebook 경유를 고르지 않았으면 Omit 으로 닫는다. 근거: [연결 방식 차이](https://help.metricool.com/access-to-instagram-from-metricool-connection-types-and-differences-kcsrb), [연결 복구](https://help.metricool.com/instagram-disconnected-how-to-recover-your-connection-b6fva).

## 4 브랜드 최적화

1번에서 읽은 값과 바꿀 값을 Metricool 카드로 만들어 AskUserQuestion 으로 승인받은 뒤 Brand settings 에서 고친다. 바꿀 것이 없으면 카드를 만들지 않는다.

- Brand name: 인스타 표시 이름과 맞춘다.
- 이미지: 연결된 계정의 그림을 고르거나 PNG·JPG 를 올린다.
- Engagement ratio: 기본값을 유지한다. 바꾸면 브랜드 간 비교 기준이 달라진다. Save for all my brands 는 켜지 않는다.
- AI Configuration: 항목을 읽어 사용자의 말투·대상을 넣을지 묻는다.
- Integrations: 필요한 것만 묻는다.

## 5 연결 검증

- Analytics → Instagram 의 팔로워·팔로잉이 공개 프로필과 같은지 본다.
- 가장 최근 데이터 날짜를 적는다. 값이 같아도 최근 날짜가 사용자 이름 변경 이전이면 "이름 변경 후 연결 미확인"으로 보고한다.
- 사용자 이름을 바꾼 계정은 Metricool 에 옛 이름이 남을 수 있다. 표시만 다르면 다음 데이터가 들어오는지 먼저 본다. 들어오지 않으면 쌓인 기록의 양을 사용자에게 알리고 같은 방식의 재연결을 묻는다. 연결 해제는 사용자가 승인한 뒤에만 한다.
- 재연결 직후에는 동기화 중이라 새 날짜의 데이터가 없다. 연결 계정 이름과 팔로워 수가 맞으면 확인으로 적고, 새 데이터는 다음 날 볼 것으로 `note` 에 남긴다.

## 6 예약 연동 안내(선택)

이 스킬은 게시나 예약을 하지 않는다. 아래는 사용자가 예약을 쓸 때 맞춰 둘 것만 알린다.

- MCP 를 쓰면 `claude mcp list` 로 상태를 보고, 인증이 필요하면 사용자에게 `/mcp` 에서 인증하도록 안내한다.
- 프로젝트에 브랜드 대응표나 게시 스킬이 있으면 브랜드 이름과 ID 를 맞춘다.
- 시험 예약을 포함해 게시와 예약은 사용자가 따로 지시할 때 그 프로젝트의 게시 절차로 한다.

## 7 자동화 점검표 — 예약·자동 응답이 막히거나 겹치지 않게

9단계 연결 확인 뒤, 또는 publish-content 로 첫 예약을 걸기 전에 돌린다. 줄마다 "통과 / 막힘 / 모름"을 적고, 막힘과 모름은 최종 보고 첫 줄에 올린다. 〔`check_insta.py done` — 진행표 `metricool.status` 가 `ok` 이면 `automation` 11줄을 읽어 unknown 은 남은 일, blocked 는 "자동화 막힘"으로 출력〕 진행표에는 `"automation": {"<key>": {"status": "pass|blocked|unknown|na", "note": ""}}` 로 적는다. key 는 `professional` · `connected_app` · `metricool_link` · `account_status` · `native_schedule` · `crosspost_dup` · `ai_label` · `cover_alt` · `two_factor` · `reply_scope` · `saved_replies` 다.

| 확인 | 어디서 | 통과 기준 | 막히면 |
|---|---|---|---|
| 프로페셔널 계정 | `/accounts/professional_account_tools/`(웹) · 공개 프로필의 카테고리 줄 | 비즈니스 또는 크리에이터 | 개인 계정은 Metricool 이 연결 자체를 못 한다. 전환 카드를 먼저 받는다(비공개 계정은 공개로 바뀐다) |
| 연결된 앱에 Metricool | `/accounts/manage_access/` 활성 탭 | "metricool-IG"가 활성, 승인 날짜가 최근 연결과 같다 | 만료됨 탭에 있으면 같은 방식으로 재연결(3절) |
| Metricool 쪽 연결 | `getBrandSettings` 의 `networksData.instagramData` | 사용자 이름이 대상과 같다 | 비어 있으면 사용자가 OAuth 창에서 승인해야 한다(내가 못 한다) |
| 계정 상태 | `/settings/help/account_status/` | 세 줄 모두 초록 | "도달 범위 제한"이 켜져 있으면 예약을 늘려도 소용없다. 검토 요청부터 |
| 앱 자체 예약 목록 | 앱: 설정 및 활동 → 예약된 콘텐츠 | 비어 있다 | 겹치는 글은 한쪽만 남긴다(catalog `native_schedule`) |
| 교차 게시 중복 | 앱 게시 화면 "옵션 더 보기 → 자동 공유" · 계정 센터 크로스 프로필 환경 | Metricool 이 Facebook·Threads 에도 올리면 인스타 자동 공유는 꺼져 있다 | 둘 다 켜면 같은 글이 두 번 올라간다 |
| AI 레이블 | 게시 화면 "AI 레이블 추가" 토글 · Metricool 예약 글의 Instagram 프리셋 | 사실적인 AI 영상·목소리를 쓰는 계정은 글마다 켠다. Metricool 로 예약하면 `instagramData.isAiGenerated: true` 로 넘긴다(MCP 도구 스키마 확인 2026-11-08, 게시물·릴스·스토리·캐러셀) | [Contents] 의 publish-content 는 AI 고지 "필요"일 때 이 플래그를 넣는다(2026-11-08 확인). 다른 프로젝트의 게시 스킬은 따로 확인한다 |
| 릴스 커버·대체 텍스트 | 게시 화면 "커버 수정"·"옵션 더 보기 → 접근성" · Metricool 예약 글 | Metricool 로 예약하면 커버는 `videoThumbnailUrl`(jpg·png, 권장 1080×1800) 또는 `videoCoverMilliseconds`, 대체 텍스트는 `mediaAltText` 로 넘긴다(MCP 스키마·도움말 확인 2026-11-08). 스토리는 둘 다 안 됨 | [Contents] 의 publish-content 는 2026-11-08 부터 썸네일 파일을 커버로, 그림 설명을 대체 텍스트로 넘긴다. 다른 프로젝트의 게시 스킬은 따로 확인한다 |
| 2단계 인증 | 계정 센터 | 켜져 있고 백업 코드를 사용자가 보관 | 켜면 Metricool 재연결 때 사용자가 코드를 넣어야 한다. 자동화를 막지는 않는다 |
| 댓글·메시지 범위 | `/accounts/comments/` · `/accounts/settings/v2/message_controls/` | 자동 응답을 쓸 범위와 같다(댓글 "모든 사람", 메시지 요청 "모든 사람") | 범위를 좁혀 두면 자동 응답이 받을 글이 없다 |
| 저장된 답장 | 앱: 계정 유형 및 도구 → 메시지 도구 → 저장된 답장 | 자주 받는 질문 3~5개가 등록 | 웹에서 못 만든다. 문장을 만들어 주고 앱 경로를 안내한다 |

2026-11-08 exampled_sd 웹 실측: 연결된 앱에 "metricool-IG · 2026년 11월 8일 승인됨"이 활성으로 떠 있었다.
