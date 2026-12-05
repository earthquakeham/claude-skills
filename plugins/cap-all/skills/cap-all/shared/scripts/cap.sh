#!/usr/bin/env bash
# cap.sh — 붙어 있는 안드로이드 기기 화면을 찍어 temporary/shots/ 에 떨군다.
#
# 왜 스크립트인가 — /cap-mob·/cap-pad·/cap-all 셋이 하는 일이 같다.
# 「같은 모양이 두 번째로 나오면 부품이다」(App_Example 구현 규율 4).
# 커맨드 셋은 대상만 바꿔 이 파일을 부른다. 고칠 곳은 여기 하나다.
#
# 사용: cap.sh <phone|tablet|all> [파일이름꼬리표]
#
# 판정·규칙 (2026-08-23 사용자 확정)
#  · 기기 구분 — ro.build.characteristics 의 phone/tablet. 실측으로 확인했다
#    (TB373FU=tablet · SM-A165N=phone). 모델명 대조표를 두지 않는 이유다.
#  · 화면 꺼짐 — 깨우고 찍는다. 찍으려는 게 화면인데 꺼져 있으면 검은 사진만 남는다.
#    잠금이 걸려 있으면 잠금화면이 찍히고, 그 사실을 보고한다(암호를 풀지 않는다).
#  · 파일명 — 시각을 붙여 쌓는다. 고치기 전/후를 나란히 볼 수 있다.
#  · 자리 — <저장소루트>/temporary/shots/. 통째로 비워도 안전한 한 자리(D-053).

set -o pipefail   # -u 는 쓰지 않는다 — macOS 기본 bash 3.2 에서 빈 배열 전개가 터진다

WANT="${1:-all}"
TAG="${2:-}"

# ── adb 찾기 ────────────────────────────────────────────────────────────
ADB="$(command -v adb 2>/dev/null || true)"
for p in "$HOME/Library/Android/sdk/platform-tools/adb" \
         "$HOME/Android/Sdk/platform-tools/adb" \
         /opt/homebrew/bin/adb /usr/local/bin/adb; do
  [ -n "$ADB" ] && break
  [ -x "$p" ] && ADB="$p"
done
if [ -z "$ADB" ]; then
  echo "✗ adb 를 찾지 못했다. Android SDK platform-tools 를 설치하거나 PATH 에 넣는다."
  exit 1
fi

# ── 떨굴 자리 ───────────────────────────────────────────────────────────
# ⚠️ git root 만 믿으면 안 된다 — 다른 저장소로 cd 한 채 부르면 그쪽에 떨어진다
#    (2026-08-23 실측: dotfiles 로 옮겨 부르자 ~/dotfiles/temporary/shots 에 쌓였다).
#    Claude Code 가 넘겨주는 CLAUDE_PROJECT_DIR 이 있으면 그것이 정답이다.
if [ -n "${CLAUDE_PROJECT_DIR:-}" ] && [ -d "$CLAUDE_PROJECT_DIR" ]; then
  ROOT="$CLAUDE_PROJECT_DIR"
else
  ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
fi
OUT="$ROOT/temporary/shots"
mkdir -p "$OUT"
# temporary/ 가 git 무시 목록에 없으면 넣는다 — 캡처가 「커밋할 변경」으로 쌓이지 않게(2026-10-29)
[ -x "$(dirname "$0")/../tools/ensure_temporary_ignored.sh" ] && bash "$(dirname "$0")/../tools/ensure_temporary_ignored.sh" "$ROOT" || true

STAMP="$(date +%Y%m%d-%H%M%S)"

# ── 붙어 있는 기기 ──────────────────────────────────────────────────────
# bash 3.2(macOS 기본)에는 mapfile 이 없다 — while-read 로 담는다.
SERIALS=()
while IFS= read -r line; do
  [ -n "$line" ] && SERIALS+=("$line")
done < <("$ADB" devices | awk 'NR>1 && $2=="device" {print $1}')
if [ "${#SERIALS[@]}" -eq 0 ]; then
  echo "✗ 붙어 있는 기기가 없다. USB 를 꽂거나 'adb connect <ip>:<port>' 로 무선 연결한다."
  exit 1
fi

shot_count=0
skipped=0
SEEN=""   # 이미 찍은 모델 — 같은 기기가 두 경로로 잡히는 것을 막는다

