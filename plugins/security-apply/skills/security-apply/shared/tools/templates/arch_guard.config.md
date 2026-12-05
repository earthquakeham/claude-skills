# 아키텍처 강제 가드 (arch_guard) — 벤더링 템플릿
> 레이어 경계·의존 방향을 build/CI에서 강제. 관심사 분리(SoC) 침식 차단.

## 1. 레이어 경계 (의존 방향)
- **UI → services/lib 경유만**, UI가 DB/외부 API 직접 호출 금지.
- **비즈니스 로직은 `services/`에만**(컴포넌트·라우트에 금지).
```js
// ESLint no-restricted-imports (예)
"no-restricted-imports": ["error", { "patterns": [
  { "group": ["**/db/*","**/prisma*"], "message": "UI/컴포넌트에서 DB 직접 import 금지 — services 경유." }
]}]
```

## 2. 순환 의존 금지 + 경계 룰 (dependency-cruiser)
```bash
depcruise src --validate .dependency-cruiser.js   # 순환·역방향 의존 검출 시 실패
```
- 룰 예: `services → ui` 역참조 금지, 모듈 간 순환 금지.

## 3. 연결 + 검증
```jsonc
"build": "eslint . && depcruise src --validate && <build>"
```
검증: UI에서 DB를 직접 import하거나 순환 의존을 심어 빌드가 실패하는지 1회 확인.

## 4. 폴더 구조 정합 (권장)
- `R_Project_Structure` Type A/B 구조와 일치(관심사별 디렉터리). 신규 모듈은 형제 패턴 준수.
