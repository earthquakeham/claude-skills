---
name: security-apply
description: Use when 새 기능·서비스의 보안을 설계 단계에서 세울 때 — "보안 설계", "위협 모델 만들어", "개인정보 어떻게 지켜", "시크릿 스캔 붙여", "/security-apply". 이미 만든 것의 점검은 /security-check. 데이터 분류·STRIDE 위협모델·통제 설계·강제 가드(SCA·시크릿 스캔)로 보안을 생성하는 절차. 설계 단계 산출. 생성 후 /security-check으로 검증. (보안 축)
argument-hint: [선택: 대상 범위 또는 설계 문서 경로]
allowed-tools: Bash, Read, Write, Edit, Grep
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /security-apply — 위협모델 → 보안 통제 생성

## 의도
설계 산출물(특히 아키텍처)을 입력으로 **(1) 데이터 분류 → (2) STRIDE 위협모델 → (3) 강제 가드(스캔) → (4) 통제·운영규칙**을 생성한다. 디자인의 생성 절차를 보안 축에 적용한 판으로, rigor `security` 수준에 따라 깊이를 조절한다.

## 적용 표준 (SSoT — 필수 Read)
- `${CLAUDE_SKILL_DIR}/shared/governance/R_Security_Standard.md` (STRIDE·OWASP·통제 기준 — 단일 원본)
- `${CLAUDE_SKILL_DIR}/shared/governance/R_Implementation_Build.md` (G0.7 프로비저닝·G3 RBAC)

## 실행 절차
### 1) 데이터 분류 (① 의도파악)
- 데이터를 **공개/내부/기밀/PII·결제** 4등급으로 분류(§S0). 등급이 통제 강도·암호화·보존을 결정. 결제·PII 있으면 수준을 자동 상향 권고.

### 2) STRIDE 위협모델 (② 생성 — 필수 산출물)
- 설계 5종(④아키텍처)으로 **신뢰 경계·공격 표면**을 그리고, §S1 STRIDE 6범주로 위협→대응 통제를 도출해 `docs/design/threat_model.md`에 기록.

### 3) 강제 가드 설치 (③ 진행중 강제 — full 수준)
- **시작점(재사용 템플릿)**: `${CLAUDE_SKILL_DIR}/shared/tools/templates/security_guard.config.md`를 프로젝트에 복사·적응 — **SCA(고위험 CVE)·시크릿 스캔(gitleaks)·SAST(semgrep)**. 연결 안 된 스캔은 가드 아님.
- **어디에 물릴지는 `R_Technical_Standards §6-1` 판정 순서가 정한다 — 여러 곳에 물지 않는다.**
  위에서부터 묻고 **처음 「예」에서 멈춘다.**
  - SCA·시크릿 스캔·SAST 는 **소스만으로 판정되는 정적 검사**다 → **② 빌드 파이프라인**에서 멈춘다.
    `prebuild` 훅, 또는 `npm config get ignore-scripts` 가 true 라 훅이 안 도는 환경이면 **`build` 본문에 직접**.
  - **③ CI 는 전용 환경(브라우저·에뮬레이터·실기기)이 필요한 검사 전용이다.** 정적 스캔을 CI 에 **또** 올리지 않는다
    — 「같은 검사를 두 곳에 두지 않는다」(§6-3 ③) 위반이고, CI 예산이 마르면 강제가 죽는다(§6-3 ①).
  - **④ 로컬 훅은 ②에 해당하지 않는 검사에만.**
  - ⚠️ **실패 대가가 큰 검사는 시간과 무관하게 매번 돌린다**(§6-2 ㈎-2) — 시크릿 유출은 그 대상이다.
    다만 그것은 **빈도**의 문제이지 **배치를 늘릴** 근거가 아니다.
  - 배치를 프로젝트 `CLAUDE.md` 「자동화 배치」 표에 적고 대조한다:
    `python3 ${CLAUDE_SKILL_DIR}/shared/tools/automation_scan.py --strict <프로젝트 경로>` → 중복·미등재면 `exit 1`.
  > ★ 2026-08-29 실측 — 종전 문구(「pre-commit·CI에 연결」)는 §6-1 판정 없이 두 곳을 지시했다.
  >   같은 형태의 지시가 `/design apply` 에도 있었고, 세 프로젝트에서 **빌드·CI·훅 3중 배치**를 만들었다.

### 4) 통제·운영규칙 (§S3)
- 인증·인가(RBAC deny-by-default)·암호화(전송/저장)·시크릿(env·FE 노출 금지)·감사 로깅을 설계에 반영.
- **소유권 경계**: `security_report.md`는 `/security-check`이 소유·누적한다. security-apply는 **`## 보안 생성 메타 (security-apply)`** 섹션 **하나만** 기록(데이터 분류·위협모델 포인터·**가드 연결 지점**)하고, `/security-check`의 점검 절은 건드리지 않는다(없으면 그 섹션만 생성).

### 5) 검증 연결
- `/security-check` 실행 → OWASP Top10 + STRIDE 통제 전수 점검. FAIL 시 §S1·§S3로 재설계.

## 가드레일
- rigor `off`면 전체 생략, `light`면 ⑤검사만. 시크릿은 채팅 금지·파일만.
- 파괴적 점검(실침투)은 사용자 승인·격리 환경에서만. 같은 작업 2회 연속 실패 시 멈추고 보고.
