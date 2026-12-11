# 산정 기준 — 시간 × 단가 방식의 기본값과 출처

> /app-estimate 가 단가·예비비·추정 등급의 **기본값을 고르고 근거를 적을 때** 읽는다.
> 출처 신뢰도: **[검증]** 원문 확인 · **[재인용]** 집계 사이트·블로그 · **[관행]** 공식 표준 없음. 2026-10-21 조사.

## 1. 산정 방식 — 하나뿐이다

```
산정 금액 = Σ(WBS 작업 시간 × 역할 단가) + 실비(원가 그대로) + 예비비(인건비 × %)   — 세전
부가세     = 제시 가격 × 세율 (Cover 별도 줄)
```

| 요소 | 어떻게 정하나 | 근거 자리 |
|---|---|---|
| 시간 | 작업 하나 4~40시간, 공급자의 계획값. 누락 검사(화면·저장·연동·테스트·배포·문서·회의) | WBS 완료 기준 · `terms.assumptions` 의 생산성 가정 · 실적 보정(`hours_calibration`) |
| 단가 | 공급자 실제 단가. 벤치마크 열(§2)로 할인폭을 보여 준다 | Inputs 단가표 `source` |
| 예비비 | 인건비의 10~20% (§4) | Inputs |
| 불확실성 | 추정 등급 Class 1~5 → Low–High 범위 (§5) | Cover |
| 결제 | 마일스톤 % (착수 25~30 / 중간 / 최종 10~30) | Payments |

**기능점수(KOSA FP) 방식은 쓰지 않는다.** 2026-10-21~22 에 교차검증용으로 함께 계산했으나(공표 단가를 공급자 단가 수준으로 환산), 사용자 결정으로 뺐다 — 비교가 혼란을 주고 설명이 견적서보다 길어졌다. 공공 조달(기능점수가 관행)은 이 스킬 산출물을 **참고용**으로만 쓴다.

## 2. 단가 기본값

### 2.1 미국 청구 단가 벤치마크 (USD/시간, 2026)

| 역할 | 계약직 급여 | 에이전시 청구 단가 | 출처 |
|---|---|---|---|
| PM / BA | — | 90 ~ 160 | Akoode 2026 [재인용] |
| UI/UX | — | 80 ~ 140 | Akoode 2026 [재인용] |
| 개발자(일반) | 50 ~ 80 | 72 ~ 115 | KORE1 2026 [재인용] |
| 개발자(시니어) | — | 100 ~ 150 | KORE1 2026 [재인용] |
| QA | 45 ~ 70 | 65 ~ 120 | KORE1·Akoode [재인용] |
| BLS OEWS 2025.5 SW개발자 | 중위 ≈ $65/h · 평균 ≈ $71/h (연봉 ÷ 2,080) | — | WageDex 재인용 [재인용] — bls.gov 원문은 봇 차단 |
| GSA MAS 공시 | — | 입문 $93 ~ 아키텍트 $195~226 | GovTribe [재인용] |

청구 단가 구성: `(인건비 원가 + 간접비) × (1 + 이익률) ÷ 청구 가능 시간`. 활용률 70~85%, 청구 단가 ≥ 시간당 원가 3배가 에이전시 권장 [재인용 parakeeto·agiled].

### 2.2 고객 유형별 기본값 선택

| 고객 유형 (질문 ④) | 통화 기본 | 단가 기본 | 세금 | 비고 |
|---|---|---|---|---|
| 해외(미국) 고객 | USD (환율 병기) | 공급자 실제 단가. 벤치마크 열은 미국 시장가 | 0% (해외 용역) — 세무 확인 | 가치 대비 저렴함을 벤치마크 열로 보여 준다 |
| 국내 민간 | KRW | 공급자 실제 단가. 벤치마크는 KOSA SW기술자 평균임금(일평균 ÷ 8, §2.3) | 10% 부가세 별도 표기 | 평균임금은 매년 갱신(KOSA 공표) |
| 국내 공공 | KRW | 공급자 실제 단가 + §2.3 벤치마크 | 10% | 공공 조달은 기능점수 방식이 관행 — 이 견적서는 **참고용**이라고 보고에 적는다 |

**단가는 추측으로 쓰지 않는다.** 공급자의 실제 단가가 없으면 사용자에게 묻는다(「시간당 얼마를 받고 싶은가」는 사용자만 안다 — R_User_Question §3 영역).

### 2.3 한국 벤치마크 — KOSA 2026년 적용 SW기술자 평균임금 (2025-12-19 공표, 일평균 원)

