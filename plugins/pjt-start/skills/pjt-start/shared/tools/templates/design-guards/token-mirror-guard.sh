#!/usr/bin/env bash
# =============================================================================
# token-mirror-guard — TS 토큰 미러가 CSS 정본과 어긋나지 않는지 검사 · 이식용 템플릿
#
# 출처: Web_Example `frontend/scripts/token-mirror-guard.sh` (2026-08-10 도입).
#
# 배경(왜 필요한가): 캔버스·SVG·OG 이미지 생성기는 CSS 변수를 못 읽어 색을 **문자열**로
#   받아야 한다. 그래서 코드 곳곳에 hex 가 손으로 적히고, 원본 프로젝트 실측에서
#   `ctx.strokeStyle = "#a78bfa"; // brand-purple-light` 처럼 **토큰과 다른 값이
#   브랜드 색이라고 믿긴 채** 17회 쓰이고 있었다(실제 토큰은 #5d3f8c).
#   CSS 로 칠한 보라와 캔버스로 그린 보라가 서로 달랐고, 아무도 몰랐다.
#
# 그래서: 값을 TS 미러 한 파일에 모으고, 그 파일의 모든 hex 가 CSS 정본에
#   **실재하는지** 여기서 강제한다. 미러가 정본에서 떨어져 나가는 순간 실패한다.
#   (같은 이름인지까지는 보지 않는다 — 값이 정본에 있으면 통과. 이름 대조는 과잉이다.)
#
# 설정: design-guard.conf 의 TOKEN_CSS / TOKEN_MIRROR
# 사용: bash scripts/token-mirror-guard.sh
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONF="$(dirname "${BASH_SOURCE[0]}")/design-guard.conf"

TOKEN_MIRROR="src/lib/design-tokens.ts"
TOKEN_CSS="src/styles/tokens.css"
# shellcheck source=/dev/null
[[ -f "$CONF" ]] && source "$CONF"

MIRROR="$ROOT/$TOKEN_MIRROR"
CSS="$ROOT/$TOKEN_CSS"

# 미러가 없는 단계(캔버스·OG 를 아직 안 쓰는 프로젝트)에서는 조용히 통과한다 —
# 없는 것을 실패로 만들면 도입 초기에 가드를 꺼 버리게 된다.
[ -f "$MIRROR" ] || { echo "▸ token-mirror-guard 건너뜀 — 미러 없음($TOKEN_MIRROR)"; exit 0; }
[ -f "$CSS" ] || { echo "✗ 토큰 정본을 찾지 못했다: $CSS (design-guard.conf 의 TOKEN_CSS 확인)"; exit 1; }

echo "▸ token-mirror-guard (TS 미러 ↔ CSS 정본)"

# 미러에서 hex 를 뽑되 주석 줄은 제외한다(설명문 속 색은 값이 아니다).
hexes="$(grep -vE '^\s*(\*|//)' "$MIRROR" | grep -oiE '#[0-9a-f]{6}' | tr 'A-F' 'a-f' | sort -u)"

fail=0
for h in $hexes; do
  if grep -qi -- "$h" "$CSS"; then
    echo "  ✓ ${h}"
  else
    echo "  ✗ ${h} — $TOKEN_CSS 에 없다. CSS 를 먼저 고치거나 미러 값을 정정하라."
    fail=1
  fi
done

if [ "$fail" = "1" ]; then
  echo "✗ 미러가 정본에서 벗어났다 — 캔버스·OG 색이 사이트와 달라진다."
  exit 1
fi
echo "✓ token-mirror-guard 통과(미러 전 값이 정본에 실재)."
