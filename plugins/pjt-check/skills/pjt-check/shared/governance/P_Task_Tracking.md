---
description: "작업 요청 추적 프로토콜 — 모든 프로젝트의 _plan.md에 Request Tracking Table을 강제 운영. 그룹·ID·요청·반영 로직·완료 여부 5컬럼."
---

# 작업 추적 프로토콜 (P_Task_Tracking)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (`_plan.md` Shadow Plan)
- **Parent Rule**: [governance_principles.md](file://~/coding/docs/antigravity/manual/governance_principles.md)
- **Referenced by Workflow**: `/code_issue`, `/code_qna`, `/code_history`, `/git-commit`
- **Status**: L2 프로토콜 — 작업 추적 표준 (v2.0 — 100% 재작성)
---

본 프로토콜은 사용자 요청의 추적·반영 이력을 표준화한다. 모든 프로젝트에 강제 적용.

메커니즘: 프로젝트 루트의 `_plan.md`에 Request Tracking Table를 유지한다.

---

## 1. Request Tracking Table 포맷

| 컬럼 | 의미 | 예시 |
| :--- | :--- | :--- |
| **그룹** (Group) | 기능·영역 분류 | Logic, UI, Vis, Ver, FS |
| **고유번호** (ID) | `[GROUP]-[Number]` | `LOG-01`, `UI-05` |
| **요청일시** | 요청 시점 | `T-1h`, `2026-05-22 10:00` |
| **요청 내용** | 사용자 요구 요약 | "차트 색상을 토큰 기반으로 변경" |
| **반영 로직** | 구현 핵심 내용 | "Token_Chart_Series 적용, 하드코딩 제거" |
| **반영 여부** | Y / N | Y |

### 마크다운 예시

```markdown
| 그룹 | ID | 요청일시 | 요청 내용 | 반영 로직 | 반영 여부 |
| :--: | :--: | :--: | :-- | :-- | :--: |
| Logic | LOG-01 | T-1h | ... | ... | Y |
```

---

## 2. ID 발급 규칙

| 규칙 | 내용 |
| :--- | :--- |
| 새 요구사항 | **새 ID 발급** (재요청·중복 요청은 별도 ID 안 받음) |
| 재요청·연관 | 기존 ID에 코멘트 추가 또는 sub-ID (`LOG-01a`) |
| 폐기 요청 | 행 삭제 X — 반영 여부 `N(폐기)` 표기 + 사유 |

---

## 3. 운영 절차

| 단계 | 동작 |
| :---: | :--- |
| 1 | 사용자 요구 접수 → 즉시 ID 발급 + 행 추가 (반영 여부 N) |
| 2 | 코드 구현·테스트 |
| 3 | 반영 로직 작성 + 반영 여부 Y로 갱신 |
| 4 | "정리된 요구를 보여줘" 요청 시 본 테이블 출력 |

---

## 4. 추적 위치

| 구분 | 추적 위치 |
| :--- | :--- |
| 단기 | 대화 컨텍스트 |
| 장기 | `_plan.md` Request Tracking Table |

---

## 5. 관련 워크플로우

| 워크플로우 | 본 프로토콜과의 관계 |
| :--- | :--- |
| `/code_issue` | 이슈를 본 테이블의 별도 시트(`user_issue.md`)에 기록 |
| `/code_qna` | Q&A 히스토리를 본 테이블의 별도 시트(`user_request.md`)에 누적 |
| `/code_history` | 과거 대화를 본 테이블 형식으로 요약 |
| `/git-commit` | 커밋 시 본 테이블의 미반영 항목 확인·갱신 |

---

*v2.0 — 폐기 자산 참조 제거. 도구별 메커니즘 명시. 본문 핵심 보존.*
