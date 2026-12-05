# 폰 푸시 — 권한별 항목 확정부터 두 폰에서 받기까지

로그인이 «누가 들어오는가»라면 푸시는 «들어온 사람에게 무엇을 알리는가»다. 둘 다 **계정·권한**에 묶여 있어 이 키트에 둔다.
출처는 W(예시앱 · 2026-11-15 D-747~749 · 하루에 설계 → 키 → 두 폰 수신까지 끝냈다).

> 놓치면 사람이 다치는 알림(경보)은 `alarm.md` 가 위에 얹는다 — 경보/안내 채널 · 방해금지·무음 · 앱 깨우기 · 준비 항목.

## 0. 원칙 (먼저 합의할 것)

| 원칙 | 왜 | 출처 |
|---|---|---|
| **알림함이 먼저, 푸시는 그 사본** | 푸시는 놓치고(권한 거절·폰 꺼짐·웹 사용자) 사라진다. 알림 한 줄을 표에 넣으면 트리거가 폰으로도 보낸다 — 들어오는 문이 하나라 「알림함엔 있는데 폰엔 없다」를 한 곳에서 판정한다 | W |
| **받는 사람 = 고칠 수 있는 사람** | 점주 9명에게 「자동 문자 멈춤」이 11번 갔는데 원장은 고칠 수 없는 운영 계정 일이었다. 알림함에는 두되(알 권리) **폰은 고칠 사람만** 울린다 | W |
| **바닥 «전»과 «후» 둘 다** | 잔액·장수·기한은 「적음」(미리 손쓸 시간)과 「바닥」(지금 멈춤)을 따로 보낸다. 바닥 알림만 있으면 언제나 늦다 | W |
| **밤에는 급한 것만** | 21~08시는 멈춤·바닥만 울린다. 판정은 보내는 함수 한 곳(화면·트리거마다 정하지 않는다) | W |
| **같은 일은 하루 한 번** | 알림마다 `dedup_key`(종류:대상:단계:날짜). 배치가 30분마다 돌아도 한 번만 선다 | W |
| **감시는 감시 대상 밖에서** | 「안 돎」은 아무도 말하지 않는다 — 배치는 생존 신호(마지막 성공 시각)를 남기고, 다른 예약 작업이 그것을 읽어 「N시간 성공 없음」을 알린다 | W |

## 1단계 — 프로젝트 읽기 (읽기만)

- **권한(역할)** — 관리자·점주·직원·고객 등. 로그인 승인제·역할 표에서 읽는다.
- **이미 있는 알림** — 알림함 표·종류(kind) 목록·누가 받는지. 없으면 2단계 전에 알림함부터 만든다.
- **시나리오** — 요구사항·시나리오 문서(S4 등)에서 «돈·기한·멈춤·승인·실패»가 나오는 줄을 모은다. 후보는 대개 이 다섯 갈래다:
  - 돈: 결제 실패·카드 만료·잔액 적음/바닥·환불
  - 기한: 체험 끝·구독 만료·예약 임박
  - 멈춤: 배치·외부 발송·AI 연속 실패 — **«안 돎»도 멈춤이다**
  - 승인: 가입 신청·탈퇴 요청·신고
  - 실패: 못 나간 문자·동기화 실패
- 플랫폼(웹·안드로이드·iOS), 앱 묶음 이름(패키지·bundle id), 애플 팀 ID, 서버 함수 자리·시크릿 관리 방식.

## 2단계 — 권한별 푸시 항목 확정 〔대체 제외 예외 — 항상 묻는다〕

1. 후보를 **역할 × 항목** 표로 만든다. 칸마다: 무엇이 일어났나 · 누가 고칠 수 있나 · 급한가(밤에도) · 지금 알림함에 있나 · 근거(시나리오 ID·실측).
2. AskUserQuestion **한 번에**(multiSelect): 넣을 항목 묶음 · 받는 사람 가르기(알림함만 / 폰까지) · 밤 조용히 시간 · 「적음」 기준값.
   - 선택지마다 「빼면 무엇을 늦게 알게 되나」 한 줄.
   - 실측이 있으면 적는다(예: 「지난 달 점주에게 11번 갔다 — 고칠 수 없는 일」).
