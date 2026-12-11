# 인스타그램 웹 설정 전체 지도 — 2026-11-08 실측

출처: instagram.com 데스크톱(Chrome, 창 1440×736, 한국어), 로그인 계정 exampled_sd(비즈니스 계정). 읽기만 했고 아무 값도 바꾸지 않았다. 캡처는 `web-shots-261108/settings/`(번호-페이지 이름.jpg), 공식 도움말 전체 캡처와 본문은 `web-shots-261108/help/`(번호-카탈로그 id.png · .txt · index.json)에 있다. Android 앱 지도는 `android-settings-map.md`, 게시 화면은 `app-check.md`의 「게시 화면」 표를 본다.

## 읽는 법

- 「줄」은 그 페이지에 보이는 설정 이름이다. 값은 적지 않았다(exampled_sd 의 값은 다른 계정에 뜻이 없다).
- 안내문을 쓸 때는 **주소를 직접 열게** 한다. 왼쪽 메뉴를 거치는 말(「설정 → …」)보다 빠르고, 메뉴 이름이 바뀌어도 주소는 남아 있다.
- 웹에 없는 것은 「웹에 없음」 절에 모았다. 그 항목은 앱 경로(`catalog.json` 의 `path_app`)로 안내한다.

## 왼쪽 메뉴(묶음 → 줄 → 주소)

| 묶음 | 줄 | 주소(`https://www.instagram.com` 뒤) | 비고 |
|---|---|---|---|
| 내 계정 | Meta 계정 | accountscenter.instagram.com(다른 사이트) | 비밀번호·보안·개인정보·크로스 프로필 환경·광고 기본 설정 |
| 내 Instagram 사용 방식 | 프로필 편집 | `/accounts/edit/` | |
| | 알림 | `/accounts/notifications/` | 안에 푸시 알림 `/push/web/settings/` · 이메일 알림 `/emails/settings/` |
| 내 인사이트 및 도구 | 프로페셔널 계정 | `/accounts/professional_account_settings/` | |
| | 비즈니스 도구 및 관리 옵션 | `/accounts/professional_account_tools/` | 계정 전환뿐 |
| | 광고 비용 결제 | `/accounts/ad_payments/` | 결제 설정 링크뿐 |
| 내 콘텐츠를 볼 수 있는 사람 | 계정 공개 범위 | `/accounts/settings/v2/account_privacy/` | |
| | 친한 친구 | `/accounts/close_friends/` | 목록(개인 정보라 캡처 제외) |
| | 차단됨 | `/accounts/blocked_accounts/` | |
| | 스토리, 라이브 및 위치 | `/accounts/hide_story_and_live/` | **오류 페이지**(Facebook 「Sorry, something went wrong」) — 앱으로 안내 |
| 다른 사람이 나와 소통할 수 있는 방법 | 메시지 및 스토리 답장 | `/accounts/messages_and_story_replies/` | 안에 메시지 관리 `/accounts/settings/v2/message_controls/` · 스토리 답장 `/accounts/story_replies/` · 활동 상태 표시 `/accounts/activity_status/` |
| | 태그 및 언급 | `/accounts/settings/v2/tags_and_mentions/` | 안에 태그 직접 승인 `/accounts/manually_approve_tags/` |
| | 댓글 | `/accounts/comments/` | |
| | 공유 및 다시 사용 | `/accounts/settings/v2/sharing_and_reuse/` | |
| | 제한됨 | `/accounts/restricted_accounts/` | |
| | 숨겨진 단어 | `/accounts/settings/v2/hidden_words/` | |
| 내가 볼 수 있는 내용 | 알림 해제됨 | `/accounts/muted_accounts/` | |
| | 콘텐츠 기본 설정 | `/accounts/settings/v2/content_preferences/` | 안에 민감한 내용 `/accounts/settings/v2/sensitive_content/` |
| | 좋아요 수 및 공유 수 | `/accounts/settings/v2/hidden_feedback/` | |
| | 크리에이터 구독 | `/accounts/subscriptions/` | **「페이지를 사용할 수 없습니다」**(비즈니스 계정) |
| 내 앱 및 미디어 | 보관 및 다운로드 | `/accounts/settings/v2/archiving_and_downloading/` | |
| | 접근성 | `/accounts/accessibility/` | 모션 줄이기 하나뿐 |
| | 언어 | (주소 못 읽음 — `/accounts/language/preferences/` 는 404) | 페이지 맨 아래 「한국어 ▾」 드롭다운이 같은 일을 한다 |
| | 앱 웹사이트 권한 | `/accounts/website_permissions/` → `/accounts/manage_access/` | 활성·만료됨·삭제됨 탭. **metricool-IG 가 2026-11-08 승인됨**으로 떠 있다 |
| 가족 센터 | 청소년 계정의 관리 감독 | `/accounts/supervision/` | 안내 창(계속·더 알아보기) — 누르지 않음 |
| 더 많은 정보 및 지원 | 도움말 | `/settings/help/` | 고객 센터·사기 방지 센터·계정 상태·개인정보 및 보안 도움말·지원 요청 |
| | 개인정보 보호 센터 | `/legal/privacy/` 등 외부 | |
| | 계정 상태 | `/settings/help/account_status/` | 삭제된 콘텐츠 및 메시지 문제 · 도달 범위 제한 · 사용할 수 없는 기능(각각 초록이면 문제 없음) |
| (메뉴에 없음) | Meta Verified | `/accounts/meta_verified/` | 「Instagram 앱을 다운로드하세요」 — 웹에서 못 한다 |

