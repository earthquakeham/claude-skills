# 웹 검색(SEO)·AI 답변(AEO) 기준

웹을 운영에 내거나 스토어용 앱을 만들 때, 그 저장소의 웹이 검색과 AI 답변에 읽히는 상태인지 본다.
검사는 `${CLAUDE_SKILL_DIR}/shared/scripts/app-release/seo_check.py`, 막는 것은 `${CLAUDE_SKILL_DIR}/shared/hooks/seo_release_gate.py` 다. 2026-12-26 사용자 지시로 만들었다.

앱스토어 안의 노출은 `aso.md` 가 맡는다. 이미 낸 사이트가 왜 안 나오는지 진단하는 일은 `/seo-check`, AI 답변에 더 인용되게 글을 다듬는 일은 `/ai-seo` 다.
**이 검사는 준비만 본다.** 0 이어도 순위나 인용을 보장하지 않는다.

## 웹 프로필

웹 폴더에 `seo.json` 을 한 번 만들고 계속 쓴다. 경로는 그 폴더 기준이다.

```json
{
  "site": "https://example.com",
  "branches": ["main"],
  "pages": [{"path": "/", "files": ["app/layout.tsx", "app/page.tsx"]}],
  "robots": "app/robots.ts",
  "sitemap": "app/sitemap.ts",
  "never": ["없는 기능을 가리키는 말"],
  "engines": {"google": "2026-12-26", "naver": "", "bing": ""},
  "indexnow": "<키>",
  "allow": {"공유그림": "예외로 두는 까닭"}
}
```

- `branches` 는 푸시하면 운영에 나가는 갈래다. 푸시로 배포하지 않으면 `[]`. 안 적으면 `main`·`master` 로 본다.
- `files` 에는 그 화면의 제목·설명·본문을 정하는 파일을 적는다. 검색에서 처음 만날 화면만 넣는다.
- `never` 는 정규식이다. 꺼 둔 기능이나 하지 않는 일을 적는다.
- 검색에 올리지 않는 웹(사내 도구·로그인 뒤 화면)은 `{"internal": "까닭"}` 만 적는다.
  로그인 뒤가 고객 정보라도 **누구나 보는 소개 화면이 있으면 여기 해당하지 않는다** — 사이트 기본값은 막음으로 두고 소개·기능·약관만 연다(예: 예시앱 `app/src/lib/search.ts`).
- `engines` 는 검색엔진에 등록을 마친 날이다. `indexnow` 는 바뀐 주소를 알릴 때 쓰는 키다(아래 '검색엔진 등록').
- `live` 는 `--live` 가, `submitted` 는 `--submit` 이 적는다. 손으로 고치지 않는다.

## 기준

| 규칙 | 내용 | 관점 | 근거 | 결과 |
| :--- | :--- | :--- | :--- | :--- |
| 제목 · 설명 | 화면마다 있다 | SEO | 구글 기본 | 막음 |
| 대표주소 | canonical 이 자기 주소를 가리킨다 | SEO | 구글 대표주소 | 막음 |
| 색인차단 | noindex 나 robots 로 스스로 막지 않는다 | SEO | 구글 기본 | 막음 |
| 로봇파일 · 사이트맵 | robots 가 사이트맵을 알리고, 사이트맵에 그 화면이 있다 | SEO | 판단(없어도 색인은 되지만 발견이 늦다) | 막음 |
| 공유그림 | 메신저·SNS 에 붙였을 때 그림이 뜬다 | SEO | 판단 | 막음 |
| 본문글자 | 자바스크립트 없이 300자 이상 읽힌다 | AEO | 판단(구글은 자바스크립트를 돌리지만 다른 AI 로봇은 보장하지 않는다) | 막음 |
| AI로봇 | 검색·답변용 로봇을 막지 않는다 | AEO | OpenAI · Perplexity · Claude | 막음 |
| 구조정보 · 질문답 | 적었다면 깨지지 않고, 질문이 화면에도 보인다 | AEO | 판단(보이지 않는 것을 적으면 믿음을 잃는다) | 막음 |
| 없는기능 | `never` 의 말이 없다 | AEO | 판단(AI 가 그대로 옮긴다) | 막음 |
| 검색등록 · 검색알림 | 구글·네이버·Bing 등록, IndexNow 키 | SEO · AEO | 아래 '검색엔진 등록' | 권고 |
| 큰제목 · 구조정보없음 · 질문답없음 | h1 하나, JSON-LD, 자주 묻는 질문 | AEO | 판단 | 권고 |

