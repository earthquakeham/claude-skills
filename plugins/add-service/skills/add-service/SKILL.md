---
name: add-service
description: Use when 개발·사업 과정에서 외부 서비스(호스팅·DB·메일·결제·AI·스토어·콘솔 등)에 새로 가입했거나 로그인 주소·가입 계정·로그인 방식이 바뀌어, 그 서비스를 Chrome 즐겨찾기 [Service] 폴더와 로컬 로그인 정보 장부(~/keys/services.env)에 정리해야 할 때. "/add-service", "이 서비스 즐겨찾기에 넣어", "가입한 서비스 정리", "서비스 장부에 추가", "로그인 정보 정리", "서비스 목록 보여줘" 요청에 쓴다. (모든 프로젝트 공용)
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

# /add-service — 가입한 서비스를 즐겨찾기와 로그인 장부에 정리

정본은 장부 하나다: `~/keys/services.env` (권한 600). Chrome 에 넣을 북마크 파일은 장부에서 매번 다시 만든다.
실행기: `${CLAUDE_SKILL_DIR}/add_service.py`

`/company-info` 와 용도가 다르다 — 그쪽은 회사 정보 문서(사업자 값·가입 이력·상태)이고, 이쪽은 «어디로 들어가 어느 계정으로 로그인하나»만 다룬다. 새로 가입한 서비스면 장부에 넣은 뒤 같은 세션에서 `/company-info` 쓰기도 한다(이미 했으면 건너뛴다).

## 절차

1. **장부를 먼저 본다** — 같은 서비스가 있으면 새로 넣지 않고 같은 이름으로 다시 `add` 한다(그 줄이 고쳐진다).
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/add_service.py list
   ```
2. **칸을 채운다** — 대화·작업에서 알 수 있는 것은 묻지 않는다. 모르는 계정은 비운다(짐작으로 적지 않는다).
   | 인자 | 뜻 | 규칙 |
   |---|---|---|
   | `--name` * | 즐겨찾기 이름 | 서비스의 공식 이름만. 짧게(`ImprovMX`, `Vercel`). 설명·슬로건·계정·비밀번호를 붙이지 않는다. 한 서비스에 콘솔이 둘이면 뒤에 한 낱말(`Supabase MyCompany`) |
   | `--category` * | 하위 폴더 | 아래 12개 중 하나 |
   | `--url` * | 로그인한 뒤 처음 쓰는 화면(콘솔·대시보드) | 홍보 첫 화면·추천 코드·광고 꼬리표가 붙은 주소를 쓰지 않는다. `https://` |
   | `--account` | 가입 계정(메일·아이디) | |
   | `--login` | 로그인 방식 | `google` `github` `apple` `microsoft` `kakao` `naver` `password` `magic-link` `cert`(인증서·간편인증) `none` |
   | `--note` | 한 줄 메모 | 쓰는 프로젝트·요금제·주의 |

   종류: `도메인·호스팅` `DB·백엔드` `스토어·개발자` `로그인 콘솔` `결제` `메일·알림` `AI·API` `광고·검색` `SNS·마케팅` `판매 채널` `정부·공공` `개발 도구`. 새 종류가 필요하면 실행기의 `CATEGORIES` 를 고친 뒤 넣는다(폴더가 제멋대로 늘지 않게 실행기가 목록 밖을 거부한다).
3. **넣는다.**
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/add_service.py add --name "ImprovMX" --category "메일·알림" \
     --url "https://app.improvmx.com/" --account "…" --login password --note "mycompany.club 메일 전달"
   ```
   장부가 고쳐지고 `~/Downloads/Service-bookmarks.html` 이 다시 만들어진다.
4. **Chrome 에 넣는 것은 사람이 한다**(3단계) — 실행기 출력 줄과 함께 안내한다.
   ① 북마크바의 옛 `[Service]` 폴더를 지운다(처음이면 건너뛴다) ② `chrome://bookmarks` → 오른쪽 위 ⋮ → «북마크 가져오기» → `Service-bookmarks.html` ③ 생긴 «가져온 북마크» 안의 `[Service]` 를 북마크바로 끌어낸다.
   서비스 하나만 늘었으면 다시 가져오지 않고 그 화면에서 ⌘D → 폴더 `[Service]/<종류>` → 이름을 장부 이름으로 적어도 된다.

## 하지 않는 것

- **비밀번호·API 키·토큰·인증번호를 받지도 적지도 않는다.** 비밀번호는 Chrome 비밀번호 관리자, 키는 프로젝트 `.env` 에 둔다. 실행기가 그런 말이 든 값을 거부한다. 즐겨찾기 이름에도 넣지 않는다.
- **Chrome 즐겨찾기를 스크립트로 직접 넣지 않는다** — AppleScript `make new bookmark folder` 는 계정 동기화 프로필에서 Chrome 을 죽인다(2026-12-05 실측). `AccountBookmarks` 파일도 고치지 않는다(동기화 사본이 따로 있다).
- 기존 즐겨찾기 폴더(`[Development]` 등)를 옮기거나 지우지 않는다.
- 회사 정보 문서는 고치지 않는다 — 가입 이력·상태는 `/company-info` 가 맡는다.

〔실행기 — 목록 밖 종류·로그인 방식, `https://` 아닌 주소, 비밀번호·키로 보이는 값을 거부 · `add_service.py --selftest`〕 〔⚠️ 미강제 — Chrome 에 실제로 들어갔는지, 이름이 «짧고 정확»한지는 사람·Claude 가 본다〕