Android 앱 첫 화면과 비교하면 웹에는 「저장됨·보관·내 활동·시간 관리·즐겨찾기·기기 권한·데이터 사용량 및 미디어 품질·언어 및 번역·Meta AI·로그인」 묶음이 없다.

## 페이지별 줄(토글·선택지)

### 프로필 편집 `/accounts/edit/`
사진 변경 · 웹사이트(**「링크 수정은 모바일에서만 가능합니다」** 라고 적혀 있고 입력 불가) · 소개(150자, 글자 수 표시) · Threads 배지 표시(토글) · AI로 생성한 프로필(토글) · 성별(드롭다운, 공개 안 됨) · 프로필에 계정 추천 표시(토글) · 제출. 이름·사용자 이름 칸은 없다(계정 센터로).

### 알림 `/accounts/notifications/`
- 푸시 알림 `/push/web/settings/`: 모두 일시 중단(토글) · 좋아요 · 좋아요 마일스톤 · 회원님이 나온 사진의 좋아요 및 댓글 · 댓글 · 댓글 좋아요 · 스티커 응답 · 댓글 일일 요약 · 회원님을 위한 추천 게시물 · 첫 게시물과 스토리 · 메모 · 스토리 댓글 · 게시물 제출에 추가 · 게시물에 추가됨 · 공동 작업 초대 · 새로운 팔로워 · 수락한 팔로우 요청 · … (각각 해제 / 내가 팔로우하는 프로필 / 모든 사람, 또는 해제 / 설정).
- 이메일 알림 `/emails/settings/`: 의견 · 알림 · 제품 · 뉴스 · 홍보 · 지원 이메일(각각 해제/설정).

### 프로페셔널 계정 `/accounts/professional_account_settings/`
카테고리(현재 값·「변경」) · 카테고리 레이블 표시(확인란) · 전체 공개 비즈니스 정보: 이메일 · WhatsApp 번호(+ 계속) · 전화번호(KR +, 전화하기/텍스트) · 비즈니스 주소(상세 주소·도시/지역·우편번호) · 연락처 정보 표시(확인란, 「연락처 버튼은 Instagram 모바일 앱의 프로필에만 표시됩니다」) · 제출.

### 비즈니스 도구 및 관리 옵션 `/accounts/professional_account_tools/`
크리에이터 계정으로 전환 · 개인용 계정으로 전환. (브랜디드 콘텐츠·저장된 답장 같은 도구는 여기 없다 → 앱)

### 계정 공개 범위 `/accounts/settings/v2/account_privacy/`
비공개 계정(토글) · 공개 사진과 동영상이 검색 엔진 결과에 표시되도록 허용(토글).

