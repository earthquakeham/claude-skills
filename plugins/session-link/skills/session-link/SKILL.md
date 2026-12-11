---
name: session-link
description: 현재 프로젝트의 과거 세션을 모아 「시간·주요 내용·다음에 할 일」로 보여주고, 사용자가 고른 세션을 이어받는다. 옵시디언 세션 노트와 아직 정리되지 않은 대화 기록을 함께 훑으며, 선택 후 브리핑·작업 큐·[[링크]] 기록까지 수행. "지난 세션 이어서", "어디까지 했더라", "이전 작업 이어받자", "과거 세션 불러와" 요청 시 사용. (모든 프로젝트 공용)
argument-hint: [선택: 검색어 | 개수(숫자) | 전체]
allowed-tools: Bash, Read, Edit, Write, AskUserQuestion
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

# /session-link — 과거 세션 이어받기

## 의도
지금 이 프로젝트에서 **예전에 무엇을 하다 멈췄는지**를 찾아 그 자리에서 이어서 일하게 한다.
`/session-note`·`/session-end` 가 **남기는** 쪽이라면, 이 스킬은 그것을 **꺼내 쓰는** 쪽이다.

**이 스킬은 기록을 만들지 않는다.** 세션 노트를 새로 만들거나 고쳐 쓰지 않는다(그 일은 `/session-note` 것이다).
남기는 것은 ⓐ 과거 노트 끝의 「이어짐」 한 줄과 ⓑ 링크 대기 파일뿐이다.

## 고정 경로 (SSoT — `/session-note` 와 같은 자리를 본다)
- 세션 노트: `python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py where` 가 알려 주는 폴더(맥 기본: iCloud 옵시디언 볼트의 `3.Development/1.History/`). 종료 3(없음)이면 사용자에게 노트 폴더를 한 번 묻고 `~/.config/claude-skills/session-notes.json` 에 `{"root": "<3.Development 폴더>"}` 로 적는다
  (iCloud 경로 — 셸에서 반드시 따옴표로 감싼다.)
- 대화 기록: `~/.claude/projects/<슬러그>/<세션ID>.jsonl`
- 링크 대기: `~/.claude/session-links/<세션ID>.md` (`/session-note` 가 `## 관련` 에 병합하고 **소비 표시**를 남긴다 — 지우지 않는다)

## 입력
- `$ARGUMENTS` 없음 → 이 프로젝트의 최근 세션 **12개**
- 숫자 → 그 개수만큼 (예: `30`)
- `전체` → 프로젝트를 가리지 않고 모든 세션
- 그 밖의 텍스트 → 주제·내용 부분일치 필터 (예: `지오펜스`)

---

## 실행 절차

### 1) 현재 위치 확인
```bash
PROJ=$(basename "$(pwd)")                              # 예: App_Example
KEY=$(echo "$PROJ" | sed 's/.*[_-]//' | tr 'A-Z' 'a-z')  # 예: exampleb — 프로젝트가 이사했을 때를 위한 핵심어
SLUG=$(pwd | sed 's/[^A-Za-z0-9]/-/g')
SID=$(basename "$(ls -t ~/.claude/projects/"$SLUG"/*.jsonl 2>/dev/null | head -1)" .jsonl)
HIST="$(python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py where)"
```
- **`$SID` 는 현재 세션이다. 후보에서 반드시 뺀다** — 자기 자신을 이어받을 수는 없다.
- 시작 시 **소비되지 않은 대기 파일**이 있으면 그 사실을 한 줄로 알린다
  (`/session-note` 가 아직 안 돌았다는 뜻 — 조용히 쌓이면 링크가 영영 안 붙는다):
  ```bash
  grep -L "consumed:" ~/.claude/session-links/*.md 2>/dev/null
  ```

### 2) 후보 모으기 — 두 갈래를 합친다
⚠️ **History 경로에는 공백이 있을 수 있다**(맥 기본 자리는 `Library/Mobile Documents`). `grep -l ... | xargs ls -t` 는 공백에서
쪼개져 **한 건도 못 찾는다** — 실측으로 걸렸다. 반드시 `tr '\n' '\0' | xargs -0` 을 쓴다.

**ⓐ 정리된 세션(옵시디언 노트)**
```bash
# 최신순 정렬 — 공백 경로 안전
grep -l "^project: $PROJ\$" "$HIST"/*.md 2>/dev/null | tr '\n' '\0' | xargs -0 ls -t
# 0건이면 이사·개명을 의심해 핵심어로 재시도
ls "$HIST" | grep -i "$KEY"
```
각 노트에서 뽑는다:
```bash
grep -m1 "^session:" "$f"; grep -m1 "^updated:" "$f"
awk '/^## 세션 요약/{f=1;next} f&&NF{print;c++} c==2{exit}' "$f"   # 요약 앞 2줄
grep -m1 '^\*\*현재 상태\*\*'   "$f"
grep -m1 '^\*\*다음에 할 일\*\*' "$f"   # 이어받기의 핵심 재료
```

**ⓑ 미정리 세션(노트가 없는 대화 기록)**
```bash
KNOWN=$(python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py known)   # sessions: 목록까지 — 흡수된 세션을 미정리로 잘못 잡지 않는다
ls -t ~/.claude/projects/ | grep -i "$KEY"      # 이사 전 경로의 기록까지 함께 훑는다
for j in $(ls -t ~/.claude/projects/"$SLUG"/*.jsonl); do
  id=$(basename "$j" .jsonl)
  [ "$id" = "$SID" ] && continue                # 현재 세션 제외
  echo "$KNOWN" | grep -q "$id" && continue     # 이미 정리된 것 제외
  first=$(head -80 "$j" | jq -r 'select(.type=="user") | .message.content
          | if type=="string" then . else (.[0].text // empty) end' 2>/dev/null \
          | grep -v '^<' | grep -v '^$' | head -1 | cut -c1-55)
  echo "$(date -r "$j" '+%m-%d %H:%M')  ${id:0:8}  ${first:-（발췌 실패）}"
done
```
`grep -v '^<'` 은 `<system-reminder>`·도구 결과를 걷어낸다. 발췌가 비면 「（발췌 실패）」로 두고 **버리지 않는다**
— 안 보이는 세션이 생기는 것보다 거친 줄이 낫다.

