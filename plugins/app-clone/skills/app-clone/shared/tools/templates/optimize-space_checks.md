# /optimize-space — 카테고리별 실행 명령·판정 상세 (부록)

> **정본은 `~/.claude/commands/optimize-space.md` 다.** 이 파일은 그 1) 정밀 스캔 단계가 **lazy 참조**하는 상세다
> (2026-10-08 분할 — 본문이 L4 분량 상한 500줄·60,000자를 넘었다 · `/audit-docs` 항목 3).
> 단계 번호(①~㉑ · ④-1~④-10)는 본문 표와 같다. 본문을 고치지 않고 여기만 고치면 표와 상세가 갈라진다 — **둘을 함께 고친다.**

**⑥-b (b)를 이름만 보고 R 로 확정하지 않는다(MUST).** 내용을 **1회 열어** 두 갈래로 가른다.

| 갈래 | 무엇 | 판정 |
| :--- | :--- | :--- |
| 상태 캐시 | 버전 파일·링크 정보 — **도구가 계속 쓴다** | `R` 보존 |
| **세션 작업 흔적** | task brief·report·review diff·progress 로그 — **끝난 실행의 기록물** | **🟡 사용자 선택지** |

- 작업 흔적은 「가치 정보만 정식 문서로 승계 후 삭제」를 기본 제안으로 한다. diff 류는 git 이력으로 되살릴 수 있음을, progress 류는 **다른 곳에 없는 잔여 이슈**가 들었을 수 있음을 함께 적는다.
- ⚠️ **(a) 만 보면 (b) 가 어느 카테고리에도 안 걸려 미분류로 흘러간다** — 2026-08-08 실측: `supabase/.temp` 9건·`.vercel` 2건이 그렇게 샜다(2026-08-10 실측으로는 28개 프로젝트에 광범위 분포).
- ⚠️ 2026-08-14 실측: `.superpowers/sdd` 28파일을 **이름 패턴만으로 R 보존**했다가 재점검에서 전량 작업 흔적으로 판명됐다(승계 가치는 `progress.md` 의 잔여 이슈 3건뿐).

**③ 실행 명령** — 이름패턴만으로 끝내지 말고 내용·트리까지 실증한다:
```bash
# (a) 동기화 사본 — 숫자 접미 일반형(확장자 무·유 모두)
find . \( -path "./.git" -o -path "*/node_modules" \) -prune -o -type f \
  \( -name "* [0-9].*" -o -name "* ([0-9]).*" -o -name "* [0-9]" \) -print > "$WORK/cat-3a.txt"
# (b) 교차 디렉터리 내용해시 동일본 (이름 달라도 검출)
# BSD xargs는 -d 미지원 → -0. 동일 해시를 "군(群)"으로 묶어 출력(3개 이상 중복도 1군으로)
# ⚠ awk 의 **전체레코드 변수**(달러기호+0)를 쓰지 않는다 — 슬래시 명령 로더가 그 토큰을 인자값으로
#    치환해 명령이 깨진다(2026-08-08 실측). 이 주석에도 그 토큰을 적지 않는다(주석까지 치환된다).
#    경로는 $2 이후 필드를 이어붙여 재구성한다(공백 포함 파일명도 보존된다).
tr '\n' '\0' < "$WORK/inventory.txt" | xargs -0 shasum \
  | awk '{h=$1; p=$2; for(i=3;i<=NF;i++) p=p" "$i; g[h]=g[h]"\n  "p; c[h]++} END{for(k in c) if(c[k]>1) printf "[%s x%d]%s\n", substr(k,1,8), c[k], g[k]}' \
  > "$WORK/cat-3b.txt"
# (c) 의심 디렉터리쌍 트리 동일성 (예: 루트 vs 하위 중복)
diff -rq <dirA> <dirB>
```
**③-b 일부러 둔 동일본 — 후보로 올리기 전에 «부르는 곳»을 사본마다 본다(2026-11-01 신설).**
같은 내용이라도 **사본마다 부르는 곳이 다르고, 그 이름·자리를 플랫폼이나 프레임워크가 정했으면** 중복이 아니다. 하나로 합치면 한쪽이 깨진다.
| 유형 | 예(2026-11-01 App_Example 실측) | 왜 둘이어야 하나 |
| :--- | :--- | :--- |
| 플랫폼 이름 제약 | `siren_alarm.wav`(푸시) · `sound-siren-alarm.wav`(앱 재생) | 안드로이드 리소스·푸시 소리 이름은 `-` 를 못 쓴다 → 푸시용은 `_` 이름이어야 하고, 앱 코드는 자산 규칙(kebab)을 따른다 |
| 프레임워크가 정한 자리 | 앱 `assets/emblem.png` · 웹 `app/icon.png` · 웹 `public/icon-….png` | Expo·Next.js 가 아이콘 자리와 이름을 정한다 |
| 경로마다 요구되는 파일 | 짧은 `layout.tsx` 6개 | App Router 가 경로마다 한 벌을 요구한다(공용으로 빼는 것은 리팩터링이지 정리가 아니다) |
판정: 사본마다 **부르는 곳**을 찾아 「서로 다른 소비자가 각자 부른다」면 보존(근거에 소비자를 적는다). 부르는 곳이 하나뿐이거나 0이면 후보다.