본문글자와 큰제목은 소스가 `.html` 일 때만 배포 전에 보인다. 그 밖에는 `--live` 가 실제 주소에서 잰다.

## 순서

1. `seo_check.py <seo.json>` 이 0 이 될 때까지 고친다. 1 은 위반, 3 은 검사하지 못한 것이고 둘 다 배포하지 않는다.
2. 배포가 끝나면 `seo_check.py <seo.json> --live` 로 실제 주소를 잰다. 소스에는 있는데 화면에 안 나가는 것이 여기서 드러난다.
   60일 넘게 안 재면 1번이 3 으로 막는다. 잰 결과가 위반이어도 다음 배포는 막지 않는다. 고친 것을 내보내야 하기 때문이다.
3. `seo_check.py <seo.json> --submit` 으로 바뀐 주소를 네이버·Bing 에 알린다. 배포할 때마다 한 번이면 된다.
4. `권고 [검색등록]` 이 나오면 아래 표대로 등록한다. 사이트마다 처음 한 번만 한다.

운영 갈래 푸시·`gh pr merge`·`vercel --prod`·`firebase deploy`·`wrangler deploy`·`npm run deploy`·스토어용 빌드는 훅이 1번을 돌려 0 이 아니면 막는다.
웹 설정 파일이 있는데 `seo.json` 이 없어도 막는다. 〔`${CLAUDE_SKILL_DIR}/shared/hooks/seo_release_gate.py`〕
사용자가 터미널이나 브라우저에서 직접 하는 배포, MCP 도구로 하는 배포는 훅이 못 본다 〔미강제〕

## 검색엔진 등록

| 어디 | 왜 | 사용자가 할 일 | Claude 가 할 일 |
| :--- | :--- | :--- | :--- |
| 구글 서치 콘솔 | 구글 검색과 구글 AI 답변. 바뀐 주소를 자동으로 받지 않아 등록이 꼭 필요하다 | 구글 로그인 | 속성 추가 · 확인 코드 넣고 배포 · 사이트맵 제출 · 색인 요청(`/seo-check` 0단계) |
| 네이버 서치어드바이저 | 네이버 검색. 구글과 따로 등록한다 | 화면 전체(아래 절차) | 확인 코드 넣고 배포 · 배포 때마다 `--submit` |
| Bing 웹마스터 도구 | Bing 검색과 코파일럿 | 로그인, 구글 계정 연결 허용 | 구글에서 사이트 가져오기 · 배포 때마다 `--submit` |

네이버는 Claude 의 브라우저 도구가 들어가지 못한다(2026-12-26 확인). 다른 길로 열려고 하지 않는다. 한 단계씩 안내하고, 끝났다는 말을 들은 뒤 다음으로 간다.

1. 사용자: https://searchadvisor.naver.com 에 로그인해 '웹마스터 도구' 에서 사이트 주소(`https://` 포함)를 추가한다.
2. 사용자: '사이트 소유확인' 화면을 캡처해 보낸다. 'HTML 태그' 의 `content="…"` 글자를 확대해 읽는다. 화면에 공개되는 값이라 채팅으로 받아도 된다. 확인 버튼은 아직 누르지 않는다.
3. Claude: 첫 화면 head 에 `naver-site-verification` 으로 넣고 배포한 뒤, 실제 주소에서 보이는지 확인한다.
4. 사용자: 'HTML 태그' 를 고르고 '소유확인' 을 누른다. 처음에는 'HTML 파일 업로드' 가 골라져 있어 그대로 누르면 실패한다.
5. 사용자: '요청 → 사이트맵 제출' 에 전체 주소(`https://<사이트>/sitemap.xml`)를 넣고 '확인' 을 누른다. '제출된 사이트맵' 에 날짜가 나오면 끝이다.