3. 확정안을 결정 기록(DECISIONS 등)에 남긴다. 기준값(적음 = N장 등)도 결정이다.

> 이 게이트를 건너뛰지 않는 이유 — 항목은 DB 트리거·배치·문구·심야 규칙까지 끌고 가고, 받는 사람이 틀리면 «알림 피로 → 권한 거절»로 푸시 전체가 죽는다.

## 3단계 — 서버 구조 (한 번 만들면 항목은 줄만 는다)

```
사건(트리거·배치) → notify_<역할>(…, dedup) → 알림함 한 줄
                                              └ insert 트리거 → (토큰 있을 때만) pg_net → push-send 함수
push-send: 밤·받는 사람 판정 → 토큰 읽기 → 안드로이드 FCM v1 · 아이폰 APNs 직접 → 죽은 토큰 지움
```

- **토큰 표** `push_token(operator_id, token unique, platform, last_seen_at)` — RLS 켬, 읽기는 본인만. 쓰기는 `register_push_token`(security definer · 본인 = 인증 함수가 정함 · `on conflict(token)` 이면 **주인을 바꾼다** — 남의 폰에 로그인한 경우)와 `unregister_push_token`(로그아웃).
- **트리거는 알림 줄을 막지 않는다** — `exception when others then raise warning … return new`. 푸시 실패가 알림함까지 비우면 앞뒤가 바뀐다.
- 함수 입구는 공유 비밀값 헤더(`X-Batch-Token`)로 닫는다 — 시크릿이 없으면 **닫는다**(열지 않는다).
- **아이폰은 Firebase 를 거치지 않고 APNs 에 직접** 보낸다(.p8 ES256 JWT). 아이폰 앱에 Firebase SDK 를 안 넣어도 된다. Deno fetch 가 HTTP/2 로 닿는다(실측).
- **운영 → 시험 서버 순서로** 보낸다 — TestFlight·스토어 판은 운영, 개발 서명 판은 시험 서버 토큰이다. 운영에서 `BadDeviceToken` 이면 시험 서버로 한 번 더.
- 죽은 토큰: FCM `404`/`UNREGISTERED` · APNs `410`/`Unregistered`·두 서버 모두 `BadDeviceToken` → 그 자리에서 지운다.
- 키가 없는 쪽은 `android:no_key`/`ios:no_key` 로 돌려준다 — 한쪽 키만 있어도 다른 쪽은 나간다.
- 생존 신호: 배치가 시작·성공 때 `batch_heartbeat` 에 적고, 감시 배치가 「N시간 성공 없음」을 관리자에게 알린다(대상과 다른 예약 작업에서).

## 4단계 — 앱 (Capacitor 기준 · Expo 는 `onboarding.md` §2 «앱 방식별» 표)

> 권한을 «언제·어떤 설명 화면으로» 묻는가(온보딩 설정 단계 첫 칸 · 설명 화면 → OS 창 · «그래도 나중에»)는 `onboarding.md` §3-③·⑤ 가 정한다. 여기는 토큰·플러그인 쪽이다.

