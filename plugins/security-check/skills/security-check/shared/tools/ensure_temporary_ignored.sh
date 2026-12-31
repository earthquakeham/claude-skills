#!/usr/bin/env bash
# ensure_temporary_ignored.sh — 저장소의 temporary/ 가 git 에서 무시되는지 확인하고, 아니면 등재한다.
#
# 쓰는 곳: temporary/ 에 파일을 쓰는 스킬·스크립트가 «쓰기 전에» 부른다(cap.sh · pjt-start ·
#          make-video-2d 등). 점검 스킬(optimize-space · pjt-end)은 --check 로 부른다.
#
# 왜 있나 — 규칙(「temporary/ 는 .gitignore 등재 필수」 · R_Project_Structure H2.3.4)은 있었는데
#   만드는 쪽이 확인하지 않아 빠졌다. 2026-10-29 실측: <작업 폴더>/temporary/ 에 작업 임시물 133개
#   (141MB)가 쌓였고 VS Code 가 전부 「커밋할 변경」으로 셌다. 임시 인증 토큰이 섞이는 자리라
#   (2026-08-23 실측 · /gitignore) 빠지면 커밋에 딸려 들어간다.
#
# 쓰는 법:  ensure_temporary_ignored.sh [경로] [--check]
#   경로    저장소 안 아무 곳(기본: CLAUDE_PROJECT_DIR, 없으면 현재 폴더)
#   --check 고치지 않고 판정만 한다
#
# 종료코드: 0 무시됨(이미 · 또는 방금 등재) · 1 무시 안 됨(--check) · 3 git 저장소 아님(검사 못 함)
#
# 등재 형식은 `temporary/*` + `!temporary/README.md` 다 — `temporary/` 로 적으면 안쪽 예외가
# 먹지 않아 폴더 안내 파일까지 사라진다(/gitignore 2026-08-23 실측).

set -u
CHECK=0
DIR=""
for a in "$@"; do
  case "$a" in
    --check) CHECK=1 ;;
    *) DIR="$a" ;;
  esac
done
[ -z "$DIR" ] && DIR="${CLAUDE_PROJECT_DIR:-$PWD}"

ROOT="$(git -C "$DIR" rev-parse --show-toplevel 2>/dev/null)" || {
  echo "· temporary 무시 검사: git 저장소가 아니다($DIR) — 검사 못 함"
  exit 3
}

# --no-index: 이미 추적 중인 파일이 있어도 «규칙»이 거르는지를 본다
if git -C "$ROOT" check-ignore -q --no-index "temporary/__probe__"; then
  exit 0
fi

if [ "$CHECK" = 1 ]; then
  echo "✗ temporary/ 가 git 무시 목록에 없다: $ROOT/.gitignore"
  echo "  고치기: bash ${CLAUDE_SKILL_DIR}/shared/tools/ensure_temporary_ignored.sh \"$ROOT\""
  exit 1
fi

GI="$ROOT/.gitignore"
[ -s "$GI" ] && [ -n "$(tail -c1 "$GI")" ] && printf '\n' >> "$GI"
printf '\n# 작업 임시물 자리 — 커밋하지 않는다(R_Project_Structure H2.3.4)\ntemporary/*\n!temporary/README.md\n' >> "$GI"

if git -C "$ROOT" check-ignore -q --no-index "temporary/__probe__"; then
  echo "✓ temporary/ 를 git 무시 목록에 등재했다: $GI (커밋은 따로 한다)"
  tracked="$(git -C "$ROOT" ls-files temporary | grep -v '^temporary/README.md$' | wc -l | tr -d ' ')"
  [ "$tracked" != "0" ] && echo "⚠ 이미 추적 중인 temporary 파일 ${tracked}개 — 규칙만으로는 빠지지 않는다(git rm --cached 검토)"
  exit 0
fi
echo "✗ 등재했는데도 무시되지 않는다 — 다른 규칙(!temporary…)이 되살리고 있다: $GI"
exit 1
