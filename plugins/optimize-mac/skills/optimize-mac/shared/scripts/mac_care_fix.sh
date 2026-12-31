#!/bin/bash
# mac_care_fix.sh — /optimize-mac 의 교정기. 맥을 **바꾸는** 일은 전부 이 파일에서만 한다(스캐너는 읽기 전용).
#
# 원칙(설계서 docs/claude/specs/2026-10-17-mac-care-v2-design.md §2)
#   P1 금지구역 — 홈 밖·<작업 폴더>/**·~/Documents/[1.개인]/**·경로에 「조사관련」이 든 폴더는 어떤 등급에서도 건드리지 않는다 → 종료코드 65
#   P2 A 등급 — grade_a_targets() 에 고정된 ID 만. 목록 밖 ID 로 A 를 부르면 거부 → 종료코드 66
#   P3 삭제 대신 보관 — mv 로 ~/.mac-care/trash/<차수>/<원경로> 에 둔다. 삭제 명령은 purge() 안에만 있다
#   P4 도구 버전 불변 — apply 전후 fingerprint() 가 다르면                        → 종료코드 67
#   보관소 비우기는 purge <차수> --yes 로만(묻지 않고 지우지 않는다)             → --yes 없으면 68
#
# 사용
#   mac_care_fix.sh plan    <scan.tsv>                      계획표(ID 등급 경로 KB 되돌리기) — 변경 없음
#   mac_care_fix.sh apply   --grade A|B [--admin] <id> [<경로>...]  보관소로 이동, manifest 기록, 마지막 줄 TOTAL_KB=<n>
#                           --admin: unused_apps 전용 — 관리자 소유 앱을 macOS 암호 창으로 승인받아 옮긴다
#   mac_care_fix.sh keep    <번들ID|경로>                    「남긴다」고 한 앱을 기록 — 다음부터 후보로 묻지 않는다
#   mac_care_fix.sh unkeep  <번들ID|경로>                    위 기록을 뺀다
#   mac_care_fix.sh status                                  차수별 용량·경과일·항목 수
#   mac_care_fix.sh restore <차수> [<id>]                   manifest 대로 되돌림
#   mac_care_fix.sh purge   <차수> --yes                    보관소 차수 삭제
#   mac_care_fix.sh decide  <경로> <답>                     상세 분석 B 후보에 사용자가 「둔다·나중에」라고 한 것을 오늘 기록에 남긴다
#   mac_care_fix.sh followup <drill.tsv>                    상세 분석 B 후보와 코드 폴더의 5GB 넘는 임시 저장물 중 처리도 답도 없는 것 — PENDING 줄 · 있으면 종료코드 1
#   (B 특수) icloud_evict <경로…> — iCloud 파일의 맥 사본만 비운다(brctl evict · 클라우드에 올라간 파일만 · 되돌리기 = 열면 다시 받음)
#   (B 특수) pnpm_prune           — pnpm store prune(프로젝트가 복사본을 쓰면 거의 다 비워진다 · 되돌리기 = 다음 설치 때 다시 받음)
# 종료코드  0 성공 · 64 인자 오류 · 65 금지구역 · 66 A 목록 밖 · 67 지문 변경 · 68 --yes 없음 · 69 대상 없음
# 환경변수  MAC_CARE_ROOT(기본 ~/.mac-care) · MAC_CARE_ROUND(차수 이름 고정; 테스트용) · MAC_CARE_FP_AFTER(후지문 강제; 테스트용)
#           MAC_CARE_APPS_ROOT(기본 /Applications; 테스트용) · MAC_CARE_ADMIN_MV·MAC_CARE_ADMIN_RM(암호 창 대신 쓸 명령; 테스트용)
#           MAC_CARE_EVICT(brctl evict 대신 쓸 명령; 테스트용) · MAC_CARE_PNPM(pnpm 대신; 테스트용) · MAC_CARE_TODAY(오늘 날짜 고정; 테스트용)

E_ARGS=64; E_DENY=65; E_NOT_A=66; E_FP=67; E_NOYES=68; E_NOTARGET=69
ROOT="${MAC_CARE_ROOT:-$HOME/.mac-care}"
TRASH="$ROOT/trash"
ROUND="${MAC_CARE_ROUND:-$(date +%Y-%m-%d_%H%M)}"
HOME_C=$(cd "$HOME" 2>/dev/null && pwd -P)
APPS_ROOT="${MAC_CARE_APPS_ROOT:-/Applications}"
APPS_ROOT_C=$(cd "$APPS_ROOT" 2>/dev/null && pwd -P || printf '%s' "$APPS_ROOT")
KEEP_FILE="$ROOT/keep_apps.txt"