### 메시지 및 스토리 답장 `/accounts/messages_and_story_replies/`
- 메시지 관리 `/accounts/settings/v2/message_controls/`: 나에게 메시지 요청을 보낼 수 있는 사람(모든 사람 / 내 팔로워 / 허용 안 함) · 나를 그룹 채팅에 추가할 수 있는 사람(모든 사람 / 회원님이 팔로우하거나 메시지를 보낸 적 있는 사람).
- 스토리 답장 `/accounts/story_replies/`: 모든 사람 / 회원님이 팔로우하는 사람 / 해제.
- 활동 상태 `/accounts/activity_status/`: 활동 상태 표시(토글).

### 태그 및 언급 `/accounts/settings/v2/tags_and_mentions/`
나를 태그할 수 있는 사람(모든 사람 / 내가 팔로우하는 사람 / 허용 안 함) · 태그 직접 승인 `/accounts/manually_approve_tags/`(토글) · 나를 @언급할 수 있는 사람(모든 사람 / 내가 팔로우하는 사람 / 허용 안 함).

### 댓글 `/accounts/comments/`
댓글을 허용할 사람(모든 사람 / 내가 팔로우하는 사람 / 내 팔로워 / 내가 팔로우하는 사람 및 내 팔로워 / 해제, 각 인원 수 표시) · GIF 댓글 허용(토글).

### 공유 및 다시 사용 `/accounts/settings/v2/sharing_and_reuse/`
스토리 공유(토글) · 스토리에 게시물 및 릴스 공유(토글) · 게시물과 릴스의 리포스트(토글) · 웹사이트 퍼가기(설정/해제 라디오) · 내 릴스 및 게시물이 제품과 함께 표시되도록 허용(토글) · 표시된 콘텐츠 요청 자동 승인(토글).

### 숨겨진 단어 `/accounts/settings/v2/hidden_words/`
댓글 숨기기(토글) · 상세 댓글 필터링(토글) · 메시지 요청 숨기기(토글) · 맞춤 단어 및 문구 관리(링크) · 맞춤 리스트로 댓글 숨기기(토글) · 맞춤 리스트로 메시지 요청 숨기기(토글).

### 그 밖의 페이지
- 차단됨·제한됨·알림 해제됨: 목록 페이지. 비어 있으면 「…이 없습니다」.
- 콘텐츠 기본 설정: 내가 팔로우하지 않는 계정의 콘텐츠 · 민감한 내용이 포함된 콘텐츠(더 적게 보기 / 기본 / 더 보기).
- 좋아요 수 및 공유 수: 좋아요 수 및 공유 수 숨기기(토글, 남의 게시물에만 적용. 내 게시물은 「공유하기 전에 고급 설정」이라고 적혀 있으나 Android 앱의 실제 이름은 「옵션 더 보기」).
- 보관 및 다운로드: 보관함에 스토리 저장(토글).
- 접근성: 모션 줄이기(토글).
- 앱 및 웹사이트: 연결된 앱 목록(활성·만료됨·삭제됨 / 삭제 · 보기 및 수정하기).
- 계정 상태: 세 줄 모두 초록 점이면 제한 없음.

## 웹에 없음(앱으로 안내)
웹사이트 링크 입력 · 이름/사용자 이름(계정 센터) · 행동 유도 버튼 · 음악 배너 · 고정 게시물 · 그리드 순서 · 릴스 커버 · 대체 텍스트(게시 화면) · 업로드 품질 · AI 레이블 · 교차 게시 · 저장된 답장 · 브랜디드 콘텐츠 승인 · 스토리 및 라이브 숨기기(웹 오류) · Meta Verified · 크리에이터 구독(비즈니스 계정은 404) · 2단계 인증·로그인 활동(계정 센터).

## 공식 도움말 캡처 색인(`help/`)
카탈로그의 `official`·`source` 에 적힌 인스타·Meta 공식 주소 82개를 2026-11-08 에 전체 페이지로 캡처하고 본문을 .txt 로 저장했다(한국어 요청, 영어로만 뜨는 문서는 영어). 78번(creators.instagram.com meta-verified-profile-enhancement)은 404 — 카탈로그 meta_verified 의 source 에서 지웠다.

