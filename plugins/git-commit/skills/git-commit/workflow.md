---
description: "현재 저장소의 변경 사항을 지능적으로 분석하여 날짜와 태그가 포함된 정교한 커밋을 수행하는 워크플로우"
---

# Commit Workflow (Streamlined & Context-Aware)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (/git-commit)
- **Parent Rule**: [R_Technical_Standards.md](${CLAUDE_SKILL_DIR}/shared/governance/R_Technical_Standards.md)
- **Workflow**: `/git-commit`
- **Status**: 시맨틱 커밋 (v1.0)
---

---
## 0. 작업 시작 전 (MUST DO)
1. **FIRST READ**: 위 `Parent Rule` file:// 링크를 Read 도구로 로드한다.
2. **CONFIRM**: 적용 표준을 사용자에게 한 줄로 확인한다.
3. **THEN START**: 본 워크플로우의 1단계로 진입한다.
---

---
## 0.5. 핵심 표준 (인라인 — 본 룰 강제)
- 메시지 형식: **`YYYY-MM-DD: [tag]: [message]`**
- 허용 tag: `feat`, `fix`, `docs`, `refactor`, `chore`, `test`, `perf`, `style`
- 상세 표준: [R_Technical_Standards.md §3](${CLAUDE_SKILL_DIR}/shared/governance/R_Technical_Standards.md)
---


이 워크플로우는 사용자의 **현재 위치(Working Directory)를 기반**으로 가장 가까운 Git 저장소를 자동 감지하고, 변경 사항을 분석하여 표준화된 **[날짜]: [작업]** 메시지를 제안한 후 승인을 받아 커밋합니다. "어디를 커밋할까요?"와 같은 번거로운 질문을 배제한 본론 중심의 프로세스입니다.

## 1. 저장소 감지 및 분석 (Context Detection)

- 사용자로부터 `/git-commit` 호출이 들어오면, 현재 폴더 혹은 상위 폴더 중 가장 가까운 `.git` 폴더를 식별합니다.
- 식별된 저장소에서 다음 정보들을 즉각 분석합니다:
  - **변경된 파일 목록**: `git status --porcelain`
  - **세부 수정 내용**: `git diff --cached` (이미 stage된 경우) 혹은 `git diff`

## 2. 지능형 메시지 제안 (Intelligent Drafting)

분석된 내용을 바탕으로 다음 **YYYY-MM-DD: [tag]: [message]** 형식의 메시지를 즉시 제안합니다.

### 태그 가이드라인 (Tag Selection)
- `feat`: 새로운 기능 구현 (프로젝트 중심)
- `fix`: 오류 수정
- `docs`: 문서 수정 (README, README_plan 등)
- `refactor`: 코드 구조 개선 (불필요 코드 제거 포함)
- `chore`: 설정 변경 (워크플로우, 룰, .gitignore, Makefile 등)
- `cleanup`: 임시 파일 및 캐시 대규모 정리 (중복 파일 삭제 등)

### 제안 예시:
> [저장소 분석 완료]: Root Workspace ([3.Coding])
> **2026-04-05: chore: optimize gitignore workspace logic and update pjt_start workflow**
> 이 메시지로 커밋을 승인하시겠습니까? (승인/좋아/수정 요청)

## 3. 사용자 승인 및 실행 (Approval & Execute)

1. **승인 요청**: 제안된 메시지에 대해 사용자님의 최종 의사를 묻습니다.
2. **입력 처리**:
   - **승인 ("좋아", "ok", "승인")**: 제안된 메시지로 즉시 커밋을 완료합니다.
   - **수정**: 사용자가 메시지 수정을 원하면 반영하여 다시 확인합니다.
   - **취소**: 커밋 작업을 중단합니다.

## 4. 커밋 완료 및 결과 (Post-Commit)

**시크릿 사전 스캔(결정적 — 커밋 전 수행)**: 히트 시 커밋 중단·해당 파일 보고.
```bash
git diff HEAD --unified=0 | grep -nEi "api[_-]?key|secret|password|ghp_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{10,}|BEGIN.*PRIVATE" || echo "시크릿 패턴 없음"
git status --porcelain | grep "^??" || true   # 미추적 확인 — 의도 밖 항목이면 대상 지정 add
```

```bash
git add .        # 또는 승인된 대상만: git add <경로…>
git commit -m "[제안 및 승인된 메시지]"
```

## 6. 워크플로우 관련 임시 파일 정리 [New]

워크플로우 수행 중 생성된 전용 기획 문서(`commit_plan.md` 등)를 삭제하여 프로젝트를 깔끔하게 유지합니다.

```bash
rm -f "./git_commit_plan.md" "./git-commit.md_plan.md"
rm -f "${workspaceFolder}/git_commit_plan.md" "${workspaceFolder}/git-commit.md_plan.md"
```

커밋 성공 여부와 변경된 파일 개수를 요약하여 최종 보고합니다.

---

## 특이사항
- 번거로운 질문 없이 현재 작업 중인 저장소 하나에 집중합니다.
- **날짜 정보**가 반드시 포함되어야 히스토리를 시간순으로 쉽게 파악할 수 있으므로 강제 적용합니다.
- 루트에서 실행하면 루트만, 프로젝트에서 실행하면 해당 프로젝트만 대상이 됩니다.
