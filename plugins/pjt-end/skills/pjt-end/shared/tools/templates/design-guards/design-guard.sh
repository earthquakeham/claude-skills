#!/usr/bin/env bash
# =============================================================================
# design-guard — 디자인 강제 가드(래칫) · 이식용 템플릿
#
# 출처: Web_Example `frontend/scripts/design-guard.sh` (2026-05~08 실전 운용본)에서
#       프로젝트 고유값을 design-guard.conf 로 뽑아낸 것. 판정 로직은 원본과 같다.
#
# 목적: 토큰·공용 컴포넌트를 두고도 새 임의값/생요소가 새어드는 "드리프트"를 차단한다.
#   레거시에 위반이 이미 쌓여 있어 곧바로 "0"을 강제할 수 없으므로,
#   **현재 수를 기준선으로 잡고 "늘어나면 실패"(ratchet)** — 새 드리프트만 막고 빚은 점진 상환.
#   개선돼서 수가 줄면 기준선을 자동 하향(다시 못 늘게).
#
# 검사 10종:
#   ARB      : Tailwind 임의값 *-[...] (text-[..]·tracking-[..]·bg-[#..]) — 토큰 유틸로 대체
#   HEX      : .tsx 내 생 hex(#rrggbb) — 색은 토큰만
#   RAWBTN   : 공용 밖 생 <button> (파일 수)
#   RAWINPUT : 공용 밖 생 <input>/<select> (파일 수)
#   RAWTABLE : 공용 밖 생 <table> (파일 수)
#   RAWHERO  : 표준 머리 부품을 하나도 안 쓰는 page 파일 수
#   BPGRID   : 뷰포트 브레이크포인트 열 그리드(md:grid-cols-*) — 열 최소폭 그리드로 대체
#   I18NHARD : JSX 안 한글 문자열 리터럴 = i18n 우회 (다국어 프로젝트만)
#   IMGNOLAZY: 정적 경로 img 중 loading/srcset 미지정
#   MOTIONARB: 모션 시간/이징 임의값
#
# 사용:  bash scripts/design-guard.sh            # 검사(늘면 exit 1)
#        bash scripts/design-guard.sh --update    # 기준선을 현재값으로 강제 갱신(대량 정리 후)
# 연결:  package.json 의 `prebuild` 와 CI 워크플로 양쪽에 문다.
#        ⚠ 로컬 `npm config get ignore-scripts` 가 true 면 prebuild 가 **실행되지 않는다**.
#          그래서 CI 연결이 필수다 — 로컬 빌드 통과는 가드 통과를 뜻하지 않는다.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONF="$(dirname "${BASH_SOURCE[0]}")/design-guard.conf"

# 기본값 — conf 가 없어도 Next.js 표준 구조면 그대로 돈다.
SRC_DIR="src"; PRIMITIVE_PATHS="components/ui/"; TABLE_ALLOW="components/ui/"
HERO_COMPONENTS="PageHero|HeroSection|PageHeader"; HERO_ROOT="app"; HERO_FILE="page.tsx"
I18N_ENABLED=1; I18N_SKIP="/admin/"
# shellcheck source=/dev/null
[[ -f "$CONF" ]] && source "$CONF"