usage() {
  sed -n '/^# 사용/,/^# 환경변수/p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit $E_ARGS
}
die() { echo "mac_care_fix: $2" >&2; exit "$1"; }
human() { awk -v k="$1" 'BEGIN{ b=k*1024; if(b>=1e9) printf "%.1fGB", b/1e9; else if(b>=1e6) printf "%.0fMB", b/1e6; else printf "%dKB", k }'; }  # macOS 화면·보고서와 같은 1000 단위(2026-11-05 실측: 보고서 39.7GB ↔ 스캐너 37.0GB)
size_kb() { du -sk "$1" 2>/dev/null | awk '{print $1}'; }
canon() {  # 심볼릭 링크·상대 경로를 실제 경로로. 대상이 없으면 부모만 푼다
  local p="$1" d b
  if [ -d "$p" ]; then (cd "$p" && pwd -P); return; fi
  d=$(dirname "$p"); b=$(basename "$p")
  [ -d "$d" ] || { printf '%s' "$p"; return; }
  printf '%s/%s' "$(cd "$d" && pwd -P)" "$b"
}
fingerprint() {
  printf '%s|%s|%s|%s|%s' \
    "$(node -v 2>/dev/null)" "$(python3 -V 2>&1)" "$(xcodebuild -version 2>/dev/null | head -1)" \
    "$(brew --version 2>/dev/null | head -1)" "$(sw_vers -productVersion 2>/dev/null)"
}

# ─────────────── 등급 맵 (bash 3.2 — 연관 배열 대신 함수) ───────────────
# A: 오프라인·버전무관 재생성물만. 대상은 「루트 아래 자식들」(루트 폴더 자체는 남긴다)
grade_a_root() {
  case "$1" in
    trash)      printf '%s' "$HOME/.Trash" ;;
    xcode_dd)   printf '%s' "$HOME/Library/Developer/Xcode/DerivedData" ;;
    brew_cache) brew --cache 2>/dev/null ;;
    user_logs)  printf '%s' "$HOME/Library/Logs" ;;
    npm_cache)  printf '%s' "$HOME/.npm/_cacache" ;;
    sim_unavail) printf 'SIMCTL' ;;
    *) return 1 ;;
  esac
}
# B: 승인 항목 — 허용 루트. 경로 인자는 이 루트 아래여야 한다. 경로가 없으면 루트의 자식 전부
grade_b_root() {
  case "$1" in
    user_caches)  printf '%s' "$HOME/Library/Caches" ;;
    simulators)   printf '%s' "$HOME/Library/Developer/CoreSimulator" ;;
    xcode_arch)   printf '%s' "$HOME/Library/Developer/Xcode/Archives" ;;
    xcode_devsup) printf '%s' "$HOME/Library/Developer/Xcode/iOS DeviceSupport" ;;
    ios_backup)   printf '%s' "$HOME/Library/Application Support/MobileSync/Backup" ;;
    downloads_old) printf '%s' "$HOME/Downloads" ;;
    dot_cache)    printf '%s' "$HOME/.cache" ;;
    gradle)       printf '%s' "$HOME/.gradle/caches" ;;
    pnpm_store)   printf '%s' "$HOME/Library/pnpm/store" ;;
    icloud_evict) printf 'EVICT' ;;                                         # 2026-11-22: iCloud 맥 사본 비우기
    pnpm_prune)   printf 'PNPM' ;;
    npx_cache)    printf '%s' "$HOME/.npm/_npx" ;;                          # npx 가 받아 둔 실행 도구 — 다음 npx 때 다시 받는다(네트워크라 A 아님)
    orphan_agents) printf '%s' "$HOME/Library/LaunchAgents" ;;
    android_avd)  printf '%s' "$HOME/.android/avd" ;;                       # 2026-10-18 상세 분석 연결
    android_sdk_img) printf '%s' "$HOME/Library/Android/sdk/system-images" ;;
    app_support)  printf '%s' "$HOME/Library/Application Support" ;;
    dup_suffix|dup_content) printf '%s' "$HOME" ;;
    unused_apps)  printf '%s' "$APPS_ROOT" ;;
    app_leftovers) printf '%s' "$HOME/Library" ;;                            # 지운 앱이 남긴 데이터 — 2026-11-05 앱 정리
    ssh_perm|home_perm) printf 'CHMOD' ;;
    *) return 1 ;;
  esac
}
grade_of() {  # ID → A | B | C | M
  if grade_a_root "$1" >/dev/null 2>&1; then echo A
  elif grade_b_root "$1" >/dev/null 2>&1; then echo B
  else case "$1" in
    disk_free|tm_snapshots|mem_pressure|swap_used|battery|disk_smart) echo M ;;
    node_modules|large_files) echo R ;;   # 보고만(프로젝트 내부)
    *) echo C ;;
  esac; fi
}

