---
name: session-summary
description: 한 프로젝트의 옵시디언 세션 노트(3.Development/1.History)를 읽어 내용이 비슷한 노트를 묶고, 이름이 가장 의미 있는 기존 노트("받는 노트")에 나머지를 흡수해 주제별로 다시 짠다. 받는 노트의 이름은 되도록 지키고, 맞는 이름이 없을 때만 새 이름을 붙인다. 흡수 뒤 링크·이름 대응표·성향 원장·프로젝트 허브를 맞추고 검사가 통과해야 원본을 지운다(삭제는 동의 후). "세션 노트 정리", "노트 합치기", "비슷한 세션 묶어줘", "세션 요약 정리", "/session-summary" 요청에 쓴다. 세션 하나를 기록하는 것은 /session-note, 과거 세션을 이어받는 것은 /session-link 가 맡는다. (모든 프로젝트 공용)
argument-hint: [선택: 프로젝트 이름 — 없으면 현재 폴더]
allowed-tools: Bash, Read, Write, Edit, AskUserQuestion
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

# /session-summary — 비슷한 세션 노트를 받는 노트로 흡수

## 의도
한 프로젝트의 세션 노트는 세션마다 하나씩 생겨, 같은 주제가 여러 노트에 흩어진다. 이 스킬은 비슷한 노트를 묶어 **받는 노트** 하나에 흡수시킨다. 다시 찾아볼 때 한 곳만 열면 되게 하는 것이 목적이다.

지키는 것:
- **이름은 되도록 지킨다.** 묶음의 뜻을 담는 기존 이름이 있으면 그 노트가 받는다. 맞는 이름이 하나도 없을 때만 새 이름을 붙인다.
- **질문·결론 쌍은 하나도 버리지 않는다.** 글은 그대로 두고 자리와 `###` 번호만 바꾼다. 주제에 맞지 않는 쌍은 받는 노트 끝 `## 기타 요청` 절에 원문 그대로 모은다(2026-11-19 사용자 결정). 성향 원장(`/session-analysis`)의 횟수와 `/pjt-check` 요청 대조가 이 쌍들을 센다.
- **같은 프로젝트 안에서만 흡수한다.** 파일 이름 형식 `YYYY-MM-DD_<프로젝트>_<주제>.md` 를 지킨다. 파일 이름에 기대는 `request_scan.py`·`request_themes.py`·`generate_hubs.py` 가 그대로 돈다.
- **원본은 검사가 통과한 뒤에만, 동의받은 것만 지운다**(2026-11-19 사용자 결정 — 보관하지 않고 삭제). iCloud 노트는 git 이 아니어서 지우면 되돌릴 수 없다.

## 고정 경로
- 노트: `python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py where` 가 알려 주는 폴더(맥 기본: iCloud 옵시디언 볼트의 `3.Development/1.History/`). 종료 3(없음)이면 사용자에게 노트 폴더를 한 번 묻고 `~/.config/claude-skills/session-notes.json` 에 `{"root": "<3.Development 폴더>"}` 로 적는다 (공백이 있을 수 있다 — 따옴표 필수)
- 공용 도구: `python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py` — 노트 형식 v2·명령·종료코드의 정본은 이 파일 머리 설명이다.
- 이름 대응표: `1.History/_redirects.json` (옛 이름 → 지금 이름. 도구가 쓴다)

## 실행 절차

### 0) 대상과 기준선
```bash
HIST="$(python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py where)"
PROJ="${ARGUMENTS:-$(basename "$(pwd)")}"
{ grep -l "^project: $PROJ\$" "$HIST"/*.md; ls "$HIST"/*_"$PROJ"_*.md; } 2>/dev/null | sort -u
python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py check; echo "check=$?"
```
- 대상 노트가 2편 미만이면 "합칠 것 없음"으로 끝낸다.
- `check=1` 이면 이미 있던 문제를 먼저 보고에 적는다. 그중 **같은 세션이 두 노트에 있는 경우**는 이 스킬이 풀 대상이다. 그 두 노트를 1단계 묶음 후보에 반드시 넣는다. 끊긴 링크는 흡수와 따로 사용자에게 알린다.
- `check=3` 은 볼트를 못 읽은 것이다. 진행하지 않는다.

### 1) 묶음 제안 → 한 번에 승인
노트마다 제목(`# …`), `## 세션 요약`, `tags`, `###` 제목들을 읽는다. 본문 전체를 다 읽을 필요는 없다.
- **묶는 기준**: 같은 기능·화면·문제·결정을 다룬다. 날짜가 가깝다는 것만으로 묶지 않는다.
- **받는 노트 고르기**: ① 이름이 묶음 전체의 뜻을 가장 잘 담는다 ② 다른 노트가 링크를 가장 많이 건다(`grep -rl "\[\[<이름>" 볼트`) ③ 둘이 같으면 오래된 쪽.
- **새 이름은 마지막 수단이다.** 받는 노트 후보의 이름이 모두 묶음의 일부만 말할 때만 새 이름을 제안한다. 날짜는 묶음에서 가장 오래된 날짜, 프로젝트는 그대로, 주제는 4~12자 한글.
- 어느 묶음에도 들지 않는 노트는 그대로 둔다.

