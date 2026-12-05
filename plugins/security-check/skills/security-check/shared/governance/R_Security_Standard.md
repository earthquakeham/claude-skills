---
description: "보안 표준 — STRIDE 위협모델·OWASP Top 10·시크릿/공급망/데이터보호 기준. /security-apply 생성·/security-check 감사의 단일 원본."
---

# 보안 표준 (R_Security_Standard)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (메타·보안)
- **Parent Rule**: [R_Implementation_Build.md](file://~/coding/.agents/governance/R_Implementation_Build.md) (G0.7 프로비저닝·G3 RBAC)
- **Referenced by Workflow**: `/security-apply`, `/security-check`
- **Status**: L2 정책 — 보안 생성·감사 표준 (v1.0 — 신규)
---

본 표준은 보안 축의 **생성(위협모델·통제)**과 **감사(취약점·통제 검증)**의 단일 기준이다. rigor 수준에 따라 적용 깊이를 조절한다(off/light/standard/full).

## S0. 데이터 분류 (의도파악 입력)
- 데이터를 **공개 / 내부 / 기밀 / PII·결제** 4등급으로 분류. 등급이 통제 강도·보존정책·암호화 요구를 결정.

## S1. 위협 모델 (STRIDE — 생성 산출물)
설계 5종(특히 아키텍처)을 입력으로 신뢰 경계·공격 표면을 그리고 STRIDE로 위협을 도출한다.
| 범주 | 위협 | 대응 통제 |
| :--- | :--- | :--- |
| **S**poofing(위장) | 신원 도용 | 인증(OAuth2/OIDC)·MFA |
| **T**ampering(변조) | 데이터 변조 | 무결성 검증·서명·HTTPS |
| **R**epudiation(부인) | 행위 부인 | 감사 로그·서명 |
| **I**nfo Disclosure(노출) | 정보 유출 | 암호화(전송/저장)·최소권한 |
| **D**oS | 가용성 침해 | 레이트리밋·쿼터 |
| **E**levation(권한상승) | 권한 탈취 | RBAC·입력검증 |

## S2. OWASP Top 10 (감사 체크리스트)
접근통제 깨짐 · 암호 실패 · 주입(SQLi/XSS) · 안전하지 않은 설계 · 보안 설정 오류 · 취약·구식 컴포넌트 · 인증 실패 · 무결성 실패 · 로깅·모니터링 실패 · SSRF. 각 항목 PASS/FAIL/⚪(해당없음).

## S3. 통제 기준 (full 수준 강제 — security_guard)
- **시크릿**: env변수·평문 금지(`R_Technical_Standards §4`). FE 번들에 비밀키(service_role·PG) 노출 금지. **시크릿 스캔(gitleaks)** pre-commit+CI.
- **공급망(SCA)**: 알려진 고위험 CVE 차단(`npm audit`/`pip-audit`) + 신규 패키지 7일 연령(훅).
- **인증·인가**: 모든 보호 자원에 RBAC. 디폴트 거부(deny-by-default).
- **암호화**: 전송 TLS, 저장 시 PII·기밀 암호화.
- **로깅**: 보안 이벤트 감사 로그(민감정보 마스킹).

## 4상태·심각도
PASS✅ / FAIL🔵(교정) / ⚠️(미실측) / ⚪(해당없음). 심각도 S0(차단)~S3(낮음). **인증·주입·시크릿 노출은 기본 S0.**

## 가드레일
- 정량 주장은 스캔 결과 실측(도구·일자 병기). 파괴적 점검(실침투)은 사용자 승인·격리 환경에서만.

*v1.0 (2026-06-20) — 신규. STRIDE+OWASP+통제 기준. design의 A_Design_Quality 대응(보안 축).*
