---
description: "7축 관리 모델 — 7개 관리축 × 5단계 절차의 단일 정본(크로스워크). rigor 수준·스킬·가드 템플릿·pjt 섹션을 한 표로 묶는다."
---

# 7축 관리 모델 (R_Management_Axes)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (메타·관리 모델)
- **Parent Rule**: [R_Implementation_Build.md](file://~/coding/.agents/governance/R_Implementation_Build.md)
- **Referenced by Workflow**: `/pjt-start`(§1-1.5 rigor·§3-2), `/pjt-end`(§2.7)
- **Status**: L2 정책 — 7축×5단계 관리 모델 (v1.0 — 신규)
---

오케스트레이터(`/pjt-start`·`/pjt-end`)가 프로젝트를 **7개 관리축**으로 보고, 각 축을 **5단계 절차**로 운영한다. 적용 깊이는 `docs/rigor.yaml`(off/light/standard/full)로 축별 조절한다.

## 5단계 절차 (모든 축 공통)
① 의도파악 → ② 생성 → ③ 진행중 강제(가드) → ④ 검사 → ⑤ 보완(재검증 루프)

## 7축 × 산출물 크로스워크 (정본)

| # | 축 | rigor 키 | ②생성 | ③강제 가드(템플릿) | ④검사 | 5단계 완전성 |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| ① | IA·UX | `ia_ux` | 설계5종 IA+UserFlow | — | pjt_end §2.7(light) | 3단계(②④) |
| ② | 디자인 | `design` | `/design apply` | `design_guard` | `/design check`·§2.3 | **완전(①~⑤)** |
| ③ | 데이터(DB) | `data_db` | 설계5종 ERD | `db_guard` | pjt_end §2.7 | 3단계(②③④) |
| ④ | 아키텍처 | `architecture` | 설계5종 아키텍처 | `arch_guard` | pjt_end §2.7 | 3단계(②③④) |
| ⑤ | API 계약 | `api_contract` | 설계5종 API명세 | `api_guard` | pjt_end §2.7 | 3단계(②③④) |
| ⑥ | 보안 | `security` | `/security-apply`(STRIDE) | `security_guard` | `/security-check`·§2.7 | **완전(①~⑤)** |
| ⑦ | 테스트 | `testing` | (테스트 계획 — 미배정★) | `test_guard` | pjt_end §2.7 | 3단계(③④) |

- **가드 템플릿 정본**: `${CLAUDE_SKILL_DIR}/shared/tools/templates/<axis>_guard.config.md` (full 수준에서 build/CI 연결·작동 검증 필수).
- **전용 스킬**: 디자인·보안 2축만(`*_apply`/`*_check`). 나머지는 가드 템플릿 + pjt 흡수("값 하는 곳에만" 원칙).

## rigor 수준 → 5단계 적용
- `off`: 전 절차 생략 · `light`: ④검사만 · `standard`: ①②④⑤ · `full`: +③ 진행중 강제(가드 CI 연결).

## 알려진 비대칭 (★ — 실프로젝트 학습 후 보완 후보)
- ①의도파악·⑤보완 루프는 **디자인·보안만 명시**. 나머지 5축은 SRS 암묵·pjt_end 보고에 의존(3단계).
- ⑦테스트의 ②생성(테스트 계획)이 단계 미배정.
- 위는 "값 하는 곳에만" 원칙에 따른 의도적 경량화 — 일괄 확장은 과설계 위험.

*v1.0 (2026-06-20) — 신규. 개발프로세스.pptx '관리 체계' 슬라이드의 거버넌스 정본.*
