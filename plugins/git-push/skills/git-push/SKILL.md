---
name: git-push
description: Use when 사용자가 원격에 올리거나 버전 태그를 달라고 할 때만 — "푸시해줘", "깃허브에 올려", "버전 태그 달아", "/git-push". 묻지 않고 스스로 푸시하지 않는다. 로컬 프로젝트를 원격 저장소에 업로드하고, 이력 기반 시맨틱 버전(vX.Y.Z)을 제안→승인→태깅·푸시. (모든 프로젝트 공용)
argument-hint: [선택: 원격 저장소명 또는 버전 힌트]
allowed-tools: Bash, Read
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /git-push — 원격 업로드 + 시맨틱 버저닝

## 의도
프로젝트를 원격 저장소에 업로드/업데이트하고, **기존 태그·커밋 이력을 분석해 적절한 시맨틱 버전을 제안**한다. 커밋 형식은 `/git-commit`과 동일하게 강제하며, 원격 연결·태깅·푸시는 승인 후 실행한다.

## 적용 표준 (SSoT — 필수 Read)
- 커밋 형식·허용 태그: `${CLAUDE_SKILL_DIR}/shared/governance/R_Technical_Standards.md` §3 을 **Read하여 적용** (단일 원본).
- 버전(커맨드 고유 로직): 마지막 태그(`git tag --sort=-v:refname | head -n1`) 기준 — 소규모=**Patch**, 기능·구조=**Minor**, 대규모 전환=**Major**.

## 실행 절차
### 1) 사전 점검
- `git rev-parse --is-inside-work-tree` (아니면 `git init` 제안).
- 미커밋 변경이 있으면 `/git-commit` 형식으로 먼저 커밋.
- 새 프로젝트면 폴더명 기반 원격 저장소명 제안.

### 2) 버전 제안
- 마지막 태그 + 이후 변경 규모로 다음 버전 제안: "이전 vX.Y.Z → 이번 vX.Y.Z로 태깅할까요?" 확인.

### 3) 원격 연결·태깅·푸시 (승인 후)
```bash
git remote -v
# 원격이 없으면 (gh 인증 시 직접 생성 — 공개 여부는 사용자 선택):
gh repo create <저장소명> --private --source=. --remote=origin   # 또는 --public
# gh 미인증이면: 사용자에게 GitHub에서 저장소 생성 안내 후 git remote add origin <URL>
git tag -a vX.Y.Z -m "Release: <요약>"
git push -u origin <branch> --tags
```

### 4) 보고
- 원격 URL · 푸시된 버전 · 결과 요약.

## 가드레일
- 원격 연결·태깅·푸시는 승인 후. **force push는 기본 금지**(필요 시 명시적 재확인).
- 시크릿·대용량 산출물이 추적에 포함되지 않았는지 점검(필요 시 `/gitignore`).
- 같은 작업 2회 연속 실패 시 멈추고 보고.
