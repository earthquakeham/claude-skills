---
description: "방향성 브리프(design/*.md)를 정량 토큰·컴포넌트·운영규칙으로 구체화하는 생성 표준. /pjt-start가 적용, /design check이 G9로 검증. 캐노니컬 출력=Tailwind v4 @theme."
---

# 디자인 생성 표준 (R_Design_Build)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (`/pjt-start` 생성 단계)
- **Parent Rule**: [R_Design_Standard.md](file://~/coding/.agents/governance/R_Design_Standard.md)
- **Referenced by Workflow**: `/pjt-start`(생성), `/design check`(생성물 검증 G9)
- **Audit Sheet**: [A_Design_Quality.md](file://~/coding/.agents/governance/A_Design_Quality.md) §0-1 9)
- **Status**: L2 표준 — 디자인 생성(방향성→구체화) (v1.1 — 3축 색 모드·유동 컨테이너·컨트롤 치수 토큰)
---

본 표준은 **방향성 브리프**를 받아 **좋은 디자인의 구체적 산출물**로 변환하는 결정적 절차다. 브리프는 *완성된 디자인이 아니라 방향성*이며(`coding/design/*.md`, `_schema.md` 형식), 본 표준이 이를 **(1) 정량 토큰 → (2) 컴포넌트 → (3) 운영규칙**으로 구체화한다. 보편 품질(G1~G8)·방향성 충실도(G9)·프로토 계승(G10)·**강제 커버리지(G11)** 는 `/design check` 이 검증한다. 특히 G11 은 **여기서 설치한 가드가 §0-1 의 어느 항목을 덮는지**를 대응표로 요구하므로, 생성 시 `design_report.md` 에 연결 지점을 남겨야 한다.

루프: **브리프 → 생성(본 표준) → `design_report.md`에 브리프 포인터 기록 → `/design check` 검증(G1~G8 + G9) → FAIL 시 §A·§B 재적용**.

---

## 0. 입력·출력 계약

- **입력:** 단일 브리프 `coding/design/<name>.md` (`_schema.md` 섹션 1~9). 한 프로젝트 = **하나의 브리프**(혼합 금지).
- **캐노니컬 출력:** Tailwind v4 `@theme` 블록 — **Type A** `frontend/src/index.css`, **Type B** `src/index.css`. 토큰의 단일 출처(SoT)는 이 `@theme` 하나다(TS 객체·`:root` 이원화 금지).
- **표기:** 브리프 내부 토큰 심벌(`{colors.primary}`/`--brand-primary`)을 @theme 표준 변수명으로 1:1 변환한다.

---

## A. 토큰 매핑 (결정적 — 6대)

브리프 섹션 → `@theme` 변수. **모든 정량값은 브리프에서 가져오고, 누락 시 ⚠️로 표시하고 추정 입력하지 않는다.**

### A-1) 색상 (브리프 §2 → `--color-*`)
- 역할별로 `--color-primary`, `--color-surface`, `--color-surface-elevated`, `--color-text`, `--color-text-muted`, `--color-border` 생성.
- semantic: `--color-success` `--color-warning` `--color-error` `--color-info`.
- 브리프의 hex·역할을 보존한다. 다크/라이트가 브리프에 있으면 `@theme` + 다크 셀렉터로 분리.
- **3축 색 모드:** 라이트·다크에 더해 **고대비(high-contrast)** 오버라이드 토큰을 별 셀렉터(`[data-high-contrast]`)로 둔다(접근성·G7-8 입력).

### A-2) 타이포그래피 (브리프 §3 → `--font-*` 등)
- 패밀리: `--font-display`, `--font-body`, (필요 시 `--font-mono`) + fallback 스택.
- 위계 표의 각 레벨 → `--text-{role}`(크기) + 쌍 `--text-{role}--line-height`, `--font-weight-{role}`, `--tracking-{role}`.

### A-3) 간격·레이아웃 (브리프 §4 → `--spacing-*`, `--container-*`)
- base unit(4 또는 8px) 기준 `--spacing-*` 스케일. 섹션 리듬 토큰 포함.
- 컨테이너 최대 폭 `--container-*`, 브레이크포인트가 브리프에 있으면 `--breakpoint-*` (**태블릿 768~1024 구간 포함**).
- **유동 치수:** 핵심 컨테이너·타이포는 `clamp(min, vw/vh, max)`로 토큰화(예: `--container-panel-h: clamp(560px,68vh,820px)`)해 디바이스 자동 최적을 보장한다.

### A-4) 모양 (브리프 §5 → `--radius-*`)
- 최소 5단계 `--radius-{sm..full}`. 브리프의 모양 언어(pill 중심·0px 엔지니어링 등)를 단계 값으로 반영.

### A-5) 깊이 (브리프 §6 → `--shadow-*`)
- 레벨별 `--shadow-{sm,md,lg}` + 시그니처(예: `--shadow-glow-*`). 브리프가 "무그림자"면 그림자 토큰을 만들지 않고 표면 색 계층으로 대체.

### A-6) Z-레이어·치수 (보조 → `--z-*`, `--size-*`)
- 레이어 맵: `--z-base/dropdown/sticky/modal/toast`.
- **컨트롤 치수 토큰(필수):** 말단 컨트롤 높이·터치타겟을 `--size-*`로 표준화 — `--size-control-h`(기본)·`--size-control-h-sm`·`--size-touch-min`(≥44px)·`--size-input-h`. 페이지별 임의 높이 금지.

---

## B. 컴포넌트 도출

- 브리프 §7(Buttons/Cards/Inputs/Navigation/Image)을 [R_Design_Standard.md](file://~/coding/.agents/governance/R_Design_Standard.md) **G4 계약**으로 조립한다.
- 각 공용 컴포넌트는 **상태(default/hover/focus/disabled/loading) · 변형(variant) · 접근성(focus-visible·aria·대비) · 반응형**을 모두 갖춘다.
- A 토큰만 사용한다(하드코딩 금지). 페이지별 ad-hoc 클래스 금지 — variant로만.
- 폴더 규약은 기존 패턴을 따른다: `components/{ui, layout, ...역할}`.
- 반복되는 동일 위계(KPI 카드·섹션 헤더·입력 등)는 공용 컴포넌트/variant로 승격(dual source 금지).
- **variant는 타입 강제 구현:** `cva`(class-variance-authority) 또는 타입 Record로 variant·size·상태를 강제한다(className 임의 조합 금지 — 계약이 코드로 강제돼야 위치 무관 동일성이 보장됨).
- **원자 컨트롤 최소 카탈로그(필수 공용화):** Button·Input·Select/Dropdown·Checkbox·Radio·Toggle·Tooltip·Tag/Chip·Pagination·Slider·Accordion·Modal/Dialog·Tabs·Toast·Table·KPI Card. 브리프에 쓰이는 컨트롤은 ad-hoc 금지, 본 카탈로그의 공용 컴포넌트로만 구현(미구현 시 ⚠️).

---

## C. 운영규칙 기록

- **Do/Don't:** 브리프 §8을 프로젝트 `design_report.md`에 그대로 옮겨 적용 규칙으로 고정.
- **예외:** 브리프 §9(Exceptions to design-standard) → `design_report.md`에 `사유 + 범위 + 만료`로 기록(G9-8 입력).
- **버전:** 브리프 `version`·`last_updated`를 토큰 파일 헤더 주석 + `design_report.md` 메타에 남긴다.

---

## D. 핸드오프 (검증 연결)

- 생성 직후 `design_report.md` **상단 메타**에 포인터를 기록한다:
  - **`방향성 브리프: design/<name>.md`** (필수 — `/design check` G9의 입력)
  - 토큰 출력 경로, 생성 일시.
- 토큰 파일 머리에도 주석으로 `/* 방향성 브리프: design/<name>.md (R_Design_Build v1.0) */`.
- 이후 `/design check`이 §0-1 **1~8(보편 품질) + 9(방향성 충실도)** 를 전수 점검한다. **FAIL(특히 G9) 시** 본 표준 §A·§B로 돌아가 재적용한다 — 이것이 생성·검증 루프다.

---

## 가드레일

- 브리프에 없는 정량값을 추정해 채우지 않는다(⚠️ [누락됨]으로 남기고 사용자 확인).
- 토큰 SoT는 `@theme` 하나. 같은 토큰을 두 형식에 중복 정의하지 않는다.
- 한 프로젝트는 단일 브리프만 따른다(테마 혼합 금지, G9-9).
- 기존 프로젝트의 다른 토큰 형식(TS·`:root`) 마이그레이션은 본 표준 범위 밖(별도 합의).

---

*v1.1 (2026-06-01) — 3축 색 모드·유동 컨테이너 토큰·컨트롤 치수 토큰·원자 컨트롤 카탈로그·variant 타입강제 추가(projects 실증 반영). v1.0 — 신규. 캐노니컬=Tailwind v4 @theme.*
