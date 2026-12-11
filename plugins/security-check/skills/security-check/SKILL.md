---
name: security-check
description: Use when 이미 만든 웹·앱·서버의 보안을 점검할 때 — "보안 점검", "취약점 있나", "OWASP 점검", "시크릿 새는지 봐", "출시 전 보안 확인", "/security-check". 설계 단계의 보안 세우기는 /security-apply, 법이 요구하는 항목은 /legal-kit. 구현된 시스템을 OWASP Top10·STRIDE 통제·시크릿/공급망 기준으로 전수 감사하고 4상태 분류·보완·가드 생존 점검. (보안 축 검증)
argument-hint: [선택: 감사 범위 — 경로/기능 (생략 시 전역)]
allowed-tools: Read, Write, Edit, Grep, Bash
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 이 스킬의 폴더는 `${CLAUDE_SKILL_DIR}` 다. 함께 든 다른 문서·스크립트에 적힌 `${CLAUDE_SKILL_DIR}` 는 이 경로로 바꿔 읽고 실행한다(그 파일들에서는 자동으로 바뀌지 않는다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /security-check — 보안 검증·감사

## 의도
구현을 **R_Security_Standard**(OWASP Top10 + STRIDE 통제 + 시크릿/공급망)로 전수 점검해 4상태로 분류하고, 채택 보완을 반영·재검증하며 강제 가드 생존을 확인한다. 디자인의 design check를 보안 축에 적용한 판.

## 적용 표준 (SSoT — 필수 Read)
- `${CLAUDE_SKILL_DIR}/shared/governance/R_Security_Standard.md` (S2 OWASP 체크리스트·S3 통제 기준 — 정본)

## 점검 항목
1. **OWASP Top 10 (§S2)**: 접근통제·암호·주입(SQLi/XSS)·설계·설정·취약 컴포넌트·인증·무결성·로깅·SSRF → 각 PASS✅/FAIL🔵/⚠️/⚪.
2. **STRIDE 통제(§S1)**: 위협모델의 각 대응 통제가 실제 구현됐는지 대조(인증·암호화·RBAC·레이트리밋·감사로그).
3. **시크릿·공급망**: 평문 시크릿·FE 비밀키 노출·고위험 CVE 잔존 스캔(`gitleaks`/`npm audit`·`pip-audit`).
4. **강제 가드 생존(필수 — 기계적)**: security_guard 스캔이 *여전히* **그 프로젝트가 선언한 강제 지점**(프로젝트 `CLAUDE.md` 「자동화 배치」 표 · `R_Technical_Standards §6-1` 판정 결과)에 물려 작동하는지 — 더미 시크릿 1줄 probe로 차단되는지 1회 재현. 미작동이면 `⚠️ 가드 미작동(S0/[차단])`.
   > ⚠️ **CI 를 유일한 정답으로 읽지 않는다** *(2026-08-29 신설)*. 정적 스캔(SCA·시크릿·SAST)은 §6-1 ②에서
   > **빌드 파이프라인**에 멈춘다. 확인 방법은 지점마다 다르다 — **②빌드**: probe 후 `npm run build` 가 exit≠0 인지
   > (+제거 시 0) · **③CI**: `gh run list` 성공 이력 ≥1 · **④로컬 훅**: 훅 실재·실행권한·`core.hooksPath`·직접 실행.
   > 종전 문구(「CI·pre-commit에 물려」)는 **규약대로 빌드에 둔 프로젝트를 「미작동 S0」으로 오판**한다
   > (2026-08-29 Web_Example 에서 실제로 그렇게 오판했다).

## 4상태·심각도
PASS✅ / FAIL🔵(교정) / ⚠️(미실측·실침투 필요) / ⚪(해당없음). 심각도 S0~S3. **인증·주입·시크릿 노출은 기본 S0.**

## 절차
- 자동(스캔·grep) → 보고(4상태) → MCQ 보완 결정 → 반영·재검증. 상세는 `security_report.md`에 누적(design_report 패턴).
- **소유권 경계**: `security_report.md`는 `/security-check`이 소유·누적한다. 단 **`## 보안 생성 메타 (security-apply)`** 섹션은 `/security-apply` 생성물이므로 **읽기 전용 입력**(데이터 분류·위협모델 포인터)으로 보존하며 덮어쓰지 않는다.

## 가드레일
- 정량 주장은 스캔 실측(도구·일자). ⚠️는 "할 일 없음" 아닌 "미실측". 파괴적 점검은 승인·격리 환경에서만. 같은 작업 2회 연속 실패 시 멈추고 보고.
