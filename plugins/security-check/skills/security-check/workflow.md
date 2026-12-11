---
description: "구현된 시스템을 OWASP Top10·STRIDE 통제·시크릿/공급망 기준으로 전수 감사하고 4상태 분류·보완·가드 생존 점검."
---

# Security Check Workflow (`/security-check`)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (보안 축 검증)
- **Parent Rule**: [R_Security_Standard.md](${CLAUDE_SKILL_DIR}/shared/governance/R_Security_Standard.md)
- **Workflow**: `/security-check`
- **Status**: 보안 검증·감사 워크플로우 (v1.0 — 신규)
---

---
## 0. 작업 시작 전 (MUST DO)
1. **FIRST READ**: 위 `Parent Rule`(R_Security_Standard)을 Read 도구로 로드한다.
2. **CONFIRM**: 적용 표준과 감사 범위를 사용자에게 한 줄로 확인한다.
3. **THEN START**: 1단계로 진입한다.
---

구현을 **R_Security_Standard**(OWASP Top10 + STRIDE 통제 + 시크릿/공급망)로 전수 점검해 4상태로 분류하고, 채택 보완을 반영·재검증하며 강제 가드 생존을 확인한다.

## 점검 항목
1. **OWASP Top 10 (§S2)**: 접근통제·암호·주입(SQLi/XSS)·설계·설정·취약 컴포넌트·인증·무결성·로깅·SSRF → 각 PASS✅/FAIL🔵/⚠️/⚪.
2. **STRIDE 통제(§S1)**: 위협모델의 각 대응 통제가 실제 구현됐는지 대조(인증·암호화·RBAC·레이트리밋·감사로그).
3. **시크릿·공급망**: 평문 시크릿·FE 비밀키 노출·고위험 CVE 잔존 스캔(`gitleaks`/`npm audit`·`pip-audit`).
4. **강제 가드 생존(필수 — 기계적)**: security_guard 스캔이 *여전히* CI·pre-commit에 물려 작동하는지 — 더미 시크릿 1줄 probe로 차단되는지 1회 재현. 미작동이면 `⚠️ 가드 미작동(S0/[차단])`.

## 4상태·심각도
PASS✅ / FAIL🔵(교정) / ⚠️(미실측·실침투 필요) / ⚪(해당없음). 심각도 S0~S3. **인증·주입·시크릿 노출은 기본 S0.**

## 절차
- 자동(스캔·grep) → 보고(4상태) → MCQ 보완 결정 → 반영·재검증. 상세는 `security_report.md`에 누적(design_report 패턴).
- **소유권 경계**: `security_report.md`는 `/security-check`이 소유·누적한다. 단 **`## 보안 생성 메타 (security-apply)`** 섹션은 `/security-apply` 생성물이므로 **읽기 전용 입력**(데이터 분류·위협모델 포인터)으로 보존하며 덮어쓰지 않는다.

## 가드레일
- 정량 주장은 스캔 실측(도구·일자). ⚠️는 "할 일 없음" 아닌 "미실측". 파괴적 점검은 승인·격리 환경에서만. 같은 작업 2회 연속 실패 시 멈추고 보고.