메뉴 이름은 네이버가 바꿀 수 있다. 화면이 다르면 본 이름으로 이 표를 고친다.
구글 확인 파일(`google….html`)은 계정마다 하나라 다른 사이트에도 같은 파일을 쓴다. 등록 전에 그 파일을 먼저 배포해 두면 서치 콘솔이 주소를 넣자마자 자동으로 확인한다(2026-12-26 유스텍·Web_Example 에서 확인).

Bing 은 구글 서치 콘솔의 사이트를 가져오면 따로 확인하지 않아도 된다. 구글 등록을 먼저 끝낸다.

1. Claude: 서치 콘솔을 열어 그 사이트가 등록된 구글 계정을 확인하고 알려 준다.
2. 사용자: https://www.bing.com/webmasters/about 의 'Sign In → Google' 에서 그 계정으로 로그인한다.
3. Claude: 'Import' 를 눌러 안내 화면까지 연다.
4. 사용자: 'Continue' 를 누르고 구글 화면에서 허용한다.
5. Claude: 목록에서 이번 사이트만 남기고 가져온다. 처음에는 그 계정의 사이트가 모두 골라져 있고 주소가 잘려 보이므로 글자를 읽어 확인한다.
6. Claude: 처음 화면으로 돌아오면 `/webmasters/sitemaps?siteUrl=<사이트>` 를 열어 등록됐는지 본다.

마치면 `engines` 에 날짜를 적는다. 확인 코드는 지우지 않는다. 지우면 확인이 풀린다.

**IndexNow 키**는 사이트마다 하나다. 영문·숫자 32자를 만들어 공개 폴더에 `<키>.txt`(내용도 키)로 두고 `indexnow` 에 적는다. 비밀값이 아니라 누구나 볼 수 있는 확인용 글자다.
다국어 주소 처리나 로그인 가드가 `<키>.txt` 를 가로채지 않는지 본다. `--submit` 은 그 파일이 실제로 열려야 보낸다.
한 번 보내면 참여 검색사가 나눠 받는다. 받았다는 뜻일 뿐 색인을 보장하지 않는다.

## 쓰지 않는 근거

- 'FAQ 표시를 달면 구글 결과가 넓어진다': 구글은 이 기능을 2026-05-07 부터 보여 주지 않는다. 그래서 막지 않고 권고만 한다.
- 'llms.txt 를 두면 AI 가 더 인용한다': 효과를 보인 공식 근거를 못 찾았다. 검사하지 않는다.
- '학습용 로봇(GPTBot)을 막으면 답변에서 빠진다': OpenAI 는 검색용 로봇과 따로 다룬다. 막을지는 사용자가 정한다.

## 근거

| 이름 | 문서 |
| :--- | :--- |
| 구글 기본 | https://developers.google.com/search/docs/essentials |
| 구글 대표주소 | https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls |
| 구글 AI | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide |
| 네이버 IndexNow | https://searchadvisor.naver.com/guide/indexnow-about |
| IndexNow | https://www.indexnow.org/faq |
| Bing 가져오기 | https://blogs.bing.com/webmaster/september-2019/Import-sites-from-Search-Console-to-Bing-Webmaster-Tools |
| 구글 변경 기록 | https://developers.google.com/search/updates |
| OpenAI | https://developers.openai.com/api/docs/bots |
| Perplexity | https://docs.perplexity.ai/docs/resources/perplexity-crawlers |
| Claude | https://support.claude.com/en/articles/8896518 |

공식 문서는 바뀐다. 반년이 지나면 이 표를 다시 읽고 고친다 〔미강제〕