# P1 — 홈 아래(금지구역 제외)만 허용. 예외: unused_apps 의 /Applications/<앱>.app
nfc() {  # macOS 파일 이름은 한글 자모를 나눠(NFD) 저장한다 — 비교 전에 붙인 꼴(NFC)로 맞춘다(2026-10-18 실측: 「조사관련」 비교가 뚫렸다)
  printf '%s' "$1" | iconv -f UTF-8-MAC -t UTF-8 2>/dev/null || printf '%s' "$1"
}
protected_app_check() {  # 실제경로 원경로 — 애플 앱·도구 버전(P4)·Claude 는 후보로 올라와도 옮기지 않는다
  local base a b
  base=$(basename "$1"); base=${base%.app}
  case "$(printf '%s' "$base" | tr '[:upper:]' '[:lower:]')" in
    xcode|xcode[-\ ]*|python|python[-\ ]*|claude|claude[-\ ]*) die $E_DENY "금지구역(도구 버전·지금 쓰는 도구): $2" ;;
  esac
  if [ -d "$1" ]; then
    while IFS= read -r a; do
      [ -n "$a" ] || continue
      b=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$a/Contents/Info.plist" 2>/dev/null)
      # App Store 에서 따로 받은 애플 앱(_MASReceipt)은 옮겨도 된다 — 다시 받을 수 있다
      case "$b" in com.apple.*) [ -e "$a/Contents/_MASReceipt" ] || die $E_DENY "금지구역(애플 앱): $2" ;; esac
    done < <(find "$1" -maxdepth 2 -type d -name '*.app' -prune 2>/dev/null)
  fi
}
deny_check() {  # path id
  local c; c=$(nfc "$(canon "$1")")
  case "$2" in
    unused_apps)
      protected_app_check "$c" "$1"
      case "$c" in
        "$APPS_ROOT_C"/*) [ "$(dirname "$c")" = "$APPS_ROOT_C" ] && return 0 ;;   # /Applications 바로 아래 앱 또는 앱이 든 폴더
        "$HOME_C"/Applications/*.app) [ "$(dirname "$c")" = "$HOME_C/Applications" ] && return 0 ;;
      esac
      die $E_DENY "금지구역: unused_apps 는 /Applications 바로 아래 항목과 ~/Applications 의 .app 만 허용 — $1" ;;
    app_leftovers)
      case "$c" in
        "$HOME_C"/Library/"Application Support"/*|"$HOME_C"/Library/Caches/*|"$HOME_C"/Library/Preferences/*|"$HOME_C"/Library/"Saved Application State"/*|"$HOME_C"/Library/Containers/*|"$HOME_C"/Library/HTTPStorages/*|"$HOME_C"/Library/WebKit/*|"$HOME_C"/Library/Logs/*)
          case "$(basename "$c")" in com.apple.*) die $E_DENY "금지구역(애플 데이터): $1" ;; esac
          local rest="${c#"$HOME_C"/Library/}"; rest="${rest#*/}"
          case "$rest" in */*) die $E_DENY "app_leftovers 는 분류 폴더 바로 아래 항목만 허용 — $1" ;; esac
          return 0 ;;
      esac
      die $E_DENY "금지구역: app_leftovers 는 ~/Library 의 앱 데이터 폴더만 허용 — $1" ;;
  esac
  case "$c" in
    "$HOME_C"/coding|"$HOME_C"/coding/*) die $E_DENY "금지구역(프로젝트 폴더): $1" ;;
    "$HOME_C"/Documents/"[1.개인]"|"$HOME_C"/Documents/"[1.개인]"/*|*/com~apple~CloudDocs/Documents/"[1.개인]"|*/com~apple~CloudDocs/Documents/"[1.개인]"/*) die $E_DENY "금지구역(개인 폴더 — 2026-11-22 사용자 지시: 전혀 건드리지 않는다): $1" ;;
    *조사관련*) die $E_DENY "금지구역(조사 관련 폴더 — 2026-10-17 사용자 지시: 어떤 경우에도 건드리지 않는다): $1" ;;
    "$HOME_C"/*) return 0 ;;
    *) die $E_DENY "금지구역(홈 밖): $1" ;;
  esac
}
under_root() {  # path root → 0 이면 root 아래
  local c r; c=$(canon "$1"); r=$(canon "$2")
  case "$c" in "$r"/*) return 0 ;; esac; return 1
}
is_in_use() {  # 실행 중인 앱의 캐시·번들은 건너뛴다(쓰는 중 옮기면 그 앱이 이상해진다)
  # 나를 부른 셸의 명령줄에도 이 경로가 적혀 있으므로, 내 조상 프로세스는 검색에서 뺀다(2026-10-17 실측 오탐)
  local base pat hits; base=$(basename "$1")
  case "$1" in
    *.app) pat="$1/Contents/MacOS/" ;;
    "$APPS_ROOT"/*) pat="$1/" ;;   # 앱이 든 폴더 — 폴더 안 어느 프로그램이든 돌고 있으면 건너뛴다
    *) [ ${#base} -ge 6 ] || return 1; pat="$base" ;;
  esac
  pat=$(printf '%s' "$pat" | sed 's/[][\\.*^$+?(){}|]/\\&/g')  # 경로의 [ ] . 같은 기호를 글자 그대로 찾게(정규식으로 오인 금지)
  # 조상 전부(나 → 셸 → 하네스 …)를 제외 목록에 넣는다 — 깊이를 고정하면 한 단계가 모자라 오탐이 난다(2026-10-17 실측)
  local anc="$$" pid="$PPID"
  while [ -n "$pid" ] && [ "$pid" -gt 1 ] 2>/dev/null; do anc="$anc
$pid"; pid=$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' '); done
  hits=$(pgrep -f -- "$pat" 2>/dev/null | grep -vxF -f <(printf '%s\n' "$anc"))
  [ -n "$hits" ]
}

manifest_add() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" "$(date +%FT%T)" >> "$TRASH/$ROUND/manifest.tsv"; }

admin_move() {  # src dest — macOS 암호 창으로 옮긴다. 소유자 변경은 시도만 한다: App Store 앱은 macOS 가 막는다(2026-11-05 실측: OneNote·PDFgear)
  # 성공 판정은 명령 종료코드가 아니라 실제 위치로 한다 — 소유자 변경 실패를 이동 실패로 잘못 보고해 manifest 에서 빠진 적이 있다
  if [ -n "$MAC_CARE_ADMIN_MV" ]; then "$MAC_CARE_ADMIN_MV" "$1" "$2"
  else
    osascript -e 'on run argv' \
      -e 'do shell script "/bin/mv " & quoted form of item 1 of argv & " " & quoted form of item 2 of argv & " && { /usr/sbin/chown -R " & item 3 of argv & " " & quoted form of item 2 of argv & " 2>/dev/null; true; }" with prompt "optimize-mac: 승인한 항목을 옮깁니다." with administrator privileges' \
      -e 'end run' -- "$1" "$2" "$(id -u)" >/dev/null 2>&1
  fi
  [ -e "$2" ] && [ ! -e "$1" ]
}

move_to_trash() {  # id grade path → KB 를 TOTAL 에 더한다
  local id="$1" grade="$2" src="$3" c dest kb
  c=$(canon "$src"); dest="$TRASH/$ROUND$c"
  if is_in_use "$src"; then echo "SKIP	$src	(실행 중)"; return; fi
  # 관리자 소유(App Store 앱 등)는 암호 없이 못 옮긴다 — 멈추지 말고 건너뛰고 「직접」으로 알린다(2026-10-18 실측: OneNote 에서 묶음 전체가 멈췄다)
  local need_admin=0
  if [ ! -w "$(dirname "$src")" ] || { [ -d "$src" ] && [ "$(stat -f %u "$src")" != "$(id -u)" ]; }; then
    if [ "$ADMIN" != 1 ]; then
      echo "SKIP	$src	(관리자 소유 — 직접: Finder 에서 휴지통으로 옮기고 암호 입력. App Store 앱이면 언제든 다시 받을 수 있다)"; N_SKIP_PERM=$((N_SKIP_PERM + 1)); return
    fi
    need_admin=1
  fi
  mkdir -p "$(dirname "$dest")" || die 1 "보관소 생성 실패: $dest"
  if [ "$need_admin" = 1 ]; then
    if ! admin_move "$src" "$dest"; then
      echo "SKIP	$src	(관리자 승인 실패 또는 취소 — 직접: Finder 에서 휴지통으로 옮기고 암호 입력)"; N_SKIP_PERM=$((N_SKIP_PERM + 1)); return
    fi
  elif ! mv "$src" "$dest" 2>/dev/null; then
    case "$id" in
      unused_apps|app_leftovers) echo "SKIP	$src	(macOS 가 이동을 막음 — 직접: Finder 에서 휴지통으로 옮긴다)"; N_SKIP_PERM=$((N_SKIP_PERM + 1)); return ;;
      *) die 1 "이동 실패: $src" ;;
    esac
  fi
  kb=$(size_kb "$dest"); kb=${kb:-0}
  manifest_add "$c" "$dest" "$kb" "$grade" "$id"
  TOTAL=$((TOTAL + kb)); N_MOVED=$((N_MOVED + 1))
  echo "MOVED	$src	$(human "$kb")"
}

apply_chmod() {  # id — ssh_perm / home_perm. 이전 권한을 manifest 에 남긴다
  local id="$1" f old
  mkdir -p "$TRASH/$ROUND"
  if [ "$id" = home_perm ]; then
    old=$(stat -f %Lp "$HOME"); chmod 700 "$HOME" && manifest_add "$(canon "$HOME")" "chmod:$old" 0 B "$id" && N_MOVED=$((N_MOVED+1)); echo "CHMOD	~	$old→700"
    return
  fi
  [ -d "$HOME/.ssh" ] || die $E_NOTARGET "~/.ssh 없음"
  old=$(stat -f %Lp "$HOME/.ssh"); chmod 700 "$HOME/.ssh" && manifest_add "$(canon "$HOME/.ssh")" "chmod:$old" 0 B "$id" && N_MOVED=$((N_MOVED+1)); echo "CHMOD	~/.ssh	$old→700"
  for f in "$HOME"/.ssh/*; do
    [ -f "$f" ] || continue
    head -1 "$f" 2>/dev/null | grep -q 'PRIVATE KEY' || [ "$(basename "$f")" = id_test ] || continue
    old=$(stat -f %Lp "$f"); [ "$old" = 600 ] || [ "$old" = 400 ] && continue
    chmod 600 "$f" && manifest_add "$(canon "$f")" "chmod:$old" 0 B "$id" && N_MOVED=$((N_MOVED+1)); echo "CHMOD	${f/#$HOME/~}	$old→600"
  done
}

is_dataless() { local x; x=$(stat -f %Xf "$1" 2>/dev/null) || return 1; (( 16#${x:-0} & 0x40000000 )); }
apply_evict() {  # 경로… — iCloud 맥 사본 비우기. 올라가지 않은 파일은 명령이 거부한다(그것이 안전장치다)
  local t c before after f ok=0 bad=0
  for t in "$@"; do
    c=$(nfc "$(canon "$t")")
    case "$c" in
      "$HOME_C"/Documents/*|"$HOME_C"/Desktop/*|"$HOME_C/Library/Mobile Documents/com~apple~CloudDocs"/*) ;;
      *) die $E_DENY "icloud_evict 는 iCloud 가 맡은 자리(문서·데스크탑·iCloud Drive)만 — $t" ;;
    esac
    deny_check "$t" icloud_evict
  done
  mkdir -p "$TRASH/$ROUND"
  for t in "$@"; do
    before=$(size_kb "$t"); ok=0; bad=0
    while IFS= read -r -d '' f; do
      [ "$(basename "$f")" = .DS_Store ] && continue
      is_dataless "$f" && continue
      if ${MAC_CARE_EVICT:-brctl evict} "$f" >/dev/null 2>&1; then ok=$((ok+1)); else bad=$((bad+1)); fi
    done < <(find "$t" -type f -print0 2>/dev/null)
    after=$(size_kb "$t"); kb=$(( ${before:-0} - ${after:-0} )); [ "$kb" -lt 0 ] && kb=0
    manifest_add "$(canon "$t")" "evict" "$kb" B icloud_evict
    TOTAL=$((TOTAL + kb)); N_MOVED=$((N_MOVED + ok))
    echo "EVICTED	$t	$(human "$kb")	파일 ${ok}개 · 거부 ${bad}개(클라우드에 아직 없음)"
  done
}
apply_pnpm() {
  local store before after kb
  store="$HOME/Library/pnpm/store"; [ -d "$store" ] || die $E_NOTARGET "pnpm 저장소 없음: $store"
  mkdir -p "$TRASH/$ROUND"
  before=$(size_kb "$store")
  ${MAC_CARE_PNPM:-pnpm} store prune >/dev/null 2>&1 || die 1 "pnpm store prune 실패"
  after=$(size_kb "$store"); kb=$(( ${before:-0} - ${after:-0} )); [ "$kb" -lt 0 ] && kb=0
  manifest_add "$(canon "$store")" "pnpm" "$kb" B pnpm_prune
  TOTAL=$((TOTAL + kb)); N_MOVED=$((N_MOVED + 1))
  echo "PRUNED	~/Library/pnpm/store	$(human "$kb")"
}

cmd_apply() {
  local grade="" id="" root targets=() t
  [ "$1" = "--grade" ] || usage
  grade="$2"; shift 2 2>/dev/null || usage
  ADMIN=0
  if [ "$1" = "--admin" ]; then ADMIN=1; shift; fi
  id="$1"; shift 2>/dev/null || usage
  if [ "$ADMIN" = 1 ] && { [ "$grade" != B ] || [ "$id" != unused_apps ]; }; then die $E_ARGS "--admin 은 B 등급 unused_apps 에만 쓴다"; fi
  [ -n "$id" ] || usage
  case "$grade" in A|B) ;; *) usage ;; esac
  TOTAL=0; N_MOVED=0; N_SKIP_PERM=0
  local fp_before; fp_before=$(fingerprint)

  if [ "$grade" = A ]; then
    root=$(grade_a_root "$id") || die $E_NOT_A "A 등급 고정 목록 밖: $id (A = trash xcode_dd brew_cache user_logs npm_cache sim_unavail)"
    [ $# -eq 0 ] || die $E_ARGS "A 등급은 경로 인자를 받지 않는다(목록이 고정돼 있다)"
    if [ "$root" = SIMCTL ]; then
      mkdir -p "$TRASH/$ROUND"
      local n; n=$(xcrun simctl list devices 2>/dev/null | grep -c unavailable)
      [ "${n:-0}" -gt 0 ] || die $E_NOTARGET "사용불가 시뮬레이터 없음"
      xcrun simctl delete unavailable >/dev/null 2>&1 || die 1 "simctl delete unavailable 실패"
      manifest_add "simctl:unavailable" "simctl" 0 A "$id"; N_MOVED=$n; echo "SIMCTL	사용불가 기기 ${n}개 삭제(되돌릴 실체 없음)"
    else
      [ -n "$root" ] && [ -d "$root" ] || die $E_NOTARGET "대상 없음: $root"
      for t in "$root"/* "$root"/.[!.]*; do [ -e "$t" ] && targets+=("$t"); done
      [ ${#targets[@]} -gt 0 ] || die $E_NOTARGET "비어 있음: $root"
    fi
  else
    root=$(grade_b_root "$id") || die $E_ARGS "모르는 B 항목: $id"
    if [ "$root" = CHMOD ]; then
      apply_chmod "$id"
    elif [ "$root" = EVICT ]; then
      [ $# -gt 0 ] || die $E_ARGS "icloud_evict 는 경로를 하나 이상 지정해야 한다"
      for t in "$@"; do [ -e "$t" ] || die $E_NOTARGET "없음: $t"; done
      apply_evict "$@"
    elif [ "$root" = PNPM ]; then
      [ $# -eq 0 ] || die $E_ARGS "pnpm_prune 은 경로를 받지 않는다"
      apply_pnpm
    else
      if [ $# -eq 0 ]; then
        case "$id" in dup_suffix|dup_content|unused_apps|app_leftovers|downloads_old|android_avd|android_sdk_img|app_support) die $E_ARGS "$id 는 경로를 하나 이상 지정해야 한다" ;; esac
        [ -d "$root" ] || die $E_NOTARGET "대상 없음: $root"
        for t in "$root"/* "$root"/.[!.]*; do [ -e "$t" ] && targets+=("$t"); done
      else
        for t in "$@"; do
          [ -e "$t" ] || die $E_NOTARGET "없음: $t"
          under_root "$t" "$root" || { [ "$id" = unused_apps ] && under_root "$t" "$HOME/Applications"; } || die $E_DENY "$id 의 허용 루트($root) 밖: $t"
          targets+=("$t")
        done
      fi
      [ ${#targets[@]} -gt 0 ] || die $E_NOTARGET "비어 있음: $root"
    fi
  fi

  # 전부 검사한 뒤에 옮긴다 — 중간에 거부되면 아무것도 안 옮긴 상태여야 한다
  for t in "${targets[@]}"; do deny_check "$t" "$id"; done
  mkdir -p "$TRASH/$ROUND"
  for t in "${targets[@]}"; do move_to_trash "$id" "$grade" "$t"; done

  local fp_after; fp_after="${MAC_CARE_FP_AFTER:-$(fingerprint)}"
  echo "ROUND=$ROUND"
  echo "MOVED_N=$N_MOVED"
  [ "$N_SKIP_PERM" -gt 0 ] && echo "SKIP_PERM_N=$N_SKIP_PERM"
  echo "TOTAL_KB=$TOTAL"
  [ "$fp_before" = "$fp_after" ] || die $E_FP "도구 버전 지문이 바뀌었다 — 전: $fp_before / 후: $fp_after"
}

cmd_plan() {
  local tsv="$1"; [ -f "$tsv" ] || die $E_ARGS "스캔 결과 파일 없음: $tsv"
  printf 'ID\t등급\t경로\tKB\t되돌리기\n'
  awk -F'\t' '$1=="WARN"||$1=="FAIL"{print $3"\t"$5"\t"$6}' "$tsv" | while IFS=$'\t' read -r id detail hint; do
    local g root kb
    g=$(grade_of "$id")
    if [ "$id" = unused_apps ]; then  # 폴더 전체가 아니라 실제 후보 합계(2026-11-05 실측: /Applications 전체 33GB 로 표시됐다)
      kb=$(python3 -I "$(dirname "$0")/mac_care_apps.py" 2>/dev/null | awk -F'\t' '$1=="SUMMARY"{sub("KB=","",$4); print $4}')
      printf '%s\tB\t앱 후보\t%s\tmac_care_fix.sh restore <차수> (앱별 승인)\n' "$id" "${kb:-0}"
      continue
    fi
    case "$g" in
      A) root=$(grade_a_root "$id"); kb=$( [ -d "$root" ] && size_kb "$root" ); printf '%s\tA\t%s\t%s\tmac_care_fix.sh restore <차수>\n' "$id" "${root/#$HOME/~}" "${kb:-0}" ;;
      B) root=$(grade_b_root "$id")
         # 홈 전체가 루트인 항목(중복)은 크기를 재지 않는다 — du ~ 는 몇 분이 걸린다
         if [ "$root" = CHMOD ] || [ "$root" = "$HOME" ]; then kb=0; else kb=$( [ -d "$root" ] && size_kb "$root" ); fi; printf '%s\tB\t%s\t%s\t%s\n' "$id" "${root/#$HOME/~}" "${kb:-0}" "$([ "$root" = CHMOD ] && echo 'restore 가 이전 권한으로' || echo 'mac_care_fix.sh restore <차수> (항목별 승인)')" ;;
      M) printf '%s\tM\t-\t0\t측정만\n' "$id" ;;
      R) printf '%s\tR\t-\t0\t보고만(프로젝트 내부 — 금지구역)\n' "$id" ;;
      *) printf '%s\tC\t-\t0\t안내: %s\n' "$id" "$hint" ;;
    esac
  done
}

round_contents() {  # 보관소 차수에 «실제로 든 것»을 쉬운 말로 — 비우기 전에 알린다(2026-12-27: 앱 배포 기록을 밝히지 않고 물었다)
  local m="$1/manifest.tsv" n id k out=""
  [ -f "$m" ] || { echo "비어 있음"; return; }
  while read -r n id; do
    case "$id" in
      xcode_arch) k="옛 앱 배포 기록(지우면 그 버전의 오류 분석이 어려움)" ;;
      dup_content|dup_suffix) k="중복 파일" ;; unused_apps) k="안 쓰는 앱" ;; app_leftovers|app_support) k="앱이 남긴 설정·기록" ;;
      trash) k="휴지통에 있던 것" ;; downloads_old) k="오래된 설치 파일" ;; ios_backup) k="옛 iPhone 백업" ;;
      android_avd) k="안드로이드 가상 폰" ;; *) k="$id" ;;
    esac
    out="$out${out:+, }$k ${n}개"
  done < <(awk -F'\t' '$2 ~ /^\// {c[$5]++} END{for(i in c) print c[i], i}' "$m" | sort -rn)
  echo "${out:-기록만(지울 파일 없음)}"
}

cmd_status() {
  local r kb n days total=0
  [ -d "$TRASH" ] || { echo "보관소 없음($TRASH)"; echo "TOTAL_KB=0"; return; }
  printf '차수\t용량\t경과일\t항목\t내용\n'
  for r in "$TRASH"/*/; do
    [ -d "$r" ] || continue
    r=${r%/}; kb=$(size_kb "$r"); kb=${kb:-0}; total=$((total+kb))
    n=$( [ -f "$r/manifest.tsv" ] && grep -c . "$r/manifest.tsv" || echo 0)
    days=$(( ( $(date +%s) - $(date -j -f %Y-%m-%d_%H%M "$(basename "$r")" +%s 2>/dev/null || echo $(date +%s)) ) / 86400 ))
    printf '%s\t%s\t%s\t%s\t%s\n' "$(basename "$r")" "$(human "$kb")" "$days" "$n" "$(round_contents "$r")"
  done
  echo "TOTAL_KB=$total"
}

