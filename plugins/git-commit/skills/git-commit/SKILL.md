---
name: git-commit
description: Use when 사용자가 커밋을 직접 요청할 때 — "커밋해줘", "변경 정리해서 커밋", "커밋 메시지 만들어줘", "/git-commit". Claude 가 작업 중 한 가지 변경마다 스스로 하는 커밋에는 쓰지 않는다. 현재 위치에서 가장 가까운 Git 저장소를 감지해 변경을 분석하고, 날짜·태그 시맨틱 커밋을 제안→승인→실행. (모든 프로젝트 공용)
argument-hint: [선택: 커밋 의도나 태그 힌트]
allowed-tools: Bash, Read
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /git-commit — 시맨틱 커밋 게이트

## 의도
현재 작업 디렉터리 기준 가장 가까운 `.git` 저장소를 자동 감지하고, 변경 사항을 분석해 **`YYYY-MM-DD: [tag]: [message]`** 형식의 커밋 메시지를 제안한다. "어디를 커밋할까요?" 같은 질문 없이 본론 중심으로 진행하되, **커밋은 항상 사용자 승인 후** 실행한다.

## 입력
- `$ARGUMENTS`: (선택) 커밋 의도·태그 힌트. 없으면 diff로 자동 추론.

## 적용 표준 (SSoT — 필수 Read)
작업 시작 전 아래 정책을 **반드시 Read**하여 커밋 형식·허용 태그를 적용한다 (단일 원본, 인라인 복제 금지):
- `${CLAUDE_SKILL_DIR}/shared/governance/R_Technical_Standards.md` §3 (커밋 표준 — `YYYY-MM-DD: [tag]: [message]` 및 허용 tag 목록)

## 실행 절차
### 1) 저장소 감지·분석
- `git rev-parse --show-toplevel`로 가장 가까운 저장소 확정 → 사용자에게 한 줄 확인.
- `git status --porcelain` + `git diff`(stage된 경우 `git diff --cached`)로 변경 분석.

### 2) 메시지 제안
- 변경 성격에 맞는 tag 선택 + 오늘 날짜로 `YYYY-MM-DD: [tag]: [message]` 1~2안 제시.
- 본문은 무엇을, 왜만 쓴다. 도구 내부 말(findings·앵글 등)과 채팅 꼬리말을 넣지 않는다(R_Writing_Style 1·2절). `Co-Authored-By` 꼬리줄은 이 규칙과 무관하다 〔⚠️ 미강제 — 커밋 메시지는 짧아 check_ai_tells.py 가 2(모름)를 낸다〕

### 3) 승인·실행
- **시크릿 사전 스캔(결정적 — 승인 요청 전 수행)**: 커밋될 변경에서 시크릿 패턴을 실측. 히트 시 커밋 중단·해당 파일 보고(`/gitignore` 연계).
  ```bash
  git diff HEAD --unified=0 | grep -nEi "api[_-]?key|secret|password|ghp_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{10,}|BEGIN.*PRIVATE" || echo "시크릿 패턴 없음"
  git status --porcelain | grep "^??" || true   # 미추적 파일 — 전량 스테이징 전 확인
  ```
- 미추적에 의도 밖 항목(대용량·산출물·임시파일)이 보이면 `git add -A` 대신 **대상 지정 add**를 제안한다.
- 사용자 승인("좋아/ok/승인") 시에만:
  ```bash
  git add -A        # 또는 승인된 대상만: git add <경로…>
  git commit -m "<승인된 메시지>"
  ```
- 수정 요청 시 반영 후 재확인. 취소 시 중단.

### 4) 보고
- 커밋 해시·변경 파일 수를 한 줄로 요약.

## 가드레일
- 메시지·실행은 항상 제안 → 승인 후. 무승인 자동 커밋 금지.
- 기본 브랜치에 직접 커밋해야 하면 먼저 브랜치 상태를 알린다.
- 커밋에 시크릿(API 키·토큰·비밀번호)이 섞이지 않는지 점검.
- 같은 작업 2회 연속 실패 시 멈추고 보고.
