# claude-skills

제가 일하면서 필요해서 만든 AI 에이전트 스킬 모음입니다.
공용 스킬 표준([Agent Skills](https://agentskills.io) — 폴더마다 `SKILL.md`)을 따라, Claude Code 뿐 아니라 Codex·Gemini CLI·Cursor·GitHub Copilot 등 이 표준을 읽는 AI 에서 씁니다.
앱·웹을 혼자 만들고 SNS 를 운영하면서 «매번 손으로 하던 일»을 스킬로 옮겼습니다.

**써 보시고 쓸모 있는지, 어디가 불편한지 알려 주세요.** 그게 이 저장소를 연 이유입니다.
의견은 [이슈](https://github.com/earthquakeham/claude-skills/issues/new/choose)나 쓰레드 [@earthquakeham](https://www.threads.com/@earthquakeham) 댓글로 받습니다. 받은 의견으로 고친 것은 [변경 기록](CHANGELOG.md)에 남깁니다.

## 필요한 환경

- 공용 스킬 표준(SKILL.md)을 읽는 AI 에이전트 — Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot 등
- macOS·Linux·Windows. 스크립트는 Python 3·Node.js 로 써서 운영체제를 가리지 않습니다. 한 운영체제에서만 되는 스킬(맥 정리 등)은 안내서 «필요한 것»에 적었습니다. 지금까지 실제로 써 온 곳은 macOS 입니다.
- Claude 전용 말(`${CLAUDE_SKILL_DIR}`, 객관식 질문 도구)이 나오는 스킬은 맨 위에 «다른 AI 에서 쓸 때» 읽는 법을 적었습니다.
- 스킬 본문과 안내서는 한국어입니다.
- 스킬마다 더 필요한 프로그램(Python 3, Node.js, adb 등)은 안내서 PDF 의 «필요한 것»에 적었습니다.

## 설치

### 어느 AI 에서나 — `npx skills`

터미널에서 고르거나 하나만 넣습니다(Node.js 필요). 지금 쓰는 AI 를 알아서 찾아 그 AI 의 스킬 폴더에 넣습니다.

```bash
npx skills add earthquakeham/claude-skills            # 목록에서 고르기
npx skills add earthquakeham/claude-skills --skill <스킬 이름>
npx skills add earthquakeham/claude-skills -a codex   # 넣을 AI 를 정할 때(claude-code·codex·gemini-cli·cursor 등)
```

### 손으로

`plugins/<스킬 이름>/skills/<스킬 이름>/` 폴더를 통째로 그 AI 의 스킬 폴더에 복사합니다(예: Claude Code `~/.claude/skills/`, Codex `~/.codex/skills/`, 여러 AI 공용 `~/.agents/skills/`). 폴더 안의 `shared/` 까지 함께 옮겨야 스크립트가 돕니다.

### Claude Code 플러그인

Claude Code 입력창에 한 줄씩 붙여 넣습니다.

```
/plugin marketplace add earthquakeham/claude-skills
/plugin install <스킬 이름>@earthquakeham-skills
```

부를 때는 `/<스킬 이름>` 입니다. 같은 이름의 스킬이 이미 있으면 `/<스킬 이름>:<스킬 이름>` 으로 부릅니다.
«이렇게 말하면 불립니다»에 적은 말로 요청해도 AI 가 알아서 부릅니다.

Claude Code 에 «설치해 씀» 스킬을 한꺼번에 넣으려면 터미널에서:

```bash
claude plugin marketplace add earthquakeham/claude-skills
for s in add-service make-request make-doc make-threads make-video-2d make-video-3d make-video-avatar make-video-edit optimize-sns design login-kit seo-check setting-kit audit-docs optimize-skill cap-all cap-mob cap-pad optimize-db optimize-inspection legal-kit simulation app-release git-commit git-push make-tester-guide course-correct session-analysis session-end session-link session-note session-summary; do claude plugin install "$s@earthquakeham-skills"; done
```

지우기: `/plugin uninstall <스킬 이름>@earthquakeham-skills` · 목록 빼기: `/plugin marketplace remove earthquakeham-skills`

- **설치해 씀**: 설치하면 바로 쓸 수 있습니다.
- **참고용**: 제 작업 환경(노트 앱·개인 폴더)에 기대는 부분이 있어, 구조를 참고해 고쳐 쓰는 용도입니다.
- 스킬마다 안내서 PDF(목적·사용법·특징·한계)가 `plugins/<이름>/docs/` 에 있습니다.

## 업무

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/add-service` 가입 서비스 장부 | 가입한 외부 서비스를 즐겨찾기와 로그인 장부로 정리합니다. | 설치해 씀 | [PDF](plugins/add-service/docs/261205-add-service-안내_Kor.pdf) |
| `/make-request` 요청 추적 대장 | 흩어진 요구사항을 모아 적용 현황 엑셀 대장으로 만듭니다. | 설치해 씀 | [PDF](plugins/make-request/docs/261205-make-request-안내_Kor.pdf) |

## 콘텐츠

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/make-doc` 문서 만들기 | 회의록부터 견적서까지, 그림이 읽히는 문서를 만듭니다. | 설치해 씀 | [PDF](plugins/make-doc/docs/261205-make-doc-안내_Kor.pdf) |
| `/make-threads` 쓰레드 글 쓰기 | 대화로 쓰레드 글을 다듬고, 승인 뒤 예약합니다. | 설치해 씀 | [PDF](plugins/make-threads/docs/261205-make-threads-안내_Kor.pdf) |
| `/make-video-2d` 영상·카드뉴스 만들기 | 객관식 질문으로 좁혀 가며 쇼츠와 카드뉴스를 굽고 검증합니다. | 설치해 씀 | [PDF](plugins/make-video-2d/docs/261231-make-video-2d-안내_Kor.pdf) |
| `/make-video-3d` 3D 영상 만들기 | 장면을 코드로 짓고, 필요한 화질을 채우는 가장 빠른 도구를 골라 3D 영상을 굽습니다. | 설치해 씀 | [PDF](plugins/make-video-3d/docs/261231-make-video-3d-안내_Kor.pdf) |
| `/make-video-avatar` 말하는 사람 영상 만들기 | 사진 한 장과 대사로 말하는 사람 영상을 만들되, 금액 승인 없이는 생성이 막힙니다. | 설치해 씀 | [PDF](plugins/make-video-avatar/docs/261231-make-video-avatar-안내_Kor.pdf) |
| `/make-video-edit` 찍은 영상 편집 | 찍은 영상을 자르고, 말 없는 구간을 덜고, 이어 붙이고, 음악을 깔아 한 편으로 냅니다. | 설치해 씀 | [PDF](plugins/make-video-edit/docs/261231-make-video-edit-안내_Kor.pdf) |
| `/optimize-sns` SNS 계정 세팅 | 점검표대로 SNS 계정과 Metricool 설정을 읽고 고칩니다. | 설치해 씀 | [PDF](plugins/optimize-sns/docs/261205-optimize-sns-안내_Kor.pdf) |

## 웹·앱 화면

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/design` 웹 디자인 정리·점검 | 웹 화면의 디자인 방향을 정하고, 부품으로 굳히고, 지켜지는지 잽니다. | 설치해 씀 | [PDF](plugins/design/docs/261205-design-안내_Kor.pdf) |
| `/login-kit` 로그인·가입 입구 설계 | 랜딩부터 로그인, 가입 완료, 푸시 알림까지 한 흐름으로 설계합니다. | 설치해 씀 | [PDF](plugins/login-kit/docs/261205-login-kit-안내_Kor.pdf) |
| `/security-apply` 보안 설계 세우기 | 만들기 전에 지킬 데이터와 막을 위협을 정리합니다. | 참고용 | [PDF](plugins/security-apply/docs/261205-security-apply-안내_Kor.pdf) |
| `/security-check` 보안 점검 | 다 만든 웹·앱의 보안을 항목별로 점검합니다. | 참고용 | [PDF](plugins/security-check/docs/261205-security-check-안내_Kor.pdf) |
| `/seo-check` 검색 노출 점검 | 구글에 안 나오는 사이트의 막힌 단계 하나를 찾아 고칩니다. | 설치해 씀 | [PDF](plugins/seo-check/docs/261205-seo-check-안내_Kor.pdf) |
| `/setting-kit` 더보기 탭 짜기 | 앱의 설정·지원·약관을 ‘더보기’ 한 목록으로 모읍니다. | 설치해 씀 | [PDF](plugins/setting-kit/docs/261205-setting-kit-안내_Kor.pdf) |

## 스킬 관리

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/audit-docs` 규칙 문서 감사 | 규칙·스킬 문서가 서로, 그리고 실물과 맞는지 감사합니다. | 설치해 씀 | [PDF](plugins/audit-docs/docs/261205-audit-docs-안내_Kor.pdf) |
| `/optimize-skill` 스킬 정리 | 흩어진 스킬을 점검하고, 외부 스킬을 들일지 판단하고, 내 스킬을 누구나 쓸 수 있게 다듬어 내보냅니다. | 설치해 씀 | [PDF](plugins/optimize-skill/docs/261211-optimize-skill-안내_Kor.pdf) |

## 기기·컴퓨터

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/cap-all` 기기 전부 화면 찍기 | 붙어 있는 안드로이드 기기 전부의 화면을 한 번에 찍어 비교합니다. | 설치해 씀 | [PDF](plugins/cap-all/docs/261205-cap-all-안내_Kor.pdf) |
| `/cap-mob` 폰 화면 찍기 | 붙어 있는 안드로이드 폰 화면을 찍어 Claude 가 바로 봅니다. | 설치해 씀 | [PDF](plugins/cap-mob/docs/261205-cap-mob-안내_Kor.pdf) |
| `/cap-pad` 태블릿 화면 찍기 | 붙어 있는 안드로이드 태블릿 화면을 찍어 Claude 가 바로 봅니다. | 설치해 씀 | [PDF](plugins/cap-pad/docs/261205-cap-pad-안내_Kor.pdf) |
| `/optimize-db` DB 안정성 점검 | 가장 몰리는 날을 숫자로 정하고, 그날 DB 가 버티는지 점검합니다. | 설치해 씀 | [PDF](plugins/optimize-db/docs/261205-optimize-db-안내_Kor.pdf) |
| `/optimize-inspection` 검사 최적화 | 프로젝트에 걸린 모든 검사를 찾아 14가지 관점으로 판정하고, 고치고, 다시 검사합니다. | 설치해 씀 | [PDF](plugins/optimize-inspection/docs/261214-optimize-inspection-안내_Kor.pdf) |
| `/optimize-mac` 맥 점검·정리 | 맥을 다섯 축으로 진단하고, 지우지 않고 보관소로 옮겨 정리합니다. | 참고용 | [PDF](plugins/optimize-mac/docs/261205-optimize-mac-안내_Kor.pdf) |
| `/optimize-space` 프로젝트 폴더 정리 | 폴더의 모든 파일에 판정을 붙여, 기능을 깨지 않고 가볍게 정리합니다. | 참고용 | [PDF](plugins/optimize-space/docs/261205-optimize-space-안내_Kor.pdf) |

## 프로젝트

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/legal-kit` 법 항목 챙기기 | 내 앱이 지켜야 할 법 항목을 뽑고, 반영하고, 테스트로 지킵니다. | 설치해 씀 | [PDF](plugins/legal-kit/docs/261205-legal-kit-안내_Kor.pdf) |
| `/pjt-check` 문서와 실물 대조 | 설계 문서·DB·코드·테스트가 서로 어긋났는지 양방향으로 찾습니다. | 참고용 | [PDF](plugins/pjt-check/docs/261205-pjt-check-안내_Kor.pdf) |
| `/pjt-end` 프로젝트 종료 판정 | 프로젝트를 끝내도 되는지 증거로 판정합니다. | 참고용 | [PDF](plugins/pjt-end/docs/261205-pjt-end-안내_Kor.pdf) |
| `/pjt-start` 새 프로젝트 시작 | 코딩 전에 할 일·순서·산출물·완성 기준을 먼저 정합니다. | 참고용 | [PDF](plugins/pjt-start/docs/261205-pjt-start-안내_Kor.pdf) |
| `/simulation` 실규모 사용 시뮬레이션 | 가상 조직을 실제 규모로 만들고, 처음부터 끝까지 직접 눌러 봅니다. | 설치해 씀 | [PDF](plugins/simulation/docs/261205-simulation-안내_Kor.pdf) |

## 출시·배포

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/app-clone` 다른 OS로 앱 옮기기 | 안드로이드 앱을 아이폰으로(또는 반대로) 옮기고 두 앱을 계속 맞춰 둡니다. | 참고용 | [PDF](plugins/app-clone/docs/261205-app-clone-안내_Kor.pdf) |
| `/app-release` 앱 출시 절차 | 버전 올리기부터 연혁 갱신까지 앱 출시를 정해진 순서로 진행합니다. | 설치해 씀 | [PDF](plugins/app-release/docs/261211-app-release-안내_Kor.pdf) |
| `/git-commit` 날짜 붙은 커밋 | 변경을 읽고 날짜·종류가 붙은 커밋 메시지를 제안합니다. | 설치해 씀 | [PDF](plugins/git-commit/docs/261205-git-commit-안내_Kor.pdf) |
| `/git-push` 올리고 버전 달기 | 원격 저장소에 올리면서 다음 버전 번호를 제안합니다. | 설치해 씀 | [PDF](plugins/git-push/docs/261205-git-push-안내_Kor.pdf) |
| `/make-tester-guide` 테스터 안내서 PDF | 내부 테스터용 참여·설치 안내서 PDF를 안드로이드·아이폰 두 벌로 만듭니다. | 설치해 씀 | [PDF](plugins/make-tester-guide/docs/261205-make-tester-guide-안내_Kor.pdf) |

## 작업 기록

| 스킬 | 하는 일 | 상태 | 안내서 |
|---|---|---|---|
| `/course-correct` 어긋난 자리 되짚기 | Claude 와 방향이 어긋났을 때 왜 그렇게 됐는지 거꾸로 짚어 봅니다. | 설치해 씀 | [PDF](plugins/course-correct/docs/261205-course-correct-안내_Kor.pdf) |
| `/session-analysis` 내 작업 성향 원장 | 쌓인 세션 노트에서 내가 되풀이한 요구를 근거 달린 원칙으로 모읍니다. | 설치해 씀 | [PDF](plugins/session-analysis/docs/261205-session-analysis-안내_Kor.pdf) |
| `/session-end` 세션 마무리 인계 | 세션을 기록하고 다음 세션에 붙여 넣을 인계 메모를 만듭니다. | 설치해 씀 | [PDF](plugins/session-end/docs/261205-session-end-안내_Kor.pdf) |
| `/session-link` 지난 세션 이어받기 | 이 프로젝트의 지난 세션을 목록으로 보고 골라서 이어받습니다. | 설치해 씀 | [PDF](plugins/session-link/docs/261205-session-link-안내_Kor.pdf) |
| `/session-note` 세션 기록 남기기 | 세션에서 묻고 정한 것을 질문·결론 쌍으로 옵시디언에 남깁니다. | 설치해 씀 | [PDF](plugins/session-note/docs/261205-session-note-안내_Kor.pdf) |
| `/session-summary` 세션 노트 합치기 | 흩어진 비슷한 세션 노트를 주제별로 한 노트에 모읍니다. | 설치해 씀 | [PDF](plugins/session-summary/docs/261205-session-summary-안내_Kor.pdf) |

## 보안

스킬에는 글뿐 아니라 스크립트(`tools/`, `shared/`)가 들어 있습니다. 설치 전에 열어 보시길 권합니다.
스크립트가 스스로 무언가를 내려받아 설치하지는 않습니다. 필요한 프로그램이 없으면 설치 방법을 알려 주고 멈춥니다. 비밀 키는 들어 있지 않고, 필요한 키는 각자 `.env` 파일에 둡니다.

아래 스킬은 파일을 지우거나, 밖으로 보내거나, 돈이 드는 일을 합니다. 모두 실행 전에 무엇을 할지 보여 주고 승인을 받도록 적혀 있습니다.

- 지우기: `optimize-mac` · `optimize-space` · `session-summary` · `simulation`
- 밖으로 보내기: `app-release` · `git-push` · `make-threads` · `optimize-sns`
- 돈이 드는 AI 호출: `make-video-2d` · `make-video-avatar`

스킬 안 `shared/hooks/` 의 훅은 설치만으로는 켜지지 않습니다. 쓰려면 직접 settings.json 에 등록해야 합니다.

## 라이선스

MIT