cmd_restore() {
  local round="$1" only="$2" dir m tmp orig dest kb grade id ts n=0
  dir="$TRASH/$round"; m="$dir/manifest.tsv"
  [ -f "$m" ] || die $E_NOTARGET "차수 없음: $round"
  tmp="$m.keep"; : > "$tmp"
  while IFS=$'\t' read -r orig dest kb grade id ts; do
    [ -n "$orig" ] || continue
    if [ -n "$only" ] && [ "$id" != "$only" ]; then printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orig" "$dest" "$kb" "$grade" "$id" "$ts" >> "$tmp"; continue; fi
    case "$dest" in
      chmod:*) chmod "${dest#chmod:}" "$orig" && { echo "CHMOD	$orig	→${dest#chmod:}"; n=$((n+1)); } ;;
      simctl) echo "SKIP	simctl	(되돌릴 실체 없음)" ;;
      evict) echo "SKIP	$orig	(iCloud 에 그대로 있다 — 열면 다시 받는다)"; printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orig" "$dest" "$kb" "$grade" "$id" "$ts" >> "$tmp" ;;   # 기록은 남긴다 — 오늘 처리한 근거(followup)
      pnpm) echo "SKIP	pnpm	(다음 설치 때 다시 받는다)"; printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orig" "$dest" "$kb" "$grade" "$id" "$ts" >> "$tmp" ;;
      *) if [ -e "$orig" ]; then echo "SKIP	$orig	(원위치에 이미 있음 — 보관소에 남겨 둠)"; printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orig" "$dest" "$kb" "$grade" "$id" "$ts" >> "$tmp"
         elif mkdir -p "$(dirname "$orig")" 2>/dev/null && { mv "$dest" "$orig" 2>/dev/null || admin_move "$dest" "$orig"; }; then echo "RESTORED	$orig"; n=$((n+1))
         else echo "SKIP	$orig	(되돌리지 못함 — 보관소에 남겨 둠)"; printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orig" "$dest" "$kb" "$grade" "$id" "$ts" >> "$tmp"; fi ;;
    esac
  done < "$m"
  mv "$tmp" "$m"
  echo "RESTORED_N=$n"
}

