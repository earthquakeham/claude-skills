# 디자인 토큰 강제 가드 (design_guard) — 벤더링 템플릿

> `/design apply` 4단계가 프로젝트에 **복사·적응**하는 재사용 산출물.
> 목적: 토큰·공용 컴포넌트를 만들어도 *사용을 강제하지 않으면* 임의값·생 hex·생 원자요소가 새어 드리프트가 생긴다.
> 본 가드를 **build/CI에 물려 위반 시 빌드 실패**시키는 것이 "③ 진행중 강제"의 본체다.
> **연결되지 않은 lint는 가드로 인정하지 않는다.**

## 0. 적응 가이드 (스택별 — 복사 후 프로젝트에 맞게 조정)
- React/JSX·Tailwind v4 기준 골격. Vue/Svelte·CSS-only는 동일 의도로 규칙만 치환.
- 플러그인은 프로젝트가 보유한 것을 사용한다(없으면 설치는 운영자 승인 후). 본 템플릿은 **추가 플러그인 없이 core ESLint(`no-restricted-syntax`)로 동작하는 규칙을 기본**으로 한다.

## 1. ESLint — 생 원자요소·임의값 금지 (flat config 발췌)
```js
// eslint.config.mjs 에 병합
export default [{
  files: ["**/*.{tsx,jsx}"],
  ignores: ["**/components/ui/**"],   // 공용 컴포넌트 정의부는 예외
  rules: {
    "no-restricted-syntax": ["error",
      // (1) components/ui 밖에서 생 원자요소 직접 작성 금지 — 공용 컴포넌트만 사용
      { selector: "JSXOpeningElement[name.name=/^(button|input|select|textarea)$/]",
        message: "생 원자요소 금지 — components/ui 의 공용 컴포넌트를 사용하라(토큰 강제)." },
      // (2) Tailwind 임의값(text-[..]/bg-[..]/w-[..] 등) 금지 — 토큰 유틸리티만
      { selector: "Literal[value=/(^|\\s)(text|bg|border|w|h|p|m|gap|rounded|shadow)-\\[/]",
        message: "임의값(text-[..] 등) 금지 — @theme 토큰 유틸리티만 사용하라." },
      // (3) className 등 문자열 내 생 hex 색상 금지
      { selector: "Literal[value=/#[0-9a-fA-F]{3,8}\\b/]",
        message: "생 hex 색상 금지 — 색은 @theme 색 토큰만 사용하라." }
    ]
  }
}];
```

## 2. Stylelint — CSS/스타일 내 생 hex 금지 (선택, CSS 파일이 있을 때)
```json
{ "rules": {
    "color-no-hex": true,
    "declaration-property-value-disallowed-list": { "/.*/": ["/\\b\\d+px\\b/"] }
  },
  "ignoreFiles": ["**/index.css"] }
```
> `index.css`(=@theme 토큰 정의부)는 hex 원본이 사는 곳이므로 예외. 그 외 파일에서 생 hex·생 px 금지.

## 3. 연결 (핵심 — 이게 빠지면 가드 아님)
`package.json` 또는 CI에 물린다. **위반 시 exit≠0 → 빌드/배포 차단.**
```jsonc
// package.json
"scripts": {
  "lint:design": "eslint . && stylelint \"**/*.css\"",
  "build": "npm run lint:design && <기존 build>",        // 빌드 전단 게이트
  "prebuild": "npm run lint:design"                       // 또는 prebuild 훅
}
```
- ⚠️ **2중 차단을 만들지 않는다.** 배치는 `R_Technical_Standards §6-1` 판정 순서가 정하고, 정적 검사는
  **② 빌드 파이프라인 한 곳**에서 멈춘다. pre-commit(④)·CI(③)에 같은 검사를 **또** 걸면
  「같은 검사를 두 곳에 두지 않는다」(§6-3 ③) 위반이며, `automation_scan.py --strict` 가 `[중복]`으로 잡는다.
- ⚠️ `npm config get ignore-scripts` 가 `true` 면 `prebuild` 가 돌지 않는다 → `build` **본문**에 넣는다.
- `design_report.md` 「디자인 생성 메타」에 **연결 지점(어느 스크립트/CI)**을 기록한다.

## 4. 예외·확장 경로 (성장은 막지 않음)
- **1회성 정당 예외**: `// eslint-disable-next-line no-restricted-syntax` — 리뷰에 드러나게.
- **새 값/부품 필요**: 임의값이 아니라 **@theme 토큰 / `components/ui/`에 정식 등재** 후 사용(등재는 통과, 흩뿌리기만 차단).

## 5. 작동 검증 (설치 후 1회 — 미작동이면 '미설치')
```bash
# 임의값을 한 줄 심고 빌드가 실패하는지 확인
echo 'const x=()=><div className="text-[13px]">x</div>;' > src/__guard_probe.tsx
npm run lint:design && echo "❌ 가드 미작동(통과되면 안 됨)" || echo "✅ 가드 작동(빌드 차단)"
rm -f src/__guard_probe.tsx
```
> design apply 5단계·design check·pjt_end가 이 검증을 **재실행**해 "가드 생존"을 확인한다.
