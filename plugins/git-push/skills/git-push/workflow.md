---
description: "Upload local project to 원격 저장소 with intelligent repo naming and semantic versioning suggestions based on history"
---

# 원격 저장소 Workflow (Intelligent Versioning)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (/git-push)
- **Parent Rule**: [R_Technical_Standards.md](${CLAUDE_SKILL_DIR}/shared/governance/R_Technical_Standards.md)
- **Workflow**: `/git-push`
- **Status**: 원격 업로드 + 시맨틱 버저닝 (v1.0)
---

---
## 0. 작업 시작 전 (MUST DO)
1. **FIRST READ**: 위 `Parent Rule` file:// 링크를 Read 도구로 로드한다.
2. **CONFIRM**: 적용 표준을 사용자에게 한 줄로 확인한다.
3. **THEN START**: 본 워크플로우의 1단계로 진입한다.
---

---
## 0.5. 핵심 표준 (인라인 — 본 룰 강제)
- 커밋 메시지 형식: **`YYYY-MM-DD: [tag]: [message]`** (`/git-commit`과 동일 강제)
- 시맨틱 버저닝: 마지막 태그(`git tag --sort=-v:refname`) + 변경 규모로 자동 제안
- 상세 표준: [R_Technical_Standards.md §3](${CLAUDE_SKILL_DIR}/shared/governance/R_Technical_Standards.md)
---


이 워크플로우는 프로젝트를 원격 저장소에 업로드하거나, 기존 저장소를 업데이트합니다. 특히 **기존의 저장 이력(태그 및 커밋)을 분석**하여 현재 프로젝트에 적합한 **지능형 버전(v1.0.0 등)**을 제안하는 고급 기능이 포함되어 있습니다.

## 1. 사전 점검 및 리포지토리 명칭 분석 (Naming Analysis)

1. `git status`로 Git 저장소인지 확인합니다. (아니라면 `git init`)
2. **리포지토리 명칭 제안 [New]**: 새 프로젝트인 경우, 현재 폴더명을 바탕으로 SEO 친화적이고 직관적인 원격 저장소 저장소 이름(예: `MyProject` 혹은 `Coding_MyProject`)을 제안합니다.
3. `gitignore` 상태를 점검하여 불필요한 파일이 포함되지 않도록 합니다.

## 2. 변경 사항 저장 (Stage & Commit)

1. 변경된 파일이 있는지 확인하고, 있다면 커밋합니다.
2. **메시지 매핑 [Updated]**: `commit` 워크플로우의 형식을 준수하여 `YYYY-MM-DD: [tag]: [msg]`를 유지합니다.

## 3. 지능형 버전 제안 (Semantic Versioning) [New Feature]

업로드(Push)하기 직전에 다음 로직을 통해 **현재 프로젝트의 "성장 단계"**를 제안합니다.

1. **기능**: 저장소의 마지막 태그(`git tag --sort=-v:refname | head -n 1`)를 확인합니다.
2. **이력 분석**: 
    - 마지막 태그 이후의 커밋 개수와 파일의 변경폭(Diff)을 측정합니다.
    - 소규모 수정(파일 1~2개): **Patch (`v1.x.Y`)** 버전업 제안
    - 기능 추가 및 구조 개선: **Minor (`v1.X.0`)** 버전업 제안
    - 대규모 릴리스/전환: **Major (`V2.0.0`)** 버전업 제안
3. **사용자 승인**: **"이전 버전은 v1.2.0이었습니다. 이번 작업의 규모를 고려하여 v1.2.1로 태그를 붙여 올릴까요?"**라고 제안 후 최종 승인을 받습니다.

## 4. 원격지 관리 및 태깅 (Connect & Tag)

1. `git remote -v`로 연결 상태를 확인하고, 없으면 생성·연결합니다 — `gh` 인증 시 `gh repo create <이름> --private --source=. --remote=origin`(공개 여부는 사용자 선택), 미인증이면 GitHub에서 생성 안내 후 `git remote add origin <URL>`.
2. **릴리스 태그 생성**: 승인된 버전을 로컬 저장소에 고정합니다.
   ```bash
   git tag -a v1.x.x -m "Release description"
   ```

## 5. 최종 업로드 및 릴리스 (Push with Tags)

```bash
# 코드와 태그를 함께 업로드합니다.
git push -u origin main --tags
```

## 6. 워크플로우 관련 임시 파일 정리 [New]

워크플로우 수행 중 생성된 전용 기획 문서(`원격 저장소_plan.md` 등)를 삭제하여 프로젝트를 깔끔하게 유지합니다.

```bash
rm -f "./원격 저장소_plan.md" "./원격 저장소.md_plan.md"
rm -f "${workspaceFolder}/원격 저장소_plan.md" "${workspaceFolder}/원격 저장소.md_plan.md"
```

## 7. 완료 확인 및 브리핑

사용자에게 다음 정보를 요약하여 보고합니다:
- ✅ **연결 저장소**: 원격 저장소 Remote URL
- ✅ **릴리스 태그**: 생성 및 푸시된 버전명
- ✅ **클린업 완료**: `원격 저장소_plan.md` 임시 파일 제거 완료

완료 후 원격 저장소의 'Releases' 탭에서 확인할 수 있도록 안내하며 작업을 마무리합니다.

---

### **💡 주요 특장점**
- **히스토리 기반**: 과거의 버전을 잊지 않고 연속성 있는 버전 번호를 제안합니다.
- **기존 기능 보존**: 모든 기본적인 `init`, `remote`, `push` 절차는 완벽하게 하위 호환됩니다.
- **가시성 향상**: 단순히 커밋만 쌓이는 것이 아니라, 버전별로 구분된 세련된 원격 저장소 페이지를 가질 수 있습니다.