for S in "${SERIALS[@]}"; do
  CHAR="$("$ADB" -s "$S" shell getprop ro.build.characteristics 2>/dev/null | tr -d '\r')"
  MODEL="$("$ADB" -s "$S" shell getprop ro.product.model 2>/dev/null | tr -d '\r' | tr ' /' '__')"

  case "$CHAR" in
    *tablet*) KIND=tablet; SHORT=pad ;;
    *)        KIND=phone;  SHORT=mob ;;   # phone 이 기본 — 태블릿만 스스로를 밝힌다
  esac

  if [ "$WANT" != "all" ] && [ "$WANT" != "$KIND" ]; then
    continue
  fi

  # ── 같은 기기를 두 번 찍지 않는다 ─────────────────────────────────────
  #  ⚠️ 2026-08-24 실측 — mDNS 자동 등록(`adb-<serial>._adb-tls-connect._tcp`)과
  #     손으로 건 `adb connect <ip>:<port>` 가 **같은 폰을 두 항목으로** 올렸다.
  #     그대로 두면 같은 화면을 두 번 찍고, 파일명이 같아 **한 장이 다른 한 장을 덮는다** —
  #     「2장 찍었다」고 말해 놓고 파일은 하나뿐인 상태가 된다.
  #  ★ 모델명으로 가른다. 같은 모델 두 대를 함께 쓰는 일은 이 프로젝트에 없다
  #    (폰 하나 · 패드 하나). 그런 날이 오면 여기를 시리얼로 바꾼다.
  case " $SEEN " in
    *" $MODEL "*)
      echo "· ${KIND} ${MODEL} — 같은 기기가 두 번 잡혀 있다(건너뜀). 'adb disconnect <ip>:<port>' 로 정리하면 깔끔하다"
      continue ;;
  esac
  SEEN="$SEEN $MODEL"

  # ── 화면이 자고 있으면 깨운다 ────────────────────────────────────────
  WAKE="$("$ADB" -s "$S" shell dumpsys power 2>/dev/null | grep -m1 -o 'mWakefulness=[A-Za-z]*' | cut -d= -f2 | tr -d '\r')"
  WOKE=""
  if [ -n "$WAKE" ] && [ "$WAKE" != "Awake" ]; then
    "$ADB" -s "$S" shell input keyevent KEYCODE_WAKEUP >/dev/null 2>&1
    WOKE=" (깨웠다)"
    for _ in 1 2 3 4 5 6; do
      sleep 0.3
      NOW="$("$ADB" -s "$S" shell dumpsys power 2>/dev/null | grep -m1 -o 'mWakefulness=[A-Za-z]*' | cut -d= -f2 | tr -d '\r')"
      [ "$NOW" = "Awake" ] && break
    done
  fi

  # ── 잠금화면이면 그 사실을 알린다 (암호는 풀지 않는다) ───────────────
  LOCKED=""
  if "$ADB" -s "$S" shell dumpsys window 2>/dev/null | grep -qE 'mDreamingLockscreen=true|isStatusBarKeyguard=true'; then
    LOCKED=" ⚠️ 잠금화면 — 앱이 아니라 잠금화면이 찍혔다. 기기를 풀고 다시 찍는다."
  fi

  NAME="cap-${SHORT}-${MODEL}${TAG:+-$TAG}-${STAMP}.png"
  DEST="$OUT/$NAME"

  if "$ADB" -s "$S" exec-out screencap -p > "$DEST" 2>/dev/null && [ -s "$DEST" ]; then
    SIZE="$("$ADB" -s "$S" shell wm size 2>/dev/null | tail -1 | awk '{print $NF}' | tr -d '\r')"
    echo "✓ ${KIND} ${MODEL} ${SIZE}${WOKE} → temporary/shots/${NAME}${LOCKED}"
    shot_count=$((shot_count+1))
  else
    rm -f "$DEST"
    echo "✗ ${KIND} ${MODEL} — 촬영 실패 (기기 화면 잠김·권한·연결 확인)"
    skipped=$((skipped+1))
  fi
done

if [ "$shot_count" -eq 0 ]; then
  case "$WANT" in
    phone)  echo "✗ 폰이 붙어 있지 않다. 붙은 기기: $("$ADB" devices | awk 'NR>1 && $2=="device"' | wc -l | tr -d ' ')대" ;;
    tablet) echo "✗ 태블릿이 붙어 있지 않다. 붙은 기기: $("$ADB" devices | awk 'NR>1 && $2=="device"' | wc -l | tr -d ' ')대" ;;
    *)      echo "✗ 한 장도 찍지 못했다." ;;
  esac
  exit 1
fi

echo ""
echo "총 ${shot_count}장 — $OUT"