**합치기** — 두 갈래를 **시각 역순**으로 한 줄에 세우고, 요청 개수(기본 12)까지 자른다.
검색어가 있으면 주제·요약·첫 요청에 부분일치하는 것만 남긴다.

### 3) 보여주고 고르게 하기
먼저 **표로 전부** 출력한다(번호 · 날짜 · 주제 · 주요 내용 · 다음에 할 일 · 상태).
상태는 `정리됨`(노트 있음) / `미정리`(대화 기록만) 둘이다.

그다음 **AskUserQuestion 으로 고르게 한다**(`multiSelect: true`).
⚠️ **선택카드는 옵션이 4개까지다.** 그래서 카드에는 **최근 3개**만 싣고, 네 번째는
「표에서 번호로 지정」으로 두어 사용자가 자유 입력(예: `7`, `3,5`)으로 고를 수 있게 한다.
표에 없는 것을 찾으면 개수·검색어 인자를 알려 준다.

### 4) 이어받기 — 고른 뒤 네 가지를 한다
#### (1) 브리핑 [항상]
고른 세션(들)을 읽어 **하나로 합쳐** 제시한다:
- **거기까지 한 일** — 세션 요약 + 인계의 「현재 상태」
- **멈춘 자리** — 인계의 「다음에 할 일」
- **알아야 할 것** — 인계의 「참고」(확정된 방향·보류된 질문·주의사항)
- 필요하면 질문·결론의 **제목만** 목록으로(본문은 물어볼 때 펼친다)

여러 개를 골랐으면 시간순으로 합치되 **상충하면 최신 세션이 이긴다.** 상충한 지점은 숨기지 말고
「A 에서는 X, 뒤에 Y 로 바뀜」처럼 한 줄로 드러낸다.
**미정리 세션**은 jsonl 에서 사용자 메시지와 어시스턴트 최종 답변만 뽑아(도구 로그·`<system-reminder>` 제외) 그 자리에서 요약한다.

#### (2) 작업 큐 세우기 [항상]
「다음에 할 일」을 항목으로 쪼개 이번 세션의 작업 목록으로 세운다.
⚠️ **프로젝트에 진도판이 있으면 진도판이 우선이다.** 프로젝트 `CLAUDE.md` 가 진도·재개 포인터
(`STATE.yaml` · `next_action` 같은 것)를 SSoT 로 지정했다면 **그것을 먼저 읽고**, 인계 메모는 보조로 쓴다.
둘이 어긋나면 **큐를 세우기 전에 어긋난 사실을 사용자에게 알린다** — 낡은 인계가 진도판을 덮으면 표류한다.

#### (3) 링크 남기기 [노트가 있는 세션에 한함]
- **과거 노트 끝**에 아래를 append 한다(기존 내용 수정 금지 · 섹션이 이미 있으면 줄만 추가):
  ```markdown

  ## 이어짐
  - <YYYY-MM-DD> 세션 `<현재 세션ID 앞 8자>` 가 이어받음
  ```
- **이번 세션 쪽**은 아직 노트가 없으므로 대기 파일에 적어 둔다:
  ```bash
  mkdir -p ~/.claude/session-links
  # ~/.claude/session-links/$SID.md 에 한 줄씩 append (중복 제거)
  # - [[2026-09-16_App_ExampleB_장치기준서와테스트배포]]
  # 노트 이름은 지금 이름으로 적는다(흡수·개명됐으면 받는 노트): python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py resolve <이름>
  ```
  파일 형식은 `[[노트이름]]` 한 줄씩이고, `/session-note` 가 이를 `## 관련` 에 병합한 뒤
  맨 끝에 `<!-- consumed: YYYY-MM-DD -->` 한 줄을 붙인다. **파일을 지우지 않는다**(전역 가드레일 — 삭제는 사용자 동의 사항).
- 미정리 세션은 링크할 노트가 없다 — **대기 파일에 적지 않고**, 대신 브리핑 끝에
  「이 세션은 아직 정리되지 않았다(`/session-note 과거` 로 정리 가능)」고 한 줄 알린다.

#### (4) 여러 개 선택 허용
2~3개를 함께 고를 수 있다. 위 (1)~(3)을 고른 전부에 적용한다.

### 5) 보고
이어받은 세션 수 · 브리핑 · 세운 작업 큐 · 링크를 남긴 곳을 간결히 보고하고,
**바로 첫 작업으로 들어간다**(「시작할까요?」를 묻지 않는다 — 전역 「자율 진행 기준」).

---

## 감시자
- **대기 파일이 소비되지 않으면** 다음 `/session-link` 실행이 1)에서 경고한다 〔`grep -L consumed:` — 이 스킬 1단계〕
- **진도판과 인계 메모의 충돌**은 (2)에서 사람에게 보고한다 〔⚠️ 미강제 — 기계가 읽는 자리가 없다〕
- **노트 `session:` ID 와 jsonl 파일명의 대응**이 깨지면 미정리로 잘못 잡힌다 〔⚠️ 미강제〕