# SRC_DIR 은 보통 ROOT 기준 상대경로지만, 절대경로도 그대로 받는다
# (모노레포에서 가드 스크립트와 소스가 다른 패키지에 있는 경우).
case "$SRC_DIR" in
  /*) SRC="$SRC_DIR" ;;
  *)  SRC="$ROOT/$SRC_DIR" ;;
esac
BASE="$ROOT/scripts/design-guard-baseline.txt"

if [[ ! -d "$SRC" ]]; then
  echo "✗ design-guard: 소스 경로가 없다 — $SRC (design-guard.conf 의 SRC_DIR 확인)"; exit 1
fi

# 파이프 중간 grep 이 0매치(비0 종료)여도 set -e/pipefail 로 스크립트가 죽지 않게 `|| true` 로 흡수.
cur_ARB=$( { grep -rhoE "\b[a-z-]+\-\[[^]]+\]" "$SRC" --include=*.tsx 2>/dev/null || true; } | wc -l | tr -d ' ')
cur_HEX=$( { grep -rhoE "#[0-9a-fA-F]{6}\b" "$SRC" --include=*.tsx 2>/dev/null || true; } | wc -l | tr -d ' ')
cur_RAWBTN=$( { grep -rlE "<button" "$SRC" --include=*.tsx 2>/dev/null || true; } | { grep -vE "$PRIMITIVE_PATHS" || true; } | wc -l | tr -d ' ')
cur_RAWINPUT=$( { grep -rlE "<input|<select" "$SRC" --include=*.tsx 2>/dev/null || true; } | { grep -vE "$PRIMITIVE_PATHS" || true; } | wc -l | tr -d ' ')
cur_RAWTABLE=$( { grep -rlE "<table" "$SRC" --include=*.tsx 2>/dev/null || true; } | { grep -vE "$TABLE_ALLOW" || true; } | wc -l | tr -d ' ')
cur_RAWHERO=$( { grep -rLE "$HERO_COMPONENTS" "$SRC/$HERO_ROOT" --include="$HERO_FILE" 2>/dev/null || true; } | wc -l | tr -d ' ')
# BPGRID — 뷰포트 브레이크포인트로 열 수를 바꾸는 그리드. 화면마다 접힘 지점이 제각각이 되는
#   반응형 정합 드리프트의 본체다. 열 최소폭으로 접힘을 정하는 공용 그리드로 옮기면 한 곳에서 정해진다.
#   (고정폭 w-[..] 는 이미 ARB 가 세므로 중복 계상하지 않는다.)
cur_BPGRID=$( { grep -rhoE "(sm|md|lg|xl|2xl):grid-cols-[0-9]+" "$SRC" --include=*.tsx 2>/dev/null || true; } | wc -l | tr -d ' ')

# I18NHARD — JSX 안 한글 문자열 리터럴.
#
# ⚠ **grep 을 쓰지 않는다 — 한글 문자 범위가 로케일에 따라 다르게 해석되기 때문이다.**
#   Web_Example 2026-08-16 실측: 같은 소스에서 `LC_ALL=en_US.UTF-8` 은 0, `LC_ALL=C` 는 35.
#   빌드 컨테이너는 보통 C 로케일이라 한글 범위가 바이트로 해석돼 엉뚱한 줄이 잡혔고,
#   **로컬에서 통과한 커밋이 배포에서 빌드를 막았다**(그 사이 배포 3회 실패).
#   가드가 환경마다 다른 답을 내면 로컬 통과가 아무것도 보장하지 못한다.
#   node 정규식은 유니코드를 로케일과 무관하게 처리하고, 프런트엔드를 빌드하는 곳에는
#   node 가 반드시 있으므로 의존성도 늘지 않는다.
if [[ "$I18N_ENABLED" == "1" ]]; then
cur_I18NHARD=$(node -e '
const { readdirSync, statSync, readFileSync } = require("fs");
const { join } = require("path");
const root = process.argv[1];
const skip = (process.argv[2] || "").split("|").filter(Boolean);
const RE = />[^<>{}]*[가-힣][^<>{}]*</;
const COMMENT = /^\s*(\/\/|\/\*|\*)/;
let n = 0;
(function walk(dir) {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) { walk(full); continue; }
    if (!full.endsWith(".tsx")) continue;
    if (skip.some((s) => full.includes(s))) continue;
    for (const line of readFileSync(full, "utf8").split("\n")) {
      if (COMMENT.test(line)) continue;
      if (RE.test(line)) n++;
    }
  }
})(root);
console.log(n);
' "$SRC" "$I18N_SKIP")
else
  cur_I18NHARD=0
fi

# IMGNOLAZY — **정적 경로** img 중 loading/srcset 미지정.
#   동적 src(blob:·data: 미리보기)는 대상이 아니다 — 원본 프로젝트에서 29건을 전부 위반으로
#   계상했다가 실제 대상이 0건임을 뒤늦게 확인했다(측정 규율: 분모를 먼저 좁힌다).
cur_IMGNOLAZY=$( { grep -rhE "<img[^>]*src=\"[/.]" "$SRC" --include=*.tsx 2>/dev/null || true; } \
  | { grep -vE "loading=|srcset=" || true; } | wc -l | tr -d ' ')
cur_MOTIONARB=$( { grep -rhoE "(duration|ease|delay)-\[[^]]+\]" "$SRC" --include=*.tsx 2>/dev/null || true; } | wc -l | tr -d ' ')

write_baseline() {
  mkdir -p "$(dirname "$BASE")"
  printf "ARB=%s\nHEX=%s\nRAWBTN=%s\nRAWINPUT=%s\nRAWTABLE=%s\nRAWHERO=%s\nBPGRID=%s\nI18NHARD=%s\nIMGNOLAZY=%s\nMOTIONARB=%s\n" \
    "$cur_ARB" "$cur_HEX" "$cur_RAWBTN" "$cur_RAWINPUT" "$cur_RAWTABLE" "$cur_RAWHERO" "$cur_BPGRID" "$cur_I18NHARD" "$cur_IMGNOLAZY" "$cur_MOTIONARB" > "$BASE"
}

# 최초 도입: 기준선 생성 후 통과
if [[ ! -f "$BASE" ]]; then
  write_baseline
  echo "▸ design-guard 기준선 생성: ARB=$cur_ARB HEX=$cur_HEX RAWBTN=$cur_RAWBTN RAWINPUT=$cur_RAWINPUT"
  exit 0
fi

# 대량 정리 후 강제 갱신
if [[ "${1:-}" == "--update" ]]; then
  write_baseline
  echo "▸ design-guard 기준선 강제 갱신: ARB=$cur_ARB HEX=$cur_HEX RAWBTN=$cur_RAWBTN RAWINPUT=$cur_RAWINPUT"
  exit 0
fi

# 기준선 로드(b_* 로 받음 — 현재값과 충돌 방지).
# 미존재 키는 현재값으로 grandfather(신규 범주 도입 시 기존 위반을 즉시 실패시키지 않음).
b_ARB=$cur_ARB; b_HEX=$cur_HEX; b_RAWBTN=$cur_RAWBTN; b_RAWINPUT=$cur_RAWINPUT; b_RAWTABLE=$cur_RAWTABLE
b_RAWHERO=$cur_RAWHERO; b_BPGRID=$cur_BPGRID; b_I18NHARD=$cur_I18NHARD; b_IMGNOLAZY=$cur_IMGNOLAZY; b_MOTIONARB=$cur_MOTIONARB
while IFS='=' read -r k v; do
  case "$k" in
    ARB) b_ARB=$v ;; HEX) b_HEX=$v ;; RAWBTN) b_RAWBTN=$v ;; RAWINPUT) b_RAWINPUT=$v ;; RAWTABLE) b_RAWTABLE=$v ;;
    RAWHERO) b_RAWHERO=$v ;; BPGRID) b_BPGRID=$v ;;
    I18NHARD) b_I18NHARD=$v ;; IMGNOLAZY) b_IMGNOLAZY=$v ;; MOTIONARB) b_MOTIONARB=$v ;;
  esac
done < "$BASE"

echo "▸ design-guard (드리프트 래칫)"
fail=0; improved=0
# set -e 하에서 (( ... ))는 결과가 0이면 종료코드 1을 내 스크립트를 죽인다.
# → 산술 비교는 [[ ... ]] 정수 비교로, 플래그는 문자열 대입으로 처리한다.
check() { # 이름 현재 기준
  local name=$1 cur=$2 base=$3
  if [[ "$cur" -gt "$base" ]]; then
    echo "  ✗ $name: $base → $cur  (+$((cur-base)) — 토큰/공용 컴포넌트를 쓰세요)"; fail=1
  elif [[ "$cur" -lt "$base" ]]; then
    echo "  ↓ $name: $base → $cur  (개선 — 기준선 자동 하향)"; improved=1
  else
    echo "  ✓ $name: $cur (유지)"
  fi
}
check ARB       "$cur_ARB"       "$b_ARB"
check HEX       "$cur_HEX"       "$b_HEX"
check RAWBTN    "$cur_RAWBTN"    "$b_RAWBTN"
check RAWINPUT  "$cur_RAWINPUT"  "$b_RAWINPUT"
check RAWTABLE  "$cur_RAWTABLE"  "$b_RAWTABLE"
check RAWHERO   "$cur_RAWHERO"   "$b_RAWHERO"
check BPGRID    "$cur_BPGRID"    "$b_BPGRID"
check I18NHARD  "$cur_I18NHARD"  "$b_I18NHARD"
check IMGNOLAZY "$cur_IMGNOLAZY" "$b_IMGNOLAZY"
check MOTIONARB "$cur_MOTIONARB" "$b_MOTIONARB"

if [[ "$fail" == "1" ]]; then
  echo "✗ 디자인 드리프트 증가 — 빌드 차단. 위 항목을 토큰(@theme)·components/ui 로 처리하세요."
  echo "  (정당한 1회성이면 해당 줄을 정리하거나, 대량 정리 후 --update 로 기준선 갱신)"
  exit 1
fi

if [[ "$improved" == "1" ]]; then
  write_baseline
  echo "▸ 기준선을 현재(개선)값으로 하향 저장했습니다 — 커밋에 포함하세요."
fi
echo "✓ design-guard 통과(드리프트 없음)."