cmd_keep() {  # 「남긴다」 기록 — 다음 검사부터 후보로 올리지 않는다
  mkdir -p "$ROOT"
  grep -qxF -- "$1" "$KEEP_FILE" 2>/dev/null || printf '%s\n' "$1" >> "$KEEP_FILE"
  echo "KEPT	$1"
}
cmd_unkeep() {
  [ -f "$KEEP_FILE" ] || die $E_NOTARGET "기록 없음: $1"
  grep -qxF -- "$1" "$KEEP_FILE" || die $E_NOTARGET "기록 없음: $1"
  grep -vxF -- "$1" "$KEEP_FILE" > "$KEEP_FILE.new"; mv "$KEEP_FILE.new" "$KEEP_FILE"
  echo "UNKEPT	$1"
}

purge() {  # 보관소 차수 삭제 — 이 함수가 이 파일에서 유일하게 지우는 곳이다
  local round="$1"
  rm -rf "${TRASH:?}/${round:?}" 2>/dev/null
  [ -e "$TRASH/$round" ] || return 0
  # 소유자를 못 바꾼 관리자 소유 앱이 남았다 — 암호 창으로 지운다(거부하면 그대로 남고 종료코드 1)
  if [ -n "$MAC_CARE_ADMIN_RM" ]; then "$MAC_CARE_ADMIN_RM" "$TRASH/$round"
  else
    osascript -e 'on run argv' -e 'do shell script "/bin/rm -rf " & quoted form of item 1 of argv with prompt "optimize-mac: 보관소 차수를 비웁니다." with administrator privileges' -e 'end run' -- "$TRASH/$round" >/dev/null 2>&1
  fi
  [ ! -e "$TRASH/$round" ]
}
cmd_purge() {
  local round="$1" yes="$2" kb
  [ -n "$round" ] || usage
  [ "$yes" = "--yes" ] || die $E_NOYES "purge 는 사용자 동의 뒤 --yes 를 붙여야 한다(묻지 않고 지우지 않는다)"
  [ -d "$TRASH/$round" ] || die $E_NOTARGET "차수 없음: $round"
  kb=$(size_kb "$TRASH/$round")
  purge "$round" || die 1 "보관소를 비우지 못했다(암호 취소 또는 거부): $round"
  echo "PURGED	$round	$(human "${kb:-0}")"
}