**④ 실행 절차** — 자산/소스 후보의 basename를 코드 전역에서 grep해 0-hit를 고아로 올린다(불확실하면 🔴).
> ⚠️ **증빙 자산은 후보에서 뺀다** — `docs/app-clone/parity/*.png`(H1.6.11)·`docs/reports/` 첨부처럼 **코드가 참조할 이유가 없는 증빙**은 원리적으로 0-hit 다. ④ 는 「코드가 쓰다 버린 것」을 찾는 검사이지 「사람이 남긴 증거」를 찾는 검사가 아니다. 이걸 안 빼면 이식 대조 스크린샷이 통째로 삭제 후보가 된다.
```bash
for f in <후보 basename들>; do
  printf "%-30s: " "$f"; grep -rIl "$f" <코드·설정 디렉터리> --exclude-dir=node_modules --exclude-dir=.venv 2>/dev/null | tr '\n' ' '; echo
done   # 출력이 빈 줄 = 미참조 고아
```
**④-2 소스 코드 전수 고아 검사(MUST — 자산만 돌리고 끝내지 않는다).** 자산 위주로만 돌리면 죽은 컴포넌트가 통과한다 — 2026-08-14 실측: 역할이 끝난 Phase 1 스텁 컴포넌트(참조 0)가 자산 중심 ④를 그대로 통과했다. 공유 코드 디렉터리(`src/components`·`src/lib` 등, 라우트 트리 제외)의 전 파일에 대해 import 참조 0-hit 를 검출한다:
```bash
# ⚠️⚠️ **따옴표 «둘 다» 찾는다**(2026-09-28 ExampleApp 실측). `"/basename\""` 만 찾으면
#    **작은따옴표로 import 하는 저장소에서 전건 0** 이 된다 — 그 실행에서 검산이 0 을 냈고,
#    그대로 돌렸다면 **156건 전량을 «미참조»로** 올릴 뻔했다. 고친 뒤 3건.
#    ★ 이것이 아래 「표본 검산 먼저」가 실제로 값을 한 자리다. 검산이 없었으면 못 봤다.
# ⚠ 루프 안 정규식 매칭은 이스케이프가 겹쳐 조용히 전건 실패(=전량 미참조 오탐)할 수 있다(2026-08-14 실측).
#    반드시 표본 1건(확실히 참조되는 파일)이 '참조 있음'으로 나오는지 먼저 검산한 뒤 전체를 돌린다.
find src/components src/lib \( -name "*.tsx" -o -name "*.ts" \) ! -name "*.test.*" | while IFS= read -r f; do
  base=$(basename "$f"); base="${base%.tsx}"; base="${base%.ts}"
  n=$(grep -rlE "/${base}['\"]" src --include="*.ts" --include="*.tsx" 2>/dev/null | grep -c -v "^${f}$")
  [ "$n" -eq 0 ] && echo "미참조: $f"
done
```
0-hit 파일도 **머리 주석을 열어 보존 의도 선언**("향후 …용으로 보존", 스펙 참조 등)이 있으면 보존으로 판정하고, 없을 때만 🟡 후보로 올린다.

**④-2.5 조립되는 경로 — 「이름으로 grep 0」을 그대로 믿지 않는다(MUST).**
자산(사진·아이콘·소리)은 코드가 이름을 **글자로 적지 않고 «조립»** 하는 일이 많다 —
`demo-result-${shape}-${color}-${intensity}.jpg` · `${area}-${code}-${side}-source.jpeg` ·
`/presets/thumb-${shape}-${color}-medium.svg`. 그러면 basename grep 이 **0** 이지만 **쓰이고 있다.**
> ⚠️⚠️ **2026-09-28 ExampleApp 실측 — 이 확인이 없었으면 96건 중 78건을 잘못 지웠다.**
>   같은 사고가 이미 한 번 났다(D-218 — 헤어라인 견본 12장을 「grep 0」으로 지워 화면의
>   「시술 전·후」가 이틀 동안 빈 상자였다). **두 번째다.**
- **절차**: ⓐ 후보 파일명을 `-`·`_` 로 쪼개 **조각**을 만든다(`demo-result-`·`-source.jpeg`·`thumb-`)
  ⓑ 그 조각이 코드에 있으면 **조립 후보**로 보고, 조립식을 직접 열어 **어떤 값이 들어가는지** 센다
  ⓒ 선언 목록(모양 id·색 id 등)과 대조해 **그 조합이 실제로 생기는지** 확인한 것만 후보로 올린다
- ★★ **대체(fallback) 경로도 본다** (2026-10-22 ExampleApp 실측) — 「A 가 있으면 A, 없으면 B」 꼴의 코드
  (`existsSync(a) ? a : b` · `?? fallback` · `try { a } catch { b }`)는 B 의 이름을 글자로 품고 있어 grep 에 **잡히지만**,
  지금은 A 가 있어 B 가 실제로 안 쓰인다. 그래서 B 를 «미사용»으로 걷기 쉬운데, 걷으면 **A 가 사라지는 날 조용히
  다른 결과**가 나거나 빈 결과가 된다. 후보가 이런 B 이면 ⓐ 그 분기를 같은 커밋에서 함께 걷고(없으면 멈추게)
  ⓑ 산출물을 **다시 구워 diff 0** 으로 결과가 같음을 확인한다. (실측: `make_smp_cards.mjs` 의 `-after-code` → `-after-source`
  대체 — SOURCES.md 가 「쓰지 않는다」고 적은 그림을 대체 분기가 여전히 이름으로 들고 있었다.)
- ★ 그래서 후보 판정에 **선언 목록을 함께 읽는다** — 「`embo` 썸네일이 있는데 모양 목록에 embo 가
  없다」처럼, **조립식은 있는데 값이 사라진 것**이 진짜 잔재다.
```bash
for b in $(cat "$WORK/media-orphan.txt"); do
  for piece in $(basename "$b" | sed -E 's/\.[A-Za-z0-9]+$//' | tr '-_' '\n\n'); do
    [ ${#piece} -lt 3 ] && continue
    grep -rqlF "$piece" src app/src scripts supabase 2>/dev/null && { echo "조립 의심: $b (조각 $piece)"; break; }
  done
done
```