표 하나로 보인다: 묶음 · 받는 노트(새 이름이면 옛→새) · 흡수될 노트 · 쌍 수 · **지울 파일**.
그리고 **AskUserQuestion 한 번**으로 묶음별 승인과 삭제 동의를 함께 받는다(묶음마다 진행 / 빼기). 승인 안 된 묶음은 건드리지 않는다.

### 2) 흡수 전 상태 기록
```bash
SNAP="<스크래치패드>/session-summary-snapshot.json"
python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py snapshot "$SNAP"
```

### 3) 흡수 (묶음마다)
1. 받는 노트와 흡수될 노트를 모두 v2 로 바꾼다. 쌍 번호는 각 노트 **자기 세션** 기준으로 붙는다:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py upgrade "$HIST/<노트>.md"
   ```
2. 받는 노트를 다시 쓴다(Write):
   - 머리말: `date`·`session`·`project` 는 받는 노트 것 그대로. `updated` 는 오늘. `sessions` 에 흡수 노트들의 세션을 더한다. `absorbed`·`aliases` 에 흡수 노트 이름을 더한다. `projects`·`tags` 는 합치고 중복을 뺀다.
   - `## 세션 요약`: 묶음 전체를 2~6줄로 다시 쓴다. 기간(첫 날짜 ~ 마지막 날짜)을 첫 줄에 적는다.
   - `## 질문·결론`: 쌍을 주제별로 다시 놓고 `###` 번호를 1부터 다시 매긴다. **쌍마다 `<!-- q: … -->` 줄과 `**질문(요청)**`·`**결론**` 글은 그대로 옮긴다.**
   - 주제에 맞지 않는 쌍은 맨 끝 `## 기타 요청` 아래에 같은 형식으로 둔다.
   - `## 관련`: 모든 노트의 링크를 합치고, 흡수될 노트끼리 서로 걸던 링크는 뺀다. `## 이어짐` 절도 합친다.
3. 새 이름을 붙이는 묶음이면 받는 노트를 새 이름으로 저장하고, 옛 받는 노트 파일도 지울 파일 목록에 넣는다.

### 4) 이름 대응과 링크 고치기
흡수된(또는 개명된) 이름마다:
```bash
python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py redirect "<옛 이름>" "<받는 노트 이름>"
```
이 명령은 대응표에 적고, 볼트 전체 `.md`·`2.Analysis/PROFILE.yaml`·`~/.claude/session-links/*.md` 의 `[[옛]]`·`[[옛|표시]]`·`[[…/1.History/옛|표시]]` 를 받는 노트로 바꾼다.

### 5) 지우기 전 검사 — 통과해야 6단계로 간다
원본이 남아 있으면 같은 세션이 두 노트에 있으므로, **흡수될 노트를 스크래치패드로 옮긴 상태**에서 검사한다(지운 것과 같은 상태를 만든다):
```bash
mkdir -p "<스크래치패드>/session-summary-moved"
mv "$HIST/<흡수될 노트>.md" "<스크래치패드>/session-summary-moved/"
python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py check --before "$SNAP"; echo "check=$?"
```
- `check=0` 이 아니면 **멈춘다.** 옮긴 노트를 제자리로 되돌리고(`mv` 반대 방향), 출력된 문제(쌍 수 달라짐·세션을 못 찾음·끊긴 링크·쌍 번호 겹침)를 보고한다.
- 2단계 기록에는 그때 있던 문제 목록(기준선)도 들어 있다. `--before` 검사는 기준선에 없던 문제만 실패로 센다. 그래서 이번 묶음과 무관한 옛 끊긴 링크 때문에 멈추지 않는다. 이번 흡수로 기준선 문제가 풀렸으면 그 줄은 출력에서 사라진다.

### 6) 삭제 (1단계에서 동의받은 파일만)
검사가 통과하면 스크래치패드로 옮긴 원본을 지운다. 1단계 표에 없던 파일은 지우지 않는다.

### 7) 뒤처리
```bash
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py recount; python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py verify; echo "verify=$?"
V="$(dirname "$(dirname "$HIST")")"; [ -f "$V/.claude/skills/project-hubs/scripts/generate_hubs.py" ] && (cd "$V" && python3 ".claude/skills/project-hubs/scripts/generate_hubs.py")   # 볼트에 허브 생성기가 있으면
python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py check; echo "check=$?"
```
- `recount` 는 근거 링크를 지금 노트 이름으로 다시 만든다. `verify` 가 1 이면 보고한다(원칙 정리는 `/session-analysis` 몫).
- 허브 스크립트가 `[낡은 허브 후보]` 를 내면 보고만 한다(삭제는 project-hubs 절차대로 동의 후).

### 8) 보고
묶음 수 · 흡수한 노트 수 · 새 이름을 붙인 묶음 · 지운 파일 수 · 고친 링크 수 · `check`·`verify` 종료코드를 3~5줄로 적는다. 지운 파일 이름을 모두 나열한다(되돌릴 수 없으므로).
