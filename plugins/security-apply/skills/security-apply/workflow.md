---
description: "데이터 분류·STRIDE 위협모델·통제 설계·강제 가드(SCA·시크릿 스캔)로 보안을 생성하는 절차. 설계 단계 산출. 생성 후 /security_check으로 검증."
---

# Security Apply Workflow (`/security-apply`)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (보안 축 생성 · `/pjt-start` 설계 단계)
- **Parent Rule**: [R_Security_Standard.md](${CLAUDE_SKILL_DIR}/shared/governance/R_Security_Standard.md), [R_Implementation_Build.md](${CLAUDE_SKILL_DIR}/shared/governance/R_Implementation_Build.md)
- **Workflow**: `/security-apply`
- **Status**: 보안 생성(위협모델→통제) 워크플로우 (v1.0 — 신규)
---

---
## 0. 작업 시작 전 (MUST DO)
1. **FIRST READ**: 위 `Parent Rule`(R_Security_Standard·R_Implementation_Build)을 Read 도구로 로드한다.
2. **CONFIRM**: 적용 표준과 대상 범위를 사용자에게 한 줄로 확인한다.
3. **THEN START**: 1단계로 진입한다.
---

설계 산출물(특히 아키텍처)을 입력으로 **(1) 데이터 분류 → (2) STRIDE 위협모델 → (3) 강제 가드(스캔) → (4) 통제·운영규칙**을 생성한다. rigor `security` 수준에 따라 깊이를 조절한다(off/light/standard/full).

## 1. 데이터 분류 (① 의도파악)
- 데이터를 **공개/내부/기밀/PII·결제** 4등급으로 분류(§S0). 등급이 통제 강도·암호화·보존을 결정. 결제·PII 있으면 수준 자동 상향 권고.

## 2. STRIDE 위협모델 (② 생성 — 필수 산출물)
- 설계 5종(④아키텍처)으로 **신뢰 경계·공격 표면**을 그리고, §S1 STRIDE 6범주로 위협→대응 통제를 도출해 `docs/design/threat_model.md`에 기록.

## 3. 강제 가드 설치 (③ 진행중 강제 — full 수준)
- **시작점(재사용 템플릿)**: `${CLAUDE_SKILL_DIR}/shared/tools/templates/security_guard.config.md`를 프로젝트에 복사·적응 — **SCA(고위험 CVE)·시크릿 스캔(gitleaks)·SAST(semgrep)** 를 pre-commit·CI에 연결(위반 시 차단). 연결 안 된 스캔은 가드 아님.
- **붙인 뒤 «부르는 쪽»에서 확인**: 스캔이 훅·빌드·CI 중 살아 있는 자동 단계에서 실제로 불리는지 본다 — `python3 ~/.claude/skills/optimize-inspection/tools/inspection.py find .` 의 훅 «부르는 것»·스크립트 «부르는 곳»(그 스킬이 없으면 훅 파일을 직접 읽는다). 도구가 안 깔려 건너뛰는 경로는 «모름»으로 드러나야 한다. 검사 장부가 있는 프로젝트면 `/optimize-inspection` 으로 장부에 한 줄 남긴다.

## 4. 통제·운영규칙 (§S3)
- 인증·인가(RBAC deny-by-default)·암호화(전송/저장)·시크릿(env·FE 노출 금지)·감사 로깅을 설계에 반영.
- **소유권 경계**: `security_report.md`는 `/security-check`이 소유·누적한다. security_apply는 **`## 보안 생성 메타 (security-apply)`** 섹션 **하나만** 기록(데이터 분류·위협모델 포인터·**가드 연결 지점**)하고 점검 절은 건드리지 않는다(없으면 그 섹션만 생성).

## 5. 검증 연결
- `/security-check` 실행 → OWASP Top10 + STRIDE 통제 전수 점검. FAIL 시 §S1·§S3로 재설계.

## 가드레일
- rigor `off`면 전체 생략, `light`면 ⑤검사만. 시크릿은 채팅 금지·파일만.
- 파괴적 점검(실침투)은 사용자 승인·격리 환경에서만. 같은 작업 2회 연속 실패 시 멈추고 보고.
