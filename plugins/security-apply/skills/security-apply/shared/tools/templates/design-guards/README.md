# design-guards — 디자인 강제 가드 이식 템플릿

`/design apply` 4단계(강제 가드 설치)가 복사해 쓰는 자산이다. 이게 없으면 프로젝트마다
가드를 0에서 다시 만들게 되고, 실제로 그래서 **한 프로젝트에만 가드가 있는 상태**가 오래 갔다.

## 무엇이 들어 있나

| 파일 | 역할 | 의존성 |
| :--- | :--- | :--- |
| `design-guard.sh` | 드리프트 래칫 10지표(임의값·생 hex·생 원자요소·표·머리부품·BP그리드·i18n 우회·img·모션) | bash·grep·node |
| `design-guard.conf.example` | 프로젝트별 경로·부품 이름. **본체 대신 이 파일만 고친다** | — |
| `token-mirror-guard.sh` | TS 색 미러 ↔ CSS 정본 대조(캔버스·OG 색이 사이트와 어긋나는 것 차단) | bash·grep |
| `design-guard.yml` | GitHub Actions 연결(`<APP_DIR>` 치환) | — |

브라우저를 물어야 하는 가드(반응형 기하·터치 타겟·포커스 가시성·번들 예산)는 여기 없다.
playwright 설치와 CI 시간이 붙어 프로젝트마다 비용이 생기므로, 필요한 프로젝트에서
Web_Example 의 `responsive-guard.mjs`·`design-runtime-guard.mjs`·`bundle-budget-guard.sh` 를
직접 가져간다(2026-08-17 결정 — 이식 범위를 의존성 없는 것으로 한정).

## 이식 절차 (5단계)

1. `design-guard.sh`·`token-mirror-guard.sh` 를 앱의 `scripts/` 로 복사한다.
2. `design-guard.conf.example` 를 같은 폴더에 `design-guard.conf` 로 복사하고 값을 채운다.
   - 공용 원자 컨트롤이 사는 경로(`PRIMITIVE_PATHS`), 표 부품 경로(`TABLE_ALLOW`),
     페이지 머리 부품 이름(`HERO_COMPONENTS`), 다국어 여부(`I18N_ENABLED`), 토큰 CSS 경로.
   - **본체(`design-guard.sh`)는 고치지 않는다.** 고치기 시작하면 프로젝트마다 다른 가드가 되어,
     한 곳에서 고친 버그가 다른 곳에 전해지지 않는다.
3. `bash scripts/design-guard.sh` 를 1회 실행한다 → `design-guard-baseline.txt` 가 현재값으로 생성된다.
   이 파일을 **커밋한다**(기준선이 저장소에 없으면 래칫이 성립하지 않는다).
4. `package.json` 에 연결한다: `"prebuild": "bash scripts/design-guard.sh && bash scripts/token-mirror-guard.sh"`
   ⚠️ **`npm config get ignore-scripts` 를 먼저 확인한다.** `true` 면 `prebuild` 가 **실행되지 않으므로**
   `build` 스크립트 **본문에 직접** 넣는다 — `"build": "bash scripts/design-guard.sh && <원래 build>"`.
   훅에만 있고 본문에 없으면 **로컬 빌드가 통과해도 가드는 돈 적이 없다**(실측 사례 있음).
5. **`design-guard.yml` 은 기본적으로 설치하지 않는다.** 이 가드는 bash·grep·node 만 쓰는 **정적 검사**라
   `R_Technical_Standards §6-1` 판정 순서에서 **② 빌드 파이프라인**에 멈춘다 — 4번이 곧 강제 지점이다.
   CI(③)에 **또** 올리면 「같은 검사를 두 곳에 두지 않는다」(§6-3 ③)를 어기고, CI 예산이 마르면 강제가 죽는다.
   워크플로가 필요한 경우는 **브라우저·에뮬레이터가 있어야만 되는 검사**(반응형 기하 회귀·터치 타겟 실측·
   대비 측정)를 함께 돌릴 때뿐이며, 그때도 **정적 검사는 CI 잡에서 뺀다.**
6. 배치를 프로젝트 `CLAUDE.md` 「자동화 배치」 표에 적고 **대조한다**:
   `python3 ${CLAUDE_SKILL_DIR}/shared/tools/automation_scan.py --strict <프로젝트 경로>` → 중복·미등재면 `exit 1`.
   > ★ 2026-08-29 실측 — 이 템플릿의 옛 5단계가 CI 설치를 의무화한 결과, 세 프로젝트
   > (Web_Example·App_Example·App_Example)에서 **같은 검사가 빌드·CI·로컬 훅 3곳**에 있었다.
   > 규칙은 처음부터 옳았고(§6-1), 이 템플릿이 그 규칙과 반대로 지시하고 있었다.

## 작동 확인 (필수)

임의값 한 줄(`className="text-[13px]"`)을 아무 `.tsx` 에 넣고 `bash scripts/design-guard.sh` 를
돌려 **exit 1 이 나는지** 본다. 안 나면 미설치로 간주한다(`/design apply` 5단계 규정).

## 래칫이란

기존 코드에 위반이 이미 쌓인 상태에서 "0"을 강제하면 아무도 못 쓴다. 그래서 현재값을
기준선으로 잡고 **늘어나면 실패**시킨다. 줄면 기준선을 자동으로 내려 다시 못 늘게 한다.
새 프로젝트는 기준선이 전부 0으로 생성되므로 **첫 위반부터 막힌다**.

## 원본과의 관계

이 템플릿은 Web_Example `frontend/scripts/` 실전 운용본에서 파생했다. 원본에 지표가
추가되거나 판정이 고쳐지면 여기에도 반영해야 한다 — 반영하지 않으면 새 프로젝트가
이미 해결된 문제를 다시 겪는다. (2026-08-17 파생 시점: 10지표, 원본과 산출값 완전 일치 검증.)