| 직무 | 일평균 | 시간당(÷8) | 스펙 역할 |
|---|---|---|---|
| IT PM | 492,039 | 61,505 | PM |
| 응용SW개발자 | 378,250 | 47,281 | MOB 상한 · ALG |
| 시스템SW개발자 | 284,888 | 35,611 | MOB 하한 |
| UI/UX 기획·개발자 | 336,666 | 42,083 | UX |
| IT품질관리자 | 538,638 | 67,330 | QA 상한 |
| IT테스터 | 197,714 | 24,714 | QA 하한 |
| 데이터분석가 | 414,600 | 51,825 | DAT |

출처 [재인용] itmopick.com/labor-rate · 우거래처 · IT데일리 — 원문은 sw.or.kr(한국소프트웨어산업협회) 공표문. 매년 12월 갱신되므로 견적일 기준 최신 공표를 확인한다.

## 3. 시간 추정의 근거

- 작업 하나 **4~40시간**. 넘으면 쪼갠다. 완료 기준은 검수자가 예/아니오로 답할 수 있는 문장.
- 시간은 공급자의 계획값이라 외부 공식이 없다. 대신 (a) 명세 대비 **누락 검사**, (b) `terms.assumptions` 의 **생산성 가정**(1인 개발·같은 스택 경험·AI 보조), (c) 과거 실적으로 만든 **`hours_calibration`**(Reconcile 참고값, WBS 불변) 세 가지를 근거로 남긴다.
- 단계별 비중이 §4 관행과 크게 다르면 누락·과다를 먼저 의심한다.
- 금지: 목표가에 맞춰 시간을 깎거나, 적어 보인다고 올리는 것. 둘 다 역산이다.

## 4. 단계 비중·예비비·유지보수 (관행)

| 항목 | 값 | 출처 |
|---|---|---|
| Discovery 5~15% · Design 10~25% · Development 40~65% · QA 10~15% · Launch 3~10% | 2026 앱 비용 가이드 종합 | [재인용] dbbsoftware·catdoes·sparx |
| 예비비(고정가) | 10~20% (범위 명확 10%) | [재인용] postmvp; GAO-20-195G 는 위험 분석 근거 요구 |
| 연간 유지보수 | 빌드 인건비의 15~20% | [관행] |
| 미국 커스텀 앱 총액 | $40k~150k 다수, MVP $80k~ | [재인용] topflight·bubble |

## 5. 추정 등급 (Inputs §C)

| Class | 정의도 | 범위 | 이름 |
|---|---|---|---|
| 5 | 0~2% | −50% / +100% | ROM |
| 4 | 1~15% | −30% / +50% | Feasibility |
| 3 | 10~40% | −20% / +30% | Budgetary |
| 2 | 30~75% | −15% / +20% | Control |
| 1 | 65~100% | −10% / +15% | Definitive |

AACE 18R-97 요약 [재인용 pmstudycircle]. SW 「불확실성의 원뿔」은 개념 단계 0.25×~4× [재인용 construx]. 명세서(CLAUDE.md 수준)가 있으면 Class 3, 요구사항 한 줄뿐이면 Class 4~5.

## 6. 견적서 필수 구성 (미국 관행, 양식이 전부 담는다)

첫 장 요약(총액·범위·기간·계약방식·유효기간 30일) → 단계→작업→역할×시간×단가 → 실비·예비비 별도 → 마일스톤 결제 → **가정·제외**(가장 비싼 누락) → 변경 관리 → 검수 기준 → 보증·IP·비밀유지 → 서명 → (선택) 2차 확장을 「미포함」으로 함께.

## 7. 출처
- KORE1 https://www.kore1.com/tech-contractor-hourly-rates-2026/ · Akoode https://www.akoode.com/blog/software-development-cost-in-usa · Adevs https://adevs.com/blog/custom-software-development-cost-usa/
- WageDex(BLS 재인용) https://wagedex.com/jobs/software-developers · GovTribe https://govtribe.com/vendors/standard-data-inc-dot
- Parakeeto https://www.parakeeto.com/blended-rate/ · Agiled https://agiled.app/hub/agencies/utilization-rate · TimeTackle https://www.timetackle.com/blended-rate-calculation/
- PostMVP https://postmvp.dev/blog/fixed-price-software-development/ · Saigon Technology https://saigontechnology.com/blog/time-and-material-vs-fixed-price/ · Wavect https://wavect.io/blog/software-agency-proposal-teardown/ · Deemzo https://deemzo.com/guides/write-fixed-price-proposal
- GAO-20-195G https://gao.gov/products/GAO-20-195G · PM Study Circle https://pmstudycircle.com/rough-order-of-magnitude-rom-vs-definitive-estimate/ · Construx https://www.construx.com/blog/the-cone-of-uncertainty/
- KOSA SW기술자 평균임금 https://www.sw.or.kr (공표문) · https://itmopick.com/labor-rate (재인용) · 앱 비용 가이드 https://dbbsoftware.com/insights/mobile-app-development-cost-breakdown · https://topflightapps.com/ideas/app-development-costs/