- `@capacitor/push-notifications`(Capacitor 버전에 맞춤) · `npx cap update`.
- **로그인 뒤에만** 시작한다 — 권한 확인 → `prompt` 면 한 번 묻고 → `granted` 일 때만 `register()`. 거절은 폰 설정에서만 되돌린다(다시 조르지 않는다).
- `registration` 에서 토큰을 서버에 맡긴다 · 알림을 누르면 `data.link` 가 `/` 로 시작할 때만 그 화면으로 간다.
- **로그아웃 맨 앞에서 토큰을 거둔다** — 안 거두면 다음 사람이 그 폰으로 로그인하기 전까지 앞사람 알림이 뜬다.
- 웹·e2e 에서는 아무것도 안 한다(`isNativePlatform()` 거름).
- iOS: `AppDelegate` 의 `didRegisterForRemoteNotificationsWithDeviceToken`/`didFail…` 를 Capacitor 로 넘기고, `App.entitlements` 에 `aps-environment`(development — 배포 아카이브 때 Xcode 가 production 으로 바꾼다), 두 빌드 설정에 `CODE_SIGN_ENTITLEMENTS`.
- `capacitor.config` `plugins.PushNotifications.presentationOptions: ['badge','sound','alert']` — 앱을 보고 있을 때도 아이폰 위에 띄운다(기본은 안 띄움).
- 안드로이드: `android/app/google-services.json` 이 있으면 Capacitor 템플릿 그래들이 플러그인을 스스로 켠다(없으면 「Push won't work」 로그만 남고 빌드는 된다 — 조용한 실패).

## 5단계 — 콘솔 (사용자가 로그인만, 나머지는 크롬 자동화로 할 수 있다)

> ⚠️ 키를 **새로 만드는 일**은 자격 증명 생성이다 — 각각 AskUserQuestion 으로 동의를 받는다(생성 → 시크릿 등록 → 받은 파일 삭제를 한 번에 묻는다).
> 비밀번호 입력은 하지 않는다 — 로그인 화면에서 멈추고 사용자에게 로그인만 부탁한다. 키 내용은 화면·채팅에 띄우지 않는다.

**안드로이드 (Firebase · 구글 계정)** — https://console.firebase.google.com
1. 새 프로젝트(이름 = 프로젝트명) — Gemini·애널리틱스 **끔**(필요 없다).
2. 안드로이드 아이콘 → 패키지 이름 = 앱 id(한 글자도 틀리면 안 된다) · 닉네임 = 앱 이름 · 디버그 인증서 비움 → 앱 등록.
3. `google-services.json` 받기 → 내용의 `project_id`·`package_name` 을 확인하고 `android/app/` 로 옮겨 **커밋**한다(공개용 클라이언트 설정 — 비밀이 아니다). SDK 추가 안내는 「다음」으로 넘긴다.
4. 프로젝트 설정 → 서비스 계정 → **새 비공개 키 생성** → JSON(이것은 비밀) → `type=service_account`·`project_id` 확인 → 한 줄 JSON 으로 시크릿 `FCM_SERVICE_ACCOUNT` → **받은 파일 삭제**.

**아이폰 (애플 개발자 · 유료 팀)** — https://developer.apple.com/account/resources/authkeys/add
1. Key Name(특수문자 금지) · **APNs 체크 → Configure → Environment = Sandbox & Production · Key Restriction = Team Scoped** → Save → Continue → Register. ⚠️ 이 설정은 저장 뒤 못 바꾼다 · 키는 팀당 2개까지.
2. **Key ID** 를 적고 .p8 을 받는다 — ⚠️ **한 번만** 받을 수 있다.
3. 지우기 전에 **키가 통하는지 잰다** — 가짜 기기 주소(64자 0)로 운영·시험 서버 둘 다 쏜다. `BadDeviceToken`(400)이면 키는 통과, `InvalidProviderToken`(403)이면 키·팀·Key ID 가 틀렸다:
   ```bash
   # node 로 ES256 JWT(kid=KeyID, iss=TeamID) 를 만들고(dsaEncoding: 'ieee-p1363'), curl --http2 로
   curl -s --http2 -H "authorization: bearer $JWT" -H "apns-topic: <bundle id>" -H "apns-push-type: alert" \
     -d '{"aps":{"alert":"t"}}' https://api.push.apple.com/3/device/0000…0000
   ```
4. 시크릿 `APNS_KEY_P8`(파일 내용) · `APNS_KEY_ID` (팀 ID·bundle id 는 기본값 또는 `APNS_TEAM_ID`·`APNS_TOPIC`) → **.p8 삭제**.

시크릿은 파일에서 CLI 로 넣는다(`supabase secrets set "NAME=$(cat file)"`). `secrets list` 의 값은 해시라 노출이 아니다.

## 6단계 — 두 폰에서 받기

1. 새 판을 깐다(설치 스크립트로 — 손으로 엮지 않는다). 아이폰 서명에 푸시 권한이 실렸는지 본다:
   `codesign -d --entitlements - --xml <App.app> | plutil -p - | grep aps` → `aps-environment`.
2. 안드로이드는 권한을 미리 줄 수 있다(`adb shell pm grant <pkg> android.permission.POST_NOTIFICATIONS`). 아이폰·시뮬레이터는 사람이 「허용」을 누른다(`simctl privacy … notifications` 는 막혀 있다).
3. 사용자가 **로그인** → 토큰 표에 그 플랫폼 줄이 서는지 본다(로그인 전에는 토큰이 «누구 것인지» 몰라 안 맡겨진다 — 사용자에게 이 이유를 먼저 말한다).
4. **본인 알림함에 시험 줄 하나**(사용자 동의 — 실서버 쓰기) → 받는지 본다:
   - 안드로이드: `adb shell dumpsys notification --noredact | grep android.title`
   - iOS: 애플 실리콘 맥의 **시뮬레이터도 시험 서버 푸시를 받는다** — 앱을 뒤로 보내고 `simctl io … screenshot` 으로 배너를 찍는다.
5. 시험 줄을 지운다. 결과를 실행계획·작업 이력에 «에뮬·시뮬 확인 / 실단말은 다음 판»처럼 **어디서 봤는지** 적는다.

## 함정

| 함정 | 결과 | 대신 |
|---|---|---|
| 푸시만 만들고 알림함이 없음 | 놓친 알림이 사라지고, 웹 사용자는 아무것도 못 받음 | 알림함 한 줄 → 트리거 → 푸시 |
| 모두에게 같은 알림 | 고칠 수 없는 사람이 매일 울림 → 권한 거절 | 2단계 표에서 «고칠 사람» 칸 |
| 바닥 알림만 | 늘 늦다 | 적음·바닥 두 단계 |
| 트리거 예외를 안 삼킴 | 푸시 실패가 알림 줄 insert 까지 깸 | `exception when others … return new` |
| 로그아웃이 토큰을 안 거둠 | 다음 사용자 폰에 앞사람 알림 | 로그아웃 맨 앞에서 `unregister` |
| 운영 서버로만 보냄 | 개발 판(시험 토큰)이 `BadDeviceToken` 으로 영영 안 받음 | 운영 → 시험 순서 |
| APNs 키를 Sandbox 만으로 만듦 | TestFlight·스토어 판이 안 받음(못 고친다) | Sandbox & Production |
| `google-services.json` 없이 빌드 | 빌드는 성공, 푸시만 조용히 안 됨 | 파일 커밋 · 「Push won't work」 로그 확인 |
| 새 키 파일을 다운로드 폴더에 둠 | 비밀 키가 맥에 남음 | 시크릿 등록 직후 삭제(동의 받고) |
| 검사 도는 중에 소스를 고침 | 「구운 판이 낡았다」로 수십 건 실패 — 진짜 실패가 가려짐 | 푸시 전 검사가 끝난 뒤 고친다 |
| 안드로이드 기본 채널(`fcm_fallback_notification_channel` · 중요도 3) | 상단에 튀어나오지 않고 알림줄에만 쌓인다 | 급한 알림을 띄우려면 앱이 중요도 높은 채널을 만들고 `android.notification.channel_id` 로 보낸다(W 는 아직 기본 채널) |
| 밤 판정을 서버 UTC 로 | 한국 새벽에 울림 | `(UTC시 + 9) % 24` 처럼 그 나라 시각으로 |