TODAY="${MAC_CARE_TODAY:-$(date +%F)}"
DECIDE="$ROOT/decisions/$TODAY.tsv"
cmd_decide() { mkdir -p "$ROOT/decisions"; printf '%s\t%s\n' "$(nfc "${1/#\~/$HOME_C}")" "$2" >> "$DECIDE"; echo "DECIDED	$1	$2"; }
cmd_followup() {  # 상세 분석의 B 후보가 오늘 처리(manifest)되거나 답(decide)을 받았는가 — 7.7 단계 「묻기」의 감시자
  local drill="$1" cat item kb grade path note p n=0 done_
  [ -f "$drill" ] || die $E_NOTARGET "없음: $drill"
  while IFS=$'\t' read -r cat item kb grade path note; do
    case "$grade:$item" in B:*) ;; "C:코드 폴더 임시 저장물: "*) [ "${kb:-0}" -ge 5000000 ] || continue ;; *) continue ;; esac
    [ -n "$path" ] && [ "$path" != - ] || continue
    p=$(nfc "${path/#\~/$HOME_C}"); done_=0   # 기록은 실제 경로(canon)로 적힌다 — 같은 기준으로 비교
    if [ -f "$DECIDE" ] && awk -F'\t' -v p="$p" '$1==p{f=1} END{exit !f}' "$DECIDE"; then done_=1; fi
    if [ $done_ = 0 ]; then
      for m in "$TRASH"/*/manifest.tsv; do
        [ -f "$m" ] || continue
        iconv -f UTF-8-MAC -t UTF-8 "$m" 2>/dev/null | awk -F'\t' -v p="$p" -v d="$TODAY" 'index($6,d)==1 && (index($1,p"/")==1 || $1==p || index(p,$1"/")==1){f=1} END{exit !f}' && { done_=1; break; }
      done
    fi
    [ $done_ = 1 ] || { echo "PENDING	$cat	$item	$path"; n=$((n+1)); }
  done < "$drill"
  echo "PENDING_N=$n"
  [ $n -eq 0 ]
}

case "$1" in
  decide)  [ $# -eq 3 ] || usage; cmd_decide "$2" "$3" ;;
  followup) [ $# -eq 2 ] || usage; cmd_followup "$2" ;;
  plan)    [ $# -eq 2 ] || usage; cmd_plan "$2" ;;
  apply)   shift; [ $# -ge 3 ] || usage; cmd_apply "$@" ;;
  status)  cmd_status ;;
  keep)    [ $# -eq 2 ] || usage; cmd_keep "$2" ;;
  unkeep)  [ $# -eq 2 ] || usage; cmd_unkeep "$2" ;;
  restore) [ $# -ge 2 ] || usage; cmd_restore "$2" "$3" ;;
  purge)   shift; cmd_purge "$1" "$2" ;;
  *) usage ;;
esac