**④-3 원본 자산 폴더 내부 구분(MUST — 폴더 단위 면제 금지).** CLAUDE.md 등이 폴더 용도를 "원본 보관"(예: `assets/` 브랜드 원본 금고)으로 명시해도 **폴더 통째로 보존 면제하지 않는다** — 파일 단위로 「원본」과 「파생본」을 구분한다. *원본*(소스 jpeg·ai·psd 등)은 코드 참조 0이 정상이므로 보존, ***파생본***(크기·포맷 변환본 — `-256`·`-512`·`@2x`·`-small` 접미, 원본과 같은 이름 계열의 png/webp)은 **소비처(코드·public 파생 체인·매뉴얼) 참조가 없으면 잔재 후보**다. 판정 근거로 원본→현역 파생본 매핑(어느 원본이 어떤 서빙 파일을 낳았나)을 표로 제시한다 — 2026-08-14 실측: `assets/logo-256.png`(미사용 중간 파생본)가 "폴더 용도 명시=전량 보존" 면제에 묻혀 전수 스캔 2회를 통과했다.

**④-4 진입점 스크립트 소비자 검사(MUST — `scripts/` 를 K1 로 통과시키지 않는다).** `scripts/`·`tools/`·`bin/` 의 파일은 import 되지 않고 **명령·훅·CI·사람이 직접 실행**한다 — ④-2 의 import 잣대로는 전부 «참조 0» 이거나(오탐) 검사 범위 밖이다(누락). 그래서 **git 추적(K1)으로만 분류돼 2.5 대사까지 조용히 통과한다.** 2026-09-28 App_Example 실측: 전수 점검 직후 사용자가 「scripts 가 다 필요한가」를 묻자 **끝난 1회용 5개**(이관 1·시드 보정 1·도메인 마무리 1·초기 설정 1·쓰이지 않는 시트 렌더러 1)가 나왔다 — 점검은 이것을 한 건도 올리지 않았다.
- **소비자로 치는 것**: `package.json` scripts · `.husky/` · CI 워크플로 · 다른 스크립트 · 계약·테스트 · 앱 코드 · **스킬·슬래시 명령**(`~/.claude/commands/`·`~/.claude/skills/` — ⚠️ **저장소 «밖»이라 프로젝트 안만 grep 하면 못 본다**. 2026-09-28 ExampleApp 실측: `build_design_refs.py` 가 프로젝트 안 참조 0 이라 삭제 후보로 올랐는데 `/design refs`·`/pjt-start` 가 부르고 있었다 — 지우기 직전에 잡았다) · **안내 문서**(`CLAUDE.md`·`README`·`docs/manual`·스킬 — 「이 도구를 이렇게 쓴다」는 뜻이므로 보존 근거다)
- **소비자로 치지 않는 것**: **이력 기록**(`DECISIONS.yaml`·`WALKTHROUGH.md`·`STATE.yaml`·교정 원장·세션 노트) — 「그때 이것으로 했다」는 기록이지 「지금 쓴다」가 아니다(⑫ 규칙 1과 같은 원리 · 인용 순환은 잔재를 영구 생존시킨다)
- **판정**: 소비자 ≥1 → 보존 · 이력에만 있거나 0 → **머리 주석을 연다** — 「1회용」·`one-off`·끝난 결정(해소된 B-/D-)을 가리키면 **끝난 1회용 → 🟡 삭제 제안**(`git rm` — 이력에 남아 되살릴 수 있음을 함께 적는다) · 재실행 가능한 도구(시드 재생성·진단)면 **🟡 선택지**로 묻는다. 임의로 보존하지 않는다
```bash
# 표본 검산 먼저 — 훅이 부르는 스크립트 1건이 '소비자 있음'으로 나와야 한다(0이면 검사가 죽은 것)
HIST='DECISIONS.yaml|WALKTHROUGH.md|STATE.yaml|trace_fix_log|session'
for f in $(find scripts tools bin -maxdepth 2 -type f ! -name ".DS_Store" 2>/dev/null); do
  b=$(basename "$f")
  # ⚠️ 저장소 «밖»의 스킬·슬래시 명령도 함께 본다(위 소비자 목록) — 안 보면 스킬 전용 도구가 매번 후보가 된다
  # ⚠️ `-R` 이다 — `~/.claude/commands/*.md` 는 심볼릭 링크라 `-r` 은 따라가지 않는다
  #    (2026-11-30 실측: /pjt-check 가 부르는 exec_plan.py 를 «소비자 없음»으로 빼 버렸다).
  n=$(grep -RlF "$b" . ~/.claude/commands ~/.claude/skills --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=android --exclude-dir=ios 2>/dev/null \
      | grep -v -x "./$f" | grep -vE "$HIST" | wc -l | tr -d ' ')
  [ "$n" = 0 ] && echo "소비자 없음(이력만·0): $f — 머리: $(grep -m1 -E '^(//|#[^!]|\"\"\")' "$f" | cut -c1-80)"
done > "$WORK/cat-13.txt"
```

**④-5 벤더링 사본 검사(MUST — `.agents/` 를 K3 로 통째 면제하지 않는다).** `/pjt-start`·`/design apply` 등은 전역 템플릿(`${CLAUDE_SKILL_DIR}/shared/tools/templates/*`)·표준(`${CLAUDE_SKILL_DIR}/shared/governance/*`)을 프로젝트에 **복사해 와서 맞춰 쓰라**(벤더링·적응)고 한다. 복사만 하고 끝나면 **읽는 곳 없는 사본**이 남는데, K1(추적)·K3(`.agents/` 거버넌스)가 겹쳐 파일 단위로 한 번도 안 본다 — ④-3 의 「폴더 단위 면제 금지」와 같은 구멍이다. 2026-09-28 App_Example 실측: `guards/{api,db,test}_guard.config.md` 3개가 7-16 복사 이후 **전역과 차이 0줄 · 프로젝트 안 참조 0**(템플릿이 만들라던 `check_migrations.js` 도 없음)이었는데, 전수 점검 두 번을 통과하고 사용자가 폴더를 지목해서야 나왔다.
- 사본마다 **전역 원본 대비 차이**와 **프로젝트 안 참조**(코드·설정·CLAUDE.md·docs — 이력 기록 제외, ④-4 와 같은 잣대)를 함께 본다:

  | 원본과 | 참조 | 판정 |
  | :--- | :--- | :--- |
  | 다름(적응함) | 무관 | 보존 — 프로젝트 것이 됐다 |
  | 같음 | 있음 | 보존 — 원본으로 가리키는 곳이 있다(예: lint 설정 머리의 「가드 원본: …」) |
  | 같음 | **없음** | **⑭ 🟡 후보** — 복사로 끝난 흔적. 지워도 전역 원본은 남는다 |
- ⚠️ **거버넌스 표준 사본(`.agents/governance/R_*.md`·**`A_*.md`**)은 예외다** — ⚠️⚠️ 접두를 `R_` 로만 적어 두었더니 **`A_Design_Checklist`·`A_Design_Quality` 둘을 아예 안 봤다**(2026-09-28 실측 · 사본이 v1.2·v3.19 로 낡아 있었고 **커밋 훅이 대신 잡았다**). 감사 표준도 거버넌스 사본이다. — 스킬이 「로컬본 우선」으로 읽는 자리라 **같음 = 의도된 거울**이다. 이쪽은 반대로 **다를 때** finding(로컬본이 전역보다 낡았거나 앞섰다 — 어느 쪽이 맞는지 사용자 확인)으로 올린다.
- ⚠️ **참조는 파일 이름 그대로만 찾지 않는다 — 중괄호 묶음 표기도 찾는다.** `guards/{design,arch}_guard.config.md` 처럼
  여러 파일을 한 줄로 가리키면 `arch_guard.config.md` 라는 글자는 어디에도 없다. 2026-09-28 실기 검증에서 이 탓에
  **lint 설정이 원본으로 가리키는 `arch_guard` 를 «참조 0 → 후보»로 오탐**했다.
- ⚠️ **반대로 개념 언급을 참조로 세지 않는다.** 「`api_guard` 강제」처럼 설계 문서가 **개념**을 부르는 줄까지 세면
  복사로 끝난 3개가 전부 «참조 있음»이 돼 **검사가 죽는다**(같은 날 두 번째 실기 검증 실측). 그래서 **파일을 가리키는
  형태**(`<stem>.config` · `{…,<short>,…}_guard.config`)만 센다. 실기 결과: 현재 저장소 오탐 0 · 복사로 끝난 3개 3/3 검출.
```bash
for f in $(find .agents -type f -name "*.md" ! -path "*/governance/R_*" ! -path "*/governance/A_*"); do
  b=$(basename "$f"); g=$(ls ${CLAUDE_SKILL_DIR}/shared/tools/templates/"$b" ${CLAUDE_SKILL_DIR}/shared/governance/"$b" 2>/dev/null | head -1)
  [ -n "$g" ] || continue
  d=$(diff "$f" "$g" | grep -c '^[<>]')
  stem=${b%%.*}; short=${stem%%_*}   # arch_guard.config.md → arch_guard · arch
  r=$(grep -rlE "${stem}\.config|[{,]${short}[,}][^ ]*_guard\.config" . --exclude-dir=node_modules --exclude-dir=.git 2>/dev/null | grep -v -x "./$f" | grep -vE 'DECISIONS.yaml|WALKTHROUGH.md|STATE.yaml' | wc -l | tr -d ' ')
  [ "$d" = 0 ] && [ "$r" = 0 ] && echo "적응 안 된 벤더링 사본(참조 0): $f"