| 번호 | 카탈로그 id | 제목 | 응답 | 파일 |
|---|---|---|---|---|
| 01 | account_type, category, public_contact, private, search_engine | Instagram 프로페셔널 계정 정보 ｜ Instagram 고객 센터 | 200 | `help/01-account_type.png` |
| 02 | account_type, category, public_contact, private | 비즈니스 또는 크리에이터 도구 및 관리 기능에 액세스하기 위해 Instagram 프로페셔널 계정 설정하기 ｜ Instagram | 200 | `help/02-account_type.png` |
| 03 | category, public_contact | Instagram에서 비즈니스 정보를 수정하는 방법 ｜ Instagram 고객 센터 | 200 | `help/03-category.png` |
| 04 | action_button | Instagram 비즈니스 프로필을 위한 행동 유도 버튼 정보 ｜ Instagram 고객 센터 | 200 | `help/04-action_button.png` |
| 05 | action_button | Instagram 비즈니스 계정에 행동 유도 버튼 추가하기 ｜ Instagram 고객 센터 | 200 | `help/05-action_button.png` |
| 06 | account_status | Instagram에서 계정 상태 확인하기 ｜ Instagram 고객 센터 | 200 | `help/06-account_status.png` |
| 07 | account_status | Understanding Instagram Outages & Account Status ｜ About Instagram | 200 | `help/07-account_status.png` |
| 08 | username | When you can change your Instagram username to a name you've used befo | 200 | `help/08-username.png` |
| 09 | username, display_name | How to change your Instagram profile information ｜ Instagram Help Cent | 200 | `help/09-username.png` |
| 10 | username, threads_badge | About username changes between Threads and Instagram ｜ Instagram Help  | 200 | `help/10-username.png` |
| 11 | username, display_name, logo, avatar, profile_sync | Sync your profile information across your accounts ｜ Instagram Help Ce | 200 | `help/11-username.png` |
| 12 | display_name | Profile name eligibility for Meta Verified creator subscriptions ｜ Ins | 200 | `help/12-display_name.png` |
| 13 | logo | Add a profile picture or change your current picture on Instagram ｜ In | 200 | `help/13-logo.png` |
| 14 | avatar | Create or edit your avatar on Instagram ｜ Instagram Help Center | 200 | `help/14-avatar.png` |
| 15 | bio | Add a bio to your Instagram profile ｜ Instagram Help Center | 200 | `help/15-bio.png` |
| 16 | link | Add a website to your Instagram profile ｜ Instagram Help Center | 200 | `help/16-link.png` |
| 17 | link | How to add a Facebook profile link to your Instagram bio ｜ Instagram H | 200 | `help/17-link.png` |
| 18 | threads_badge | Manage the Threads badge in your Instagram profile ｜ Instagram Help Ce | 200 | `help/18-threads_badge.png` |
| 19 | ai_profile | About AI-generated profiles on Instagram ｜ Instagram Help Center | 200 | `help/19-ai_profile.png` |
| 20 | ai_profile | Label AI content on Instagram ｜ Instagram Help Center | 200 | `help/20-ai_profile.png` |
| 21 | ai_profile, ai_info | Bringing More Transparency to AI-Generated Profiles on Instagram ｜ Ins | 200 | `help/21-ai_profile.png` |
| 22 | account_suggestions | Turn off account suggestions for your Instagram profile ｜ Instagram He | 200 | `help/22-account_suggestions.png` |
| 23 | music_banner | Add music to your Instagram profile ｜ Instagram Help Center | 200 | `help/23-music_banner.png` |
| 24 | pins | Pin a post to the top of your profile on Instagram ｜ Instagram Help Ce | 200 | `help/24-pins.png` |
| 25 | pins | Pin a post to the top of your profile on Instagram ｜ Instagram Help Ce | 200 | `help/25-pins.png` |
| 26 | pins, meta_verified | Instagram Plus 소개: Instagram 더 재밌게 즐기기 ｜ Instagram 소개 ｜ About Instagra | 200 | `help/26-pins.png` |
| 27 | pins, meta_verified | Instagram Plus — Exclusive Features for Your Instagram ｜ About Instagr | 200 | `help/27-pins.png` |
| 28 | highlights | Add a story to your Story Highlights ｜ Instagram Help Center | 200 | `help/28-highlights.png` |
| 29 | highlights | Add a story to your Story Highlights ｜ Instagram Help Center | 200 | `help/29-highlights.png` |
| 30 | highlights | Add a story to your Story Highlights ｜ Instagram Help Center | 200 | `help/30-highlights.png` |
| 31 | highlights | Edit or delete a highlight on Instagram ｜ Instagram Help Center | 200 | `help/31-highlights.png` |
| 32 | highlights | Edit or delete a highlight on Instagram ｜ Instagram Help Center | 200 | `help/32-highlights.png` |
| 33 | highlights | Instagram 스토리 사용법: 2026년 완전 가이드 ｜ Instagram 소개 ｜ About Instagram | 200 | `help/33-highlights.png` |
| 34 | grid_order, grid_remove | Add tagged posts to your Instagram profile grid ｜ Instagram Help Cente | 200 | `help/34-grid_order.png` |
| 35 | grid_remove | Introducing Instagram Reels: Short Video for Everyone ｜ About Instagra | 200 | `help/35-grid_remove.png` |
| 36 | grid_remove | Instagram Help Center | 200 | `help/36-grid_remove.png` |
| 37 | grid_preview | Image resolution of photos you share on Instagram ｜ Instagram Help Cen | 200 | `help/37-grid_preview.png` |
| 38 | reels_cover | Reel size & aspect ratios on Instagram ｜ Instagram Help Center | 200 | `help/38-reels_cover.png` |
| 39 | reels_cover | Instagram Help Center | 200 | `help/39-reels_cover.png` |
| 40 | private | Make your Instagram account private ｜ Instagram Help Center | 200 | `help/40-private.png` |
| 41 | search_engine | Why search engines might index public Instagram photos and videos ｜ In | 200 | `help/41-search_engine.png` |
| 42 | share_story | Share someone’s Instagram story to your own story ｜ Instagram Help Cen | 200 | `help/42-share_story.png` |
| 43 | share_story | Where your Instagram story appears ｜ Instagram Help Center | 200 | `help/43-share_story.png` |
| 44 | share_post | Share someone's post from feed to your Instagram story ｜ Instagram Hel | 200 | `help/44-share_post.png` |
| 45 | share_post | Repost a reel or a post on Instagram ｜ Instagram Help Center | 200 | `help/45-share_post.png` |
| 46 | share_post | 새로운 Instagram 기능: 간편하게 연결하고 공유하기 ｜ Instagram 소개 ｜ About Instagram | 200 | `help/46-share_post.png` |
| 47 | share_post | About original content on Instagram ｜ Instagram Help Center | 200 | `help/47-share_post.png` |
| 48 | embed | Embed an Instagram post or profile ｜ Instagram Help Center | 200 | `help/48-embed.png` |
| 49 | embed | Turn off embed settings on Instagram ｜ Instagram Help Center | 200 | `help/49-embed.png` |
| 50 | branded_display, branded_auto_approve | Accept or decline requests to feature your content on Meta Products ｜  | 200 | `help/50-branded_display.png` |
| 51 | tags, mentions | Who can mention or tag you on Instagram ｜ Instagram Help Center | 200 | `help/51-tags.png` |
| 52 | tags | Choose to manually approve Instagram posts you're tagged in ｜ Instagra | 200 | `help/52-tags.png` |
| 53 | tags | Add tagged posts to your Instagram profile grid ｜ Instagram Help Cente | 200 | `help/53-tags.png` |
| 54 | comments, hidden_words | Hide comments or message requests you don’t want to see on Instagram ｜ | 200 | `help/54-comments.png` |
| 55 | comments | Turn comments on or off for Instagram posts ｜ Instagram Help Center | 200 | `help/55-comments.png` |
| 56 | comments | Who can like or comment on your Instagram content ｜ Instagram Help Cen | 200 | `help/56-comments.png` |
| 57 | hidden_words | Hide comments or message requests you don’t want to see on Instagram ｜ | 200 | `help/57-hidden_words.png` |
| 58 | messages | Manage message requests on Instagram ｜ Instagram Help Center | 200 | `help/58-messages.png` |
| 59 | messages | Manage who can reply to your Instagram story with a message ｜ Instagra | 200 | `help/59-messages.png` |
| 60 | messages, saved_replies | About professional features in Instagram Direct professional inbox ｜ I | 200 | `help/60-messages.png` |
| 61 | like_counts | Hide or unhide like counts on Instagram posts and reels ｜ Instagram He | 200 | `help/61-like_counts.png` |
| 62 | like_counts | Hide or unhide like counts on Instagram posts and reels ｜ Instagram He | 200 | `help/62-like_counts.png` |
| 63 | upload_quality | Instagram의 릴스 크기 및 화면 비율 ｜ Instagram 고객 센터 | 200 | `help/63-upload_quality.png` |
| 64 | upload_quality | Instagram에서 공유하는 사진의 이미지 해상도 ｜ Instagram 고객 센터 | 200 | `help/64-upload_quality.png` |
| 65 | upload_quality | Instagram에서 데이터 사용량 줄이기 ｜ Instagram 고객 센터 | 200 | `help/65-upload_quality.png` |
| 66 | alt_text | Instagram 게시물의 자동 대체 텍스트 수정하기 ｜ Instagram 고객 센터 | 200 | `help/66-alt_text.png` |
| 67 | alt_text | Edit the alternative text for a post on Instagram ｜ Instagram Help Cen | 200 | `help/67-alt_text.png` |
| 68 | ai_info | Instagram에서 AI 콘텐츠에 레이블 지정하기 ｜ Instagram 고객 센터 | 200 | `help/68-ai_info.png` |
| 69 | ai_info | Threads에서 AI 콘텐츠에 레이블 지정하기 ｜ Instagram 고객 센터 | 200 | `help/69-ai_info.png` |
| 70 | crosspost | Instagram 게시물을 Facebook에 공유하기 ｜ Facebook 고객 센터 | 200 | `help/70-crosspost.png` |
| 71 | crosspost | Facebook에 Instagram 스토리 공유하기 ｜ Instagram 고객 센터 | 200 | `help/71-crosspost.png` |
| 72 | crosspost | Threads에 Instagram 게시물 공유하기 ｜ Instagram 고객 센터 | 200 | `help/72-crosspost.png` |
| 73 | crosspost | Facebook에 Instagram 릴스 공유하기 ｜ Instagram 고객 센터 | 200 | `help/73-crosspost.png` |
| 74 | two_factor | Securing your Meta Account with two-factor authentication ｜ Instagram  | 200 | `help/74-two_factor.png` |
| 75 | two_factor | Securing your Meta Account with two-factor authentication ｜ Instagram  | 200 | `help/75-two_factor.png` |
| 76 | two_factor, meta_verified | About Advanced Protection on Instagram ｜ Instagram Help Center | 200 | `help/76-two_factor.png` |
| 77 | meta_verified | About Meta Verified for creators ｜ Instagram Help Center | 200 | `help/77-meta_verified.png` |
| 78 | meta_verified | 404 Error: Page Not Found ｜ Instagram for Creators | 200 | `help/78-meta_verified.png` |
| 79 | login_activity | View your recent Instagram login activity ｜ Instagram Help Center | 200 | `help/79-login_activity.png` |
| 80 | activity_status | Turn your Instagram Activity Status on or off ｜ Instagram Help Center | 200 | `help/80-activity_status.png` |
| 81 | reels_download | Who can download your Instagram reels ｜ Instagram Help Center | 200 | `help/81-reels_download.png` |
| 82 | media_reuse | Reuse of media on Instagram ｜ Instagram Help Center | 200 | `help/82-media_reuse.png` |