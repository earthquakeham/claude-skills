# API 계약 강제 가드 (api_guard) — 벤더링 템플릿
> API 명세(OpenAPI 등)와 실제 구현의 계약 일치를 build/CI에서 강제.

## 1. 명세 린트 (OpenAPI 유효성)
```bash
# spectral: 명세 자체 검증 — 버전·에러 스키마·보안 스킴 필수 룰
spectral lint docs/design/api.yaml --fail-severity=warn
```
- 필수 룰: 모든 작업에 `operationId`·표준 에러 응답(4xx/5xx) 스키마·인증 스킴 선언.

## 2. 계약 테스트 (명세 ↔ 구현 일치)
```bash
# 명세 대비 실제 응답 스키마 검증 (예: schemathesis / dredd / vitest+zod)
schemathesis run docs/design/api.yaml --base-url=$API_URL --checks all
```
- 요청/응답이 명세를 벗어나면 실패. **신규 엔드포인트는 명세 먼저(spec-first)**.

## 3. 연결 + 검증
```jsonc
"build": "spectral lint docs/design/api.yaml && <build>",
"test:contract": "schemathesis run docs/design/api.yaml ..."   // CI 필수
```
검증: 명세에 없는 필드를 응답에 심거나 에러 스키마를 빼고 빌드/계약 테스트가 실패하는지 1회 확인.

## 4. 멱등성·버전 (권장 점검)
- 변경 시 호환성 — breaking change는 버전 범프. 멱등 메서드(PUT/DELETE) 멱등성 테스트.
