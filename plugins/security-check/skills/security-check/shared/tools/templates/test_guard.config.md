# 테스트·품질 강제 가드 (test_guard) — 벤더링 템플릿
> 커버리지·핵심 흐름을 build/CI에서 강제. 임계 미달 시 빌드 실패.

## 1. 커버리지 게이트
```jsonc
// vitest/jest 설정 — 임계 미달 시 exit≠0 (프로젝트 성격에 맞게 조정)
"coverage": { "lines": 70, "functions": 70, "branches": 60, "statements": 70 }
```
```bash
"test:cov": "vitest run --coverage"     // 임계 미달 → 실패
```
> 임계는 rigor 수준에 맞춤: prototype=낮게/면제, mvp=핵심 모듈만, production=전역 상향.

## 2. 핵심 User Flow 스모크 (필수)
- 대표 시나리오 1건 이상 E2E 스모크(화면→서버→DB→응답)가 CI에서 green.

## 3. 연결 + 검증
```jsonc
"build": "npm run test:cov && <build>",
"ci": "npm run test:cov && npm run test:e2e:smoke"
```
검증: 커버리지를 임계 아래로 떨어뜨려(테스트 삭제) 빌드가 실패하는지 1회 확인.

## 4. 회귀 방지 (권장)
- 버그 수정 시 **회귀 테스트 동반**(두 모자 — 구조 변경과 결함 수정을 한 커밋에 섞지 않는다). 플레이키 테스트 격리·표식.