done > "$WORK/cat-14.txt"
for f in .agents/governance/R_*.md .agents/governance/A_*.md; do g=${CLAUDE_SKILL_DIR}/shared/governance/$(basename "$f")
  [ -f "$g" ] && ! diff -q "$f" "$g" >/dev/null && echo "거버넌스 사본이 전역과 다름: $f"; done >> "$WORK/cat-14.txt"
```

**④-6 도구 설정 파일 — 그 도구를 실제로 부르는가(MUST).** 설정 파일은 import 되지도 실행되지도 않는다 — **도구가 읽는다.** 그래서 ④·④-2·④-4 어디에도 안 걸리고 K1(추적)으로 통과한다. 판정은 파일이 아니라 **도구 호출**을 찾는다: `package.json` scripts · CI · 훅 · `scripts/` · 안내 문서(CLAUDE.md·README·스킬)에 그 도구의 명령이 있는가. 결정 원장에 **그 도구를 «쓰지 않는다»로 거절한 기록**이 있으면 강한 근거다. 2026-09-28 App_Example 실측: `eas.json`(8-30 배포 준비 때 생성)이 읽는 곳 0 · `eas` 명령 0 · 결정 원장에 「EAS Build 거절 — 로컬 Xcode·Gradle 로 충분」인 채로 전수 점검을 통과했다.
```bash
# 설정 파일 → 그 도구의 명령(정규식). 새 도구를 만나면 한 줄 더한다.
while IFS='|' read -r cfg cmd; do
  for f in $(find . -name "$cfg" -not -path "*/node_modules/*" -not -path "./.git/*" 2>/dev/null); do
    n=$(grep -rlE "$cmd" package.json */package.json apps/*/package.json .github .husky scripts CLAUDE.md README.md 2>/dev/null | wc -l | tr -d ' ')
    [ "$n" = 0 ] && echo "도구 호출 0: $f (찾은 명령: $cmd)"
  done
done <<'MAP' > "$WORK/cat-15.txt"
eas.json|eas (build|submit|update)|eas-cli
codemagic.yaml|codemagic
netlify.toml|netlify (deploy|build)|netlify-cli
firebase.json|firebase (deploy|emulators)|firebase-tools
fly.toml|fly(ctl)? deploy
Dockerfile|docker (build|compose)|docker-compose
render.yaml|render\.com|render deploy
Procfile|heroku|foreman
MAP
```
⚠️ 도구 호출이 0 이어도 **곧 쓸 계획**일 수 있다 — 삭제가 아니라 🟡 선택지로 묻는다(git 이력에서 되살릴 수 있음을 함께 적는다). 그 도구의 **비밀 파일**(`credentials.json` 등)은 K0 라 묻지도 않는다 — 설정 파일만 다룬다.

**④-8 배포물 보존 정책 — `dist/` 는 «금지 구역»이 아니라 «정책 구역»이다(MUST · 2026-10-08 신설).**
배포 바이너리(`*.apk`·`*.aab`·`*.ipa`·펌웨어 이미지)는 재생성물이 아니지만 **무한 누적 대상도 아니다**(H1.6.4 v3.9). 출처는 파일이 아니라 **기록**(이력표·매니페스트)이 쥔다.
- ⓐ **기록부터 확인한다** — 이력표(`history.xlsx`·`CHANGELOG`·매니페스트)가 있는가, 각 파일이 거기 한 줄씩 있는가. **기록이 없는 파일은 정리 후보로 올리지 않는다**(출처가 파일뿐이다) — 대신 「기록 없음」을 finding 으로 낸다.
- ⓑ **현황을 표로 보인다** — 개수·총 용량·가장 옛것/새것·판 경계(앱·패키지 이름이 바뀐 지점)·「남에게 건넨 판」 표시 여부.
- ⓒ **정책을 사용자에게 묻는다(AskUserQuestion · 이 스킬이 혼자 정하지 않는다)** — 축은 넷이다: **개수**(최신 N개) · **기간**(최근 N일) · **전달 여부**(건넨 판은 유지) · **판 경계**(이름이 바뀌기 전 마지막 판 유지). 각 선택지에 **남는 개수와 줄어드는 용량**을 붙인다.
- ⓓ 고른 정책으로 후보를 뽑아 4) 승인표에 올린다. **이력표 줄은 지우지 않는다** — 파일이 없어져도 「그때 무엇을 냈나」는 남아야 한다. 필요하면 이력표에 「파일 정리됨(날짜)」 열을 더한다.
```bash
ls -lt dist/*/*.apk dist/*.apk 2>/dev/null | awk '{s+=$5; n++} END{printf "%d개 · %.1f GB\n", n, s/1024/1024/1024}'
```

**④-9 문서 자산 소비처 — 「코드가 안 부른다」로 면제한 뒤 «문서가 부르는가»를 반드시 본다(MUST · 2026-10-08 신설).**
④ 는 증빙 자산(설명서 그림·보고서 첨부·이식 대조 사진)을 «코드가 참조할 이유가 없다»며 뺀다. 그 면제에 **대체 검사가 없으면** 그 폴더는 어떤 검사도 거치지 않는다 — 2026-10-08 ExampleApp 실측: 설명서 그림 167장 중 **3장이 어느 설명서에도 안 실린 채** 두 번의 전수 점검을 통과했다(고르고 남은 컷이 함께 커밋됐다).
- 소비처는 **자산 종류마다 다르다**: 앱 자산=코드(조립식 포함 ④-2.5) · 설명서 그림=설명서 HTML/MD 의 `src`·`![]()` · 보고서 첨부=보고서 · 원본=굽는 스크립트 · 이식 대조=`PARITY.md`.
- 판정: 소비처 0 → 🟡 후보. 같은 장면의 다른 컷이 실려 있으면 그 사실을 함께 적는다(④-10 근사 중복).
```bash
# 설명서 그림 ↔ 설명서 문서 — 파일 이름으로 찾는다(상대경로 차이 흡수)
find docs/manual -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o -iname "*.webp" -o -iname "*.gif" \) | while IFS= read -r f; do
  b=$(basename "$f"); grep -rqlF "$b" docs --include="*.html" --include="*.md" 2>/dev/null || echo "어느 문서도 안 부름: $f"
done > "$WORK/cat-19.txt"
```

**④-10 미디어 무게·근사 중복 — 쓰이는 것도 가볍게(2026-10-08 신설).**
「안 쓰는 것을 지운다」만으로는 가벼워지지 않는다 — 쓰이는 미디어가 원본 해상도·무손실 형식 그대로면 그쪽이 더 무겁다(실측: 설명서 폴더 74MB · 캡처 2560×1600 JPG·1080×2424 PNG · 카드 배경 원본 장당 4MB).
- ⓐ **크기 상위 미디어**를 소비처별로 뽑는다(서빙본·문서 그림·원본은 기준이 다르다 — **원본(`assets/`)은 줄이지 않는다**, 파생본을 다시 굽는 근거일 뿐이다).
- ⓑ 기준 초과분에 **해상도 상한·형식 변환**(PNG→WebP/JPG · 화면 표시 크기의 2배 상한)을 제안하되, **시험 변환으로 실제 절감량을 재서** 보인다(추정치로 제안하지 않는다). 파생물을 만드는 스크립트가 있으면 **스크립트 설정을 고치는 것**이 근본이다(손으로 줄인 파일은 다음 굽기에서 되돌아온다).
- ⓒ **근사 중복** — 해시가 달라도 같은 장면(같은 크기 + 이름 계열이 같은 것, 예: `눈썹-1-area.png`↔`step-1-area.png`)은 나란히 보여 주고 어느 쪽이 실렸는지 적는다.

**④-7 화면 도달성 — 링크 없는 라우트(웹 프레임워크 프로젝트일 때).** 라우트 파일은 프레임워크가 읽으므로 import 검사에 안 걸린다. 주소마다 **그리로 가는 곳**(`href`·`router.push`·`redirect` · 템플릿 문자열의 경로)을 찾고, 0이면 **외부 진입을 먼저 확인**한 뒤에만 후보로 올린다 — 로그인 콜백(`redirectTo: …/auth/callback`), 서버가 여는 화면(PDF 렌더러 · 헤드리스 브라우저), **외부 콘솔에 등록한 주소**(스토어 계정 삭제·개인정보 URL), 의도가 적힌 옛 주소 리다이렉트. 2026-09-28 실측: 링크 0 화면 4개가 **전부 외부 진입**이었다 — 이 확인 없이 올리면 로그인이 깨진다.
```bash
# ⚠ 경로는 «첫 번째 /app/ 경계»에서 자른다 — `sed 's|^.*/app||'` 는 `/approvals` 안의 «app» 까지 먹어
#    `rovals` 로 잘랐다(2026-09-28 실기 검증 실측 · 쓰이는 화면을 링크 0 으로 오탐).
# ⚠️⚠️ **그런데 «첫» /app/ 도 틀린다 — 프로젝트 폴더 이름이 `app/` 인 저장소가 있다**
#    (2026-09-28 ExampleApp 실측 · Next 본체가 `app/` 안에 있어 경로가 `app/src/app/…`).
#    첫 경계로 자르니 `/src/app/schedule` 이 나와 **29건 «전량» 링크 0 오탐**이었다.
# ★ 그래서 자르는 자리를 짐작하지 않고 **라우트 루트를 먼저 찾는다** —
#   `page.tsx`·`layout.tsx` 를 품은 `app` 디렉터리가 그것이다(`src/app` 이 있으면 그쪽이 이긴다).
# ⚠️ 못 찾으면 **조용히 통과시키지 않는다** — 0건과 「검사 못 함」은 다르다.
ROOTS=$(find . -type d -name app -not -path "*/node_modules/*" -not -path "./.git/*" 2>/dev/null \
  | while read -r d; do [ -n "$(find "$d" -maxdepth 2 \( -name 'page.tsx' -o -name 'layout.tsx' \) 2>/dev/null)" ] && echo "$d"; done)
[ -z "$ROOTS" ] && echo "⚠️ 라우트 루트를 못 찾았다 — ⑯ 은 «검사 못 함»이다" >&2
for R in $ROOTS; do
find "$R" -name "page.tsx" -not -path "*/node_modules/*" | while IFS= read -r f; do
  d=$(dirname "$f"); [ "$d" = "$R" ] && continue                # 루트 화면(/)
  r="/${d#"$R"/}"; r=$(echo "$r" | sed -E 's|/\([^/]+\)||g; s|/\[[^/]+\].*||'); [ -z "$r" ] || [ "$r" = / ] && continue
  n=$(grep -rIlE "[\"'\`]${r}([\"'\`/?#]|\\$\\{)" --include="*.ts" --include="*.tsx" . 2>/dev/null | grep -v node_modules | grep -v -x -F "$f" | wc -l | tr -d ' ')
  [ "$n" = 0 ] && echo "링크 0(외부 진입 확인 필요): $r  ($f)"
done; done > "$WORK/cat-16.txt"
```

**⑰ 실행 — 스스로 폐기 선언된 파일.** **`백틱 파일명` 바로 뒤(12자 안)에** 「쓰지 않는다」류가 오고, 그 파일이 **아직 디스크에 있으면** 후보다.
⚠️ 「한 줄에 함께 있으면」으로 잡지 않는다 — 2026-09-28 실기 검증에서 그렇게 잡자 **3건 전부 오탐**이었다
   (「`DECISIONS.yaml`에 기록한다 … 이름을 쓰지 않는다」처럼 부정의 대상이 파일이 아닌 줄). 파일이 **주어**일 때만 센다.
   좁힌 뒤: 현재 저장소 오탐 0 · 삭제 전 `fgs-demo.mp4`(「`fgs-demo.mp4` 는 쓰지 않는다」) 검출.
```bash
RX='`[^` ]+\.[A-Za-z0-9]{2,5}`[^`.]{0,12}(쓰지 않는다|쓰지 않음|사용하지 않는다|대체됐다|대체되었다|제출에는 쓰지|deprecated|obsolete)'
grep -rnoE "$RX" --include="*.md" . 2>/dev/null | grep -v node_modules | while IFS= read -r l; do
  n=$(printf '%s' "$l" | grep -oE '`[^` ]+\.[A-Za-z0-9]{2,5}`' | head -1 | tr -d '`')
  p=$(find . -name "$(basename "$n")" -not -path "*/node_modules/*" -not -path "./.git/*" 2>/dev/null | head -1)
  [ -n "$p" ] && echo "폐기 선언된 파일이 남아 있음: $p  ← ${l%%:*}"
done | sort -u > "$WORK/cat-17.txt"
```
⚠️ **계기(2026-09-28 실측)** — 선언 문서는 `fgs-demo.mp4` 를 «쓰지 않는다» 라고 적어 두었는데, 같은 폴더 README 는 그것을 «제출용 원본» 으로 안내하고 있었다. **선언만 있고 파일이 남으면 모순이 굳는다.**
⚠️ 걸리면 그 문장을 연다 — 폐기 대상이 맞는지는 문장을 읽고 정하고, **같은 파일을 아직 안내하는 다른 문서**(README 등)를 함께 찾아 고친다.

**⑫ 실행 절차 — 과정 산출물 수명 판정.** docs/ 문서는 K3 기본 보호와 "참조 있음=보존" 규칙 때문에 잔재가 영구 생존한다 — 2026-08-14 실측: 완료된 plan·spec·감사보고·경쟁분석 11건이 두 차례 전수 스캔을 통과해 사용자 지적으로야 발견됐다. 원인 3가지를 그대로 뒤집어 판정한다:
1. **참조의 자격**: 코드·설정·CI·스킬이 소비하는 참조만 보존 근거다. **문서끼리의 상호 인용(출처 표기·계보 링크)은 보존 근거가 아니다** — 인용 순환은 잔재를 영구 생존시킨다.
2. **K1 비면제**: git 추적 문서도 ⑫ 검사 대상이다(추적=미분류 방지일 뿐).
3. **수명 판정**: plan(실행 계획서)·리뷰 diff·중간 감사보고·분석/설문 입력물은 **대상 작업 완료 + 결론이 정본(PRD·DESIGN_NOTES 등)에 흡수**되면 잔재다. 단 **미착수 트랙의 입력물**(대기 중인 기능의 스펙·비교분석)은 보류로 분류하고 소비 시점을 명기한다.
4. **H1.6 정본 폴더 안의 것은 ⑫ 대상이 아니다 — `docs/reports/`·`docs/manual/`(H1.6.1~2)에 더해 `docs/reference/`·`docs/assets/`(H1.6.6~7)·**`docs/app-clone/`(H1.6.11)**도 포함한다.** 검증·이슈·감사 보고서와 매뉴얼은 **읽는 시점이 작성 시점과 멀다** — 몇 달 뒤 장애 대응에서 찾는다. 이름에 `report`·`audit` 가 들어간다고 잔재로 잡으면 그때 없다. 잔재 판정은 그 **밖에 흩어진** 과정 산출물에만 적용하고, 정본 폴더 안의 것은 **위치·파일명 검사(S7)** 로만 다룬다. `reference/`·`assets/` 는 이름 패턴(`plan`·`audit`…)에 안 걸려 **우연히** 안전했을 뿐이므로 명시적으로 제외한다 — 받아온 원본과 이미지에는 「완료됐으니 수명이 끝났다」는 개념 자체가 없다(교체될 뿐이다).
5. **다만 «같은 주제의 옛 판»은 정본 폴더 안에서도 본다(v3.9 · H1.6.1).** 규칙 4 는 «이름에 report 가 있으니 잔재»라는 오판을 막는 것이지, 옛 판을 영구 보존하라는 뜻이 아니다. 이름에서 날짜·버전을 떼어 **주제별로 묶고**, 최신판이 아닌 것을 🟡 후보로 올린다(되짚기는 git 이력이 한다 — **git 밖 파일이면 적용하지 않는다**). 옛 판을 가리키는 문서가 있으면 함께 고친다. 2026-10-08 실측: `Signup_2026-09-30` 과 `Signup_2026-10-06` 이 HTML·PDF 두 벌씩 함께 남아 있었다.
   - **이미 보낸 메시지 원문·회신 초안도 옛 판이다.** `git ls-files | grep -iE 'send|발송|원문|inquiry|reply|답장|초안'` 으로 찾고, 대장·체크리스트에 «발송 완료»가 적혀 있으면 🟡 후보로 올린다(본문은 git 이력에 남는다). 보낼 글은 파일이 아니라 채팅에 내는 것이 기본이다. 2026-12-30 Web_Example 실측: 10/14 에 보낸 Apple 회신 원문과 일본 측 발송 원문이 «갈아 끼우는 파일»로 남아 있었고, 지우자 다른 문서 두 곳이 없는 파일을 가리켰다 — **지운 이름으로 `grep -rn` 해 가리키는 곳을 같은 실행에서 고친다.**
   - **프로젝트 밖 사본도 찾는다.** 대장·보고서처럼 밖으로 보내는 문서는 다운로드·데스크톱에 옛 판이 남는다 → `mdfind -name '<주제어>'` 로 찾아 최신판이 아닌 것을 🟡(휴지통으로 · 다른 프로젝트 폴더의 같은 이름 파일은 제외). 찾은 것이 없으면 «밖 사본 0»을 보고에 적는다(«안 봤음»과 구분).
6. **git 제외 폴더도 판정한다** — 「git 에 안 올린다」는 «필요하다»가 아니다. 다만 사용자 소유 자료(마케팅·녹음·실사진)이므로 **항상 선택지로만** 묻는다(실측: `docs/marketing/` 343MB 를 «정책상 제외»로 보지 않고 넘겼다).
```bash
find docs \( -ipath "*plan*" -o -ipath "*spec*" -o -ipath "*audit*" -o -ipath "*archive*" \
  -o -iname "*분석*" -o -iname "*설문*" -o -iname "*survey*" -o -iname "*report*" -o -iname "*비교*" \) \
  -type f -print > "$WORK/cat-12.txt"   # 이름은 입구일 뿐 — 각 파일을 열어 위 3규칙으로 판정한다
```
잔재 판정 시에도 삭제 전 **가치 정보 승계**(다른 곳에 없는 잔여 이슈·결정만 정본 문서로 이관)를 기본 제안으로 한다 — ⑥b 세션 작업 흔적과 같은 패턴.
**⑦⑧⑨⑩⑪ 실행 명령**:
```bash
find . -path "./.git" -prune -o -type d -empty -print          > "$WORK/cat-7a.txt"
find . -path "./.git" -prune -o -type l ! -exec test -e {} \; -print > "$WORK/cat-7b.txt"
find . -path "./.git" -prune -o -type f -mtime +180 -print | sort > "$WORK/cat-8-raw.txt"  # → ④와 교집합만 후보
du -ah . 2>/dev/null | sort -rh | head -20                     > "$WORK/cat-9.txt"
find . -path "./.git" -prune -o -type f \( -name "*.zip" -o -name "*.tar.gz" -o -name "*_final*" \
  -o -name "*_v[0-9]*" -o -name "*-복사본*" -o -name "*_old*" -o -name "*_backup*" \
  # ⚠ 낱말 `copy` 를 넣지 않는다 — `hazard_copy_alias.sql`·`governance-copy-fresh.test.mjs` 처럼 «사본 기능»을
  #   뜻하는 정상 이름이 잡힌다(2026-11-01 실측 · 3건 전부 오탐). 사본 표시는 `* copy.*`·`* 2.*` 처럼 «공백 뒤» 꼬리다.
  -o -name "*.dmg" -o -name "*.iso" -o -name "*.pkg" -o -name "*.msi" -o -name "*.exe" \
  -o -name "Screenshot *" -o -name "스크린샷 *" \) -print       > "$WORK/cat-10.txt"
find . -path "./.git" -prune -o -type f \( -name "-*" -o -size 0 \) \
  ! -name ".gitkeep" ! -name "__init__.py" ! -name "py.typed" -print > "$WORK/cat-11.txt"
# 역할이 끝난 자리표 — 같은 폴더에 다른 추적 파일이 있는 .gitkeep
git ls-files | grep -E '(^|/)\.gitkeep$' | while IFS= read -r k; do
  d=$(dirname "$k"); n=$(git ls-files -- "$d" | grep -v -x -F "$k" | wc -l | tr -d ' ')
  [ "$n" -gt 0 ] && echo "./$k  (같은 폴더 추적 파일 $n)"
done >> "$WORK/cat-11.txt"
```



## ④-11 보존 등급 — «쓰는 곳»은 살아 있는 뿌리에 닿아야 한다 (2.5 에서 적용 · MUST)

> 2026-11-30 App_Example 실측 — 616건을 「쓰는 곳 있음」으로 보존했다. 그 안의 테스터 안내서
> 묶음(html 2 · pdf 2 · 그림 16장 · 5MB)은 **서로만 부르고** 어디에도 닿지 않았다. 사용자가
> 「정말 모두 필요한가」를 두 번 되물어서야 드러났다. «부르는 파일이 있다»는 근거가 아니다.

**뿌리는 다섯뿐이다.** 보존 근거는 이 중 어디에 닿는지를 적는다.

| 뿌리 | 무엇으로 확인하나 |
| :--- | :--- |
| 빌드 | 빌드 설정의 소스 묶음(Gradle sourceSet · `project.yml` · 번들러 진입점)에 들거나 거기서 import·자원 참조된다 |
| 검사 | pre-commit · CI · 테스트가 읽는다(`.git/hooks` · 워크플로 · 테스트 코드) |
| 배포 | 스토어·콘솔에 지금 올라가 있거나 다음 출시에 올린다(체크리스트·출시 스크립트가 가리킨다) |
| 공개 주소 | 앱·스토어·문서가 여는 URL 이 **이 파일에서** 나간다 — URL 을 실제로 찾아 호스트를 본다(다른 저장소가 서빙하면 여기 파일은 원본 사본이다) |
| 현역 절차 | 프로젝트 `CLAUDE.md` 의 명령 · 현역 스킬 · 훅이 실행하거나 읽는다 |

**닿기는 끝까지 따라간다.** A 를 B 가 부르면 A 의 등급은 **B 의 등급을 넘지 못한다.** B 가 뿌리에 닿지
않으면 A·B 는 한 묶음으로 「선택」이다. **이력·주석의 «언급»은 닿은 것이 아니다** — `CHANGELOG` ·
커밋 번호 인용 · 「근거: …」 주석 · 끝난 계획서가 부르는 것은 세지 않는다.

**등급 넷.** `keep*.txt` 넷째 칸에 적는다(`<경로>\t<사유코드>\t<근거>\t<등급>`).

| 등급 | 뜻 | 근거 칸에 적는 것 |
| :--- | :--- | :--- |
| 필수 | 뿌리에 닿는다. 지우면 빌드·검사·배포·주소·절차 중 하나가 깨진다 | **무엇이 깨지는가** |
| 기록 | 동작과 무관하지만 다시 만들 수 없는 근거다(감사·사용권·심사 회신·결정) | **지우면 무엇을 잃는가** |
| 선택 | 뿌리에 닿지 않는다. 남길 이유는 사용자 의도뿐이다 | 무엇이 부르는지(없으면 「없음」) |
| 모름 | 확인하지 못했다 | 왜 확인 못 했는가 |

- **선택·모름은 보존이 아니다.** 4) 승인표에 「남긴다 / 뺀다」 선택지로 올리고 답을 `decided.txt` 에 적는다.
  내가 「남겨도 해 없다」로 정하지 않는다 — 그것이 「정말 필요한가」를 되묻게 만든다.
- 「기록」을 남발하지 않는다 — **생성 스크립트·도구로 다시 만들 수 있으면 기록이 아니라 선택**이다(손으로 쓴 원본은 git 이력에 있어도 기록이다 — 이력은 읽는 자리가 아니다).
- **생성기는 산출물이 살아 있으면 필수다** — 부르는 곳이 없어도, 그것이 만든 파일을 빌드·검사가 읽고 있으면 「지우면 다시 만들 방법이 없다」가 근거다.
- 근거를 «단언»하지 않는다. 「앱이 주소를 든다」고 적으려면 그 URL 을 실제로 찾아 적는다
  (같은 실행에서 확인 없이 적었다가 틀렸다 — 앱이 여는 주소는 다른 저장소였다).

```bash
# 게이트 — 파이프 뒤에서 읽지 않는다(`| tail` 을 붙이면 tail 의 0 을 읽는다 · 같은 실행에서 실패를 통과로 읽었다)
python3 ${CLAUDE_SKILL_DIR}/shared/tools/optimize_space_trace.py need "$WORK"; echo "need=$?"     # 0 통과 · 1 실패 · 3 검사 못 함
```
