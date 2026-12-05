# 워크플로우 헤더 표준 (R_Workflow_Header.md)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (모든 L2·L4 자산)
- **Parent Rule**: [governance_principles.md](file://~/coding/docs/antigravity/manual/governance_principles.md)
- **Referenced by Workflow**: `/audit-docs`, `/optimize-skill`
- **Status**: L2 룰 — 일관 헤더 강제 표준 (v1.1 — Applies to 추가)
---

본 룰은 모든 워크플로우·스킬·정책 문서에 **일관된 헤더 템플릿**을 강제한다. P1 결과 — 일부 문서에만 헤더가 있고 다른 문서엔 없는 불일치 발견.

---

## 1. 필수 헤더 템플릿

```markdown
---
description: "<한 줄 요약 + 트리거 조건>"
---

# <제목>

---
## [Context & Connectivity]
- **Parent Rule**: <file:// 링크 또는 "—">
- **Workflow**: `/이름` (해당 시)
- **Status**: <분류, 버전, 마지막 갱신>
---

<본문>
```

## 2. 각 필드 정의

| 필드 | 의미 | 예시 |
| :--- | :--- | :--- |
| `description` | YAML frontmatter — 스킬·워크플로우 디스커버리용 | `"현재 저장소의 변경 사항을 분석하여 시맨틱 커밋 수행"` |
| `Parent Rule` | 상위 정책 file:// 링크 | `[R_Technical_Standards.md](file:///...)` |
| `Workflow` | 이 문서가 묶이는 슬래시 명령 | `/pjt-start`, `/git-commit` |
| `Status` | 분류 + 버전 + 갱신일 | `프로젝트 아키텍처 표준 (v1.1)` |

## 3. 적용 대상

| 자산 종류 | 헤더 강제 | 비고 |
| :--- | :---: | :--- |
| L1 글로벌 룰 | ❌ | 단일 파일이라 헤더 불필요 |
| L2 정책 (Rule/Protocol/Audit) | ✅ | 모든 R_*·P_*·A_* 파일 |
| L4 워크플로우/커맨드 (`~/.claude/commands/*.md`) | ✅ | 모든 슬래시 명령 본문 |
| L3 스킬 (`SKILL.md`) | ⚠ | frontmatter `description` 필수, Context 섹션 선택 |
| L5 훅 스크립트 | ❌ | 코드 파일. 별도 README가 동일 역할 |

## 3.5 자산 이름 표기 (2026-09-01 신설 — 두 번 갈라진 뒤에 적는다)

**기준은 「불리는가, 불러들여지는가」다.**

| 무엇 | 표기 | 왜 |
| :--- | :--- | :--- |
| 슬래시 커맨드·스킬·워크플로 파일 (`/pjt-check` · `pjt-check.md`) | **하이픈** | 사람이 타이핑하고 주소에 실린다. Anthropic 배포 스킬은 **전수 하이픈**(2026-09-01 실측: 밑줄 0건) |
| 파이썬 도구·훅 (`governance_scan.py` · `audit_docs_detector.py`) | **밑줄** | `import` 되어야 한다. **하이픈은 파이썬 문법 오류**다 |
| L2 정책 (`R_Design_Standard.md`) | 대문자 접두 + 밑줄 | 기존 체계. 커맨드가 아니라 문서 분류다 |
| 산출물·보고서 (`design_report.md` · `trace_scan_report.md`) | 밑줄 허용 | 도구가 만드는 파일. 사람이 이름으로 부르지 않는다 |

**⚠️ 플랫폼별로 다르게 두지 않는다.** Claude 와 Antigravity 가 **같은 이름**을 쓴다
(2026-09-01 사용자 결정). 종전에는 Antigravity 배포본만 밑줄(`pjt_check.md`)이었고,
같은 문서가 한쪽은 `/pjt-check`·다른 쪽은 `/pjt_check` 로 적혀 **어느 것이 참인지 알 수 없었다.**

### 왜 규칙으로 적는가 — 없어서 두 번 갈라졌다

- **2026-08 `optimize_space` → `optimize-space` 개명**: 배포본에 **구 이름 파일이 남아**
  개수 대조로는 안 보였고, 그 사이 배포본은 **v3.3 구판을 두 달간 실행**했다.
- **2026-09-01 `design_check`**: 커맨드 25 개 중 **이것 하나만** 밑줄이었다.
  같은 날 발견된 `optimize_space.md` 잔재(내용은 같고 이름만 다른 사본)와 **같은 씨앗**이다.

두 번 모두 **규칙이 없어서** 생겼다. 이름이 갈리면 참조가 갈리고, 갈라진 참조는
**조용히 구판을 가리킨다** — 아무도 실패하지 않으므로 오래 산다.

### 개명할 때 — 함께 옮겨야 하는 것

1. **정본과 배포본을 «같이»** 바꾼다. 한쪽만 바꾸면 md5 대조에서 「뒤처짐」으로 잡히거나,
   더 나쁘게는 구 이름 파일이 남아 **구판이 계속 실행된다.**
2. **참조를 단어 경계로** 고친다 — `/pjt_start` 를 바꾸면서 `pjt_start_manual/`(폴더)이나
   `audit_docs_detector.py`(훅)까지 바꾸면 **멀쩡한 것을 깨뜨린다.**
3. **`governance_scan_ack.json` 의 키**도 바꾼다. 스캐너가 basename 으로 mtime 을 대조하므로
   키가 낡으면 **억제가 조용히 풀린다.**
4. 과거 사고를 설명하는 문장 속 옛 이름은 **그대로 둔다** — 그것은 참조가 아니라 기록이다.

## 4. 검증 — 자동 점검 가능 항목

- [ ] frontmatter `description` 존재
- [ ] `## [Context & Connectivity]` 섹션 존재
- [ ] `Parent Rule` 링크가 유효 (깨진 file:// 검출)
- [ ] `Status` 필드 존재
- [ ] **이름 표기**(§3.5) — 커맨드·워크플로 파일명에 밑줄이 없는가 (`governance_scan.py` 가 본다)

→ `/audit-docs` 워크플로우가 위 4항목을 자동 점검.

## 5. 적용 현황 (실측)

> 헤더 적용 현황은 정적 표로 박제하지 않고 `/audit-docs`가 실측한다 (R_Citation_Hygiene §5 — stale 방지).

| 항목 | 값 |
| :--- | :--- |
| L2 정책 `[Context & Connectivity]` 보유 | 11/11 |
| L4 커맨드 frontmatter `description` 보유 | 13/13 |
| 측정일 | 2026-06-01 (⚙️ 자동) |

측정 명령:
```bash
grep -L "Context & Connectivity" ${CLAUDE_SKILL_DIR}/shared/governance/*.md   # 누락 출력(공란이면 전부 보유)
grep -L "^description:" ~/.claude/commands/*.md
```

---

*Last Updated: 2026-06-01 (v1.2 — §5 stale 갭 표 → 실측 현황 전환, L4 커맨드 표기, /audit-docs 개명 반영)*
