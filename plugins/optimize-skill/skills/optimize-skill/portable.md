# 공유용 범용 기준: 남의 컴퓨터에서도 도는 스킬

GitHub 등으로 남에게 나누는 스킬은 어떤 사용자·운영체제·폴더 구조에서도 돌아야 한다.
동시에 내 컴퓨터에서의 본래 기능은 그대로 유지한다. 둘 다 지키는 방법은 하나다:
"내 환경에만 있는 것은 **있으면 쓰고, 없으면 대신할 길로 가거나 알리고 건너뛴다**".

| 번호 | 규칙 | 고치는 법 | 지키는 검사 |
|---|---|---|---|
| U1 | 개인 경로를 적지 않는다(`/Users/<이름>`, `<설정 저장소>`, 개인 드라이브) | 스킬 자기 파일은 `${CLAUDE_SKILL_DIR}`, 사용자 자료는 U3 설정, 작업 폴더는 "현재 프로젝트" | 〔`tools/portable_check.py` U1〕 |
| U2 | 한 운영체제 전용 명령·경로는 갈래를 둔다 | 스크립트: `platform.system()`·`uname` 으로 나눠 macOS / Linux / Windows 길을 둔다(예: 클립보드 `pbcopy` / `xclip -selection clipboard`·`wl-copy` / `clip`, 열기 `open` / `xdg-open` / `start`). 본래 한 OS 용 스킬(예: 맥 점검)은 SKILL.md 에 `<!-- portable: macos-only -->` 를 적고, 다른 OS 에서는 "이 스킬은 macOS 전용"이라 알리고 멈춘다 | 〔`portable_check.py` U2〕 |
| U3 | 개인 앱·자료(노트 볼트·드라이브·계정)는 설정으로 받는다 | 첫 실행에 한 번 묻고 `~/.config/claude-skills/<스킬>.json` 에 저장한다. 다음부터 읽는다. 없는 앱이면 "그 단계 없이" 진행하고 알린다 | 〔`portable_check.py` U3 — SKILL.md 가 그 설정 자리를 말하는가〕 |
| U4 | 내 전용 도구(`dot.py` 등)는 조건을 걸어 부른다 | "있으면 돌리고, 없으면 건너뛴다"를 같은 줄에 적는다. 꼭 필요하면 스킬 안에 넣는다 | 〔`portable_check.py` U4〕 |
| U5 | 빈 집에서도 깨지지 않는다 | `--selftest` 를 가진 스크립트는 HOME 이 빈 폴더여도 통과해야 한다. 자료가 없으면 "없음/모름"을 내고, 조용히 "문제 없음"을 내지 않는다 | 〔`portable_check.py --run` U5〕 |
| U6 | 필요한 프로그램을 밝히고 확인한다 | 쓰기 전에 있는지 보고(`command -v`·`shutil.which`), 없으면 운영체제별 설치 방법을 알리고 멈춘다. 스스로 설치하지 않는다 | 〔미강제: 안내서 "필요한 것"과 대조는 사람이 본다〕 |
| U7 | 말과 출력은 사용자 언어를 따른다 | 본문 언어는 그대로 두되, 결과물 언어는 사용자 요청을 따른다 | 〔미강제〕 |
| U8 | 공용 스킬 표준(Agent Skills) 머리말을 지킨다 — Claude 말고 Codex·Gemini CLI·Cursor·Copilot 도 같은 `SKILL.md` 를 읽는다 | `name` = 폴더 이름(소문자·숫자·하이픈, 64자 안) · `description` 있음(1024자 안) · 스크립트는 셸보다 Python 3·Node.js(Windows 에서도 돈다) | 〔`portable_check.py` U8〕 |
| U9 | 한 AI 전용 값에 기대지 않는다 | 스크립트 안 `CLAUDE_*` 환경 변수·`~/.claude/…` 자리는 «자기 파일 위치(`__file__`)·환경 변수 덮어쓰기·있으면 쓰기» 중 하나를 같은 줄에 둔다. SKILL.md 의 Claude 전용 말(`${CLAUDE_SKILL_DIR}`·AskUserQuestion·`/명령`)은 내보내기가 맨 위에 «다른 AI 에서 쓸 때» 읽는 법을 붙인다 | 〔`portable_check.py` U9 · `publish.py add_agent_note`·`fix_code_vars` `--selftest`〕 |

## 판정

- U1~U5·U8·U9 모두 통과 → 공개 상태 '설치해 씀'. 하나라도 걸리면 '참고용'. 내보내기 도구가 자동으로 적는다.
- "AI 가 알아서 맞춰 준다"에 기대지 않는다. 글 지시는 Claude 가 돌아가지만, 경로가 박힌 스크립트는 오류 없이 틀린 결과를 내고 Claude 는 그것을 믿는다.

## 나누는 길(설치)

공개 저장소는 세 길로 설치된다 — 하나만 쓰는 사람을 기준으로 쓰지 않는다.

1. **어느 AI 에서나**: `npx skills add <저장소> [--skill <이름>] [-a <AI>]` — 저장소의 `SKILL.md` 를 찾아 그 AI 의 스킬 폴더에 넣는다(2026-12-08 codex·gemini-cli 로 빈 집 설치 확인).
2. **손으로**: `plugins/<이름>/skills/<이름>/` 폴더를 통째로(`shared/` 포함) AI 의 스킬 폴더에 복사.
3. **Claude Code 플러그인**: `/plugin marketplace add` → `/plugin install`.

함께 넣은 규칙 문서(`shared/governance`)의 내 컴퓨터 링크(`file://…`)는 내보내기가 함께 든 사본으로의 상대 링크로 바꾸고, 사본이 없으면 글만 남긴다(`publish.py relink_docs`).

## 고칠 때 지킬 것

- 내 컴퓨터에서 고친 전후 결과가 같아야 한다(본래 기능 유지): 고친 스크립트는 내 환경에서 한 번, 빈 집에서 한 번 돌린다.
- 원본(직접 만든 스킬)을 고친다. 공개 사본만 고치면 다음 내보내기에서 사라진다.
