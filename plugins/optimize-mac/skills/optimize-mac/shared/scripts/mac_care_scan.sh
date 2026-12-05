#!/bin/bash
# mac_care_scan.sh — /optimize-mac 의 스캐너. 맥 전체의 공간·보안·속도·건강·개발환경 상태를 **읽기만** 해서 판정한다.
# 고치는 일은 mac_care_fix.sh 가 한다(이 파일은 아무것도 바꾸지 않는다).
#
# 원칙
#   - 아무것도 바꾸지 않는다(삭제·설정 변경·sudo 없음). 고치는 방법은 HINT 칸에 적을 뿐이다.
#   - 비밀 값은 절대 출력하지 않는다 — 파일명·변수명·건수만 낸다.
#   - 확인하지 못한 것은 PASS 로 두지 않고 UNKNOWN 으로 둔다(「모름」 자리).
#
# 출력(stdout, 탭 구분 한 줄 = 판정 하나)
#   STATUS  AREA  ID  TITLE  DETAIL  HINT
#   STATUS ∈ PASS | WARN | FAIL | UNKNOWN
#   AREA   ∈ space | base | persist | secret | devtool | speed | health   (speed·health 는 v2 2026-10-17 추가)
#
# 종료코드(기계가 읽는 신호)
#   0 = FAIL·UNKNOWN 없음   1 = FAIL 1건 이상   2 = FAIL 없음, UNKNOWN 1건 이상   64 = 잘못된 인자
#
# 사용법
#   mac_care_scan.sh [--quick]    # --quick: 느린 검사(네트워크·전수 탐색·앱 서명) 생략 → UNKNOWN 처리
#   mac_care_scan.sh --rescan <전.tsv>   # 정리 직후 재검사: 빠른 검사만 새로 재고, 생략한 느린 항목은 전 값을 「(전 검사값)」 표시로 잇는다

QUICK=0
case "$#:$1" in
  0:) ;;
  1:--quick) QUICK=1 ;;
  2:--rescan)
    [ -f "$2" ] || { echo "mac_care_scan: 전 스캔 파일 없음: $2" >&2; exit 64; }
    "$0" --quick 2>/dev/null | awk -F'\t' -v OFS='\t' 'NR==FNR{ if($1!~/^#/) b[$3]=$0; next }
      $5=="--quick 로 생략" && ($3 in b){ n=split(b[$3],x,"\t"); if(x[5]!="--quick 로 생략"){ x[5]=x[5]" (전 검사값)"; print x[1],x[2],x[3],x[4],x[5],x[6]; next } }
      { print }' "$2" - > "${TMPDIR:-/tmp}/mac_care_rescan.$$"
    cat "${TMPDIR:-/tmp}/mac_care_rescan.$$"
    n_f=$(grep -c '^FAIL' "${TMPDIR:-/tmp}/mac_care_rescan.$$"); n_u=$(grep -c '^UNKNOWN' "${TMPDIR:-/tmp}/mac_care_rescan.$$")
    /bin/rm -f "${TMPDIR:-/tmp}/mac_care_rescan.$$"
    echo "# summary FAIL=$n_f UNKNOWN=$n_u rescan=1" >&2
    if [ "$n_f" -gt 0 ]; then exit 1; elif [ "$n_u" -gt 0 ]; then exit 2; else exit 0; fi ;;
  *) echo "사용법: mac_care_scan.sh [--quick | --rescan <전.tsv>] — 받은 인자: $*" >&2; exit 64 ;;
esac

HOME_DIR="$HOME"
N_FAIL=0
N_UNKNOWN=0

emit() {  # emit STATUS AREA ID TITLE DETAIL HINT
  case "$1" in
    FAIL) N_FAIL=$((N_FAIL + 1)) ;;
    UNKNOWN) N_UNKNOWN=$((N_UNKNOWN + 1)) ;;
  esac
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" "$6"
}

# macOS 에는 timeout 이 없다 — perl alarm 으로 대신한다.
run_to() { local s="$1"; shift; perl -e 'alarm shift; exec @ARGV' "$s" "$@"; }

# 디렉터리 크기(KB). 없으면 빈 문자열, 읽기 거부면 "DENIED".
size_kb() {
  [ -e "$1" ] || { echo ""; return; }
  local out
  out=$(du -sk "$1" 2>/dev/null | awk '{print $1}')
  if [ -z "$out" ]; then echo "DENIED"; else echo "$out"; fi
}

human() { awk -v k="$1" 'BEGIN{ b=k*1024; if(b>=1e9) printf "%.1fGB", b/1e9; else if(b>=1e6) printf "%.0fMB", b/1e6; else printf "%dKB", k }'; }  # macOS 화면·보고서와 같은 1000 단위(2026-11-05 실측: 보고서 39.7GB ↔ 스캐너 37.0GB)

# 공간 항목 하나: 5GB 이상이면 WARN
space_item() {  # id title path hint
  local kb; kb=$(size_kb "$3")
  if [ -z "$kb" ]; then emit PASS space "$1" "$2" "없음" "$4"
  elif [ "$kb" = "DENIED" ]; then emit UNKNOWN space "$1" "$2" "읽기 거부(전체 디스크 접근 권한 필요)" "$4"
  elif [ "$kb" -ge 5242880 ]; then emit WARN space "$1" "$2" "$(human "$kb")" "$4"
  else emit PASS space "$1" "$2" "$(human "$kb")" "$4"
  fi
}

# ─────────────────────────────── 1. 공간 ───────────────────────────────
free_pct=$(df -k / | awk 'NR==2{ printf "%d", $4*100/$2 }')
free_h=$(human "$(df -k / | awk 'NR==2{print $4}')")
if [ -z "$free_pct" ]; then emit UNKNOWN space disk_free "디스크 여유 공간" "df 실패" ""
elif [ "$free_pct" -lt 10 ]; then emit FAIL space disk_free "디스크 여유 공간" "${free_h} 남음(${free_pct}%)" "10% 미만 — 아래 큰 항목부터 정리"
elif [ "$free_pct" -lt 20 ]; then emit WARN space disk_free "디스크 여유 공간" "${free_h} 남음(${free_pct}%)" "20% 미만 — 여유 확보 권장"
else emit PASS space disk_free "디스크 여유 공간" "${free_h} 남음(${free_pct}%)" ""
fi

space_item user_caches   "앱 캐시(~/Library/Caches)"        "$HOME_DIR/Library/Caches"                          "앱을 끈 뒤 하위 폴더 단위로 삭제 — 다시 만들어진다"
space_item xcode_dd      "Xcode 빌드 찌꺼기(DerivedData)"   "$HOME_DIR/Library/Developer/Xcode/DerivedData"     "rm -rf ~/Library/Developer/Xcode/DerivedData/* — 다음 빌드가 느려질 뿐 안전"
space_item xcode_arch    "Xcode 아카이브"                   "$HOME_DIR/Library/Developer/Xcode/Archives"        "배포 끝난 옛 아카이브만 Xcode Organizer 에서 삭제"
space_item xcode_devsup  "iOS 기기 지원 파일"               "$HOME_DIR/Library/Developer/Xcode/iOS DeviceSupport" "안 쓰는 iOS 버전 폴더 삭제"
space_item simulators    "iOS 시뮬레이터"                   "$HOME_DIR/Library/Developer/CoreSimulator"         "xcrun simctl delete unavailable"
space_item gradle        "Gradle 캐시"                      "$HOME_DIR/.gradle/caches"                          "rm -rf ~/.gradle/caches — 다음 빌드 때 다시 받는다"
space_item npm_cache     "npm 캐시"                         "$HOME_DIR/.npm"                                    "npm cache clean --force"
space_item pnpm_store    "pnpm 저장소"                      "$HOME_DIR/Library/pnpm/store"                      "pnpm store prune"
space_item docker        "Docker 데이터"                    "$HOME_DIR/Library/Containers/com.docker.docker/Data" "docker system df 로 확인 후 docker system prune"
for lib in "$HOME_DIR"/Pictures/*.photoslibrary; do
  [ -d "$lib" ] && space_item photos_lib "사진 보관함($(basename "$lib"))" "$lib" "사진 앱 > 설정 > iCloud > 「Mac 저장 공간 최적화」 켜기(원본은 iCloud 에 남는다)"
done
space_item downloads     "다운로드 폴더"                    "$HOME_DIR/Downloads"                               "설치 파일(.dmg·.pkg·.zip) 먼저 정리"
space_item trash         "휴지통"                           "$HOME_DIR/.Trash"                                  "Finder > 휴지통 비우기"
space_item ios_backup    "iPhone 백업"                      "$HOME_DIR/Library/Application Support/MobileSync/Backup" "Finder > 기기 > 백업 관리에서 옛 백업 삭제"

if command -v brew >/dev/null 2>&1; then
  space_item brew_cache "Homebrew 다운로드 캐시" "$(brew --cache 2>/dev/null)" "brew cleanup --prune=all"
else
  emit PASS space brew_cache "Homebrew 다운로드 캐시" "brew 없음" ""
fi

snaps=$(tmutil listlocalsnapshots / 2>/dev/null | grep -c 'com.apple')
emit PASS space tm_snapshots "Time Machine 로컬 스냅샷" "${snaps}개(공간이 부족해지면 macOS 가 자동 삭제)" ""

if [ $QUICK -eq 1 ]; then
  emit UNKNOWN space node_modules "node_modules 합계" "--quick 로 생략" ""
  emit UNKNOWN space large_files  "1GB 넘는 파일" "--quick 로 생략" ""
else
  nm_total=0; nm_count=0
  while IFS= read -r d; do
    k=$(du -sk "$d" 2>/dev/null | awk '{print $1}'); [ -n "$k" ] || continue
    nm_total=$((nm_total + k)); nm_count=$((nm_count + 1))
  done < <(run_to 180 find "$HOME_DIR" -maxdepth 7 -path "$HOME_DIR/Library" -prune -o -path "$HOME_DIR/.Trash" -prune -o -type d -name node_modules -prune -print 2>/dev/null)
  if [ "$nm_total" -ge 10485760 ]; then st=WARN; else st=PASS; fi
  emit $st space node_modules "node_modules 합계" "${nm_count}개 · $(human $nm_total)" "안 쓰는 프로젝트의 node_modules 삭제 — npm install 로 복구된다"

  # 사진·음악 보관함(*.photoslibrary 등)은 안의 원본을 낱개로 지울 수 없으니 탐색에서 빼고 따로 잰다
  big=$(run_to 180 find "$HOME_DIR" \( -path "$HOME_DIR/Library" -o -path "$HOME_DIR/.Trash" -o -path "$HOME_DIR/.mac-care" -o -name '*.photoslibrary' -o -name '*.musiclibrary' \) -prune -o -type f -size +1G -print 2>/dev/null)
  big_n=$(printf '%s' "$big" | grep -c .)
  if [ "$big_n" -gt 0 ]; then
    emit WARN space large_files "1GB 넘는 파일" "${big_n}개: $(printf '%s' "$big" | sed "s|$HOME_DIR|~|" | head -10 | tr '\n' ';')" "필요 여부 확인 후 외장 디스크로 옮기거나 삭제"
  else
    emit PASS space large_files "1GB 넘는 파일" "없음" ""
  fi
fi

# 중복 — 양과 위치만 보고한다. 어느 쪽을 남길지는 폴더 사정을 봐야 하므로 판단은 사용자에게 둔다.
PRUNE_DUP=( \( -path "$HOME_DIR/Library" -o -path "$HOME_DIR/.Trash" -o -path "$HOME_DIR/.mac-care" -o -name node_modules -o -name .git -o -name '*.photoslibrary' -o -name '*.musiclibrary' \) -prune -o )
top_dirs() {  # 경로 목록 → 홈 아래 3단계 폴더(예: ~/coding/projects/X)로 묶어 많은 순 3개
  sed "s|^$HOME_DIR|~|" | awk -F/ 'NF{ if (NF>5) print $1"/"$2"/"$3"/"$4; else { sub("/[^/]*$",""); print } }' \
    | sort | uniq -c | sort -rn | head -3 | awk '{c=$1; sub(/^ *[0-9]+ /,""); printf "%s(%d) ", $0, c}'; }
if [ $QUICK -eq 1 ]; then
  emit UNKNOWN space dup_suffix "동기화 사본(이름 뒤 숫자)" "--quick 로 생략" ""
  emit UNKNOWN space dup_content "내용이 같은 큰 파일(10MB+)" "--quick 로 생략" ""
else
  # (a) 「보고서 2.docx」「.env 2」「x (1).pdf」 — iCloud·Finder 동기화 충돌이 만드는 사본
  sfx=$(run_to 180 find "$HOME_DIR" -maxdepth 8 "${PRUNE_DUP[@]}" -type f \( -name '* [0-9].*' -o -name '* [0-9]' -o -name '* ([0-9]).*' -o -name '* ([0-9])' \) -print 2>/dev/null)
  sfx_n=$(printf '%s' "$sfx" | grep -c .)
  if [ "$sfx_n" -gt 0 ]; then
    sfx_kb=$(printf '%s\n' "$sfx" | tr '\n' '\0' | xargs -0 du -sk 2>/dev/null | awk '{t+=$1} END{print t+0}')
    if [ "$sfx_n" -ge 10 ]; then st=WARN; else st=PASS; fi
    emit $st space dup_suffix "동기화 사본(이름 뒤 숫자)" "${sfx_n}개 · $(human "$sfx_kb") · 많은 곳: $(printf '%s\n' "$sfx" | top_dirs)" "원본과 내용이 같은지 확인 후 사본을 휴지통으로 — 코드 폴더라면 iCloud 동기화 대상에서 빼는 것이 근본 해결"
  else
    emit PASS space dup_suffix "동기화 사본(이름 뒤 숫자)" "없음" ""
  fi
  # (b) 크기가 같은 파일끼리만 지문(sha1)을 비교한다 — 전수 해시보다 수십 배 빠르다
  # (b) 내용이 같은 큰 파일 — 시간 제한·폴더 쌍 묶음은 mac_care_dups.py 가 맡는다
  dup_out=$(python3 -I "$(dirname "$0")/mac_care_dups.py" 2>/dev/null); dup_rc=$?
  dup_sum=$(printf '%s\n' "$dup_out" | awk -F'\t' '$1=="SUMMARY"')
  groups=$(printf '%s' "$dup_sum" | cut -f3); waste_kb=$(printf '%s' "$dup_sum" | cut -f4 | sed 's/KB=//')
  cloud_n=$(printf '%s' "$dup_sum" | cut -f6 | sed -n 's/^cloud_only=//p'); cloud_note=""
  [ "${cloud_n:-0}" -gt 0 ] 2>/dev/null && cloud_note=" · iCloud 에만 있는 ${cloud_n}개는 열지 않아 못 잼"
  dup_top=$(printf '%s\n' "$dup_out" | awk -F'\t' '$1=="PAIR"&&$2=="choose"{n++; if(n<=3) printf "%s↔%s(%d개) ", $3, $4, $5}' | sed "s|$HOME_DIR|~|g")
  if [ "$dup_rc" = 2 ]; then
    emit UNKNOWN space dup_content "내용이 같은 큰 파일(10MB+)" "시간 제한으로 일부만 잼 — 지금까지 ${groups:-0}묶음 · $(human "${waste_kb:-0}")" "mac_care_dups.py 를 MAC_CARE_DUP_SEC 를 늘려 다시 돌린다"
  elif [ "$dup_rc" != 0 ]; then
    emit UNKNOWN space dup_content "내용이 같은 큰 파일(10MB+)" "검사 실패(종료코드 $dup_rc)" "mac_care_dups.py 를 직접 실행해 원인을 본다"
  elif [ "${groups:-0}" -gt 0 ]; then
    if [ "$waste_kb" -ge 1048576 ]; then st=WARN; else st=PASS; fi
    emit $st space dup_content "내용이 같은 큰 파일(10MB+)" "${groups}묶음 · 낭비 $(human "$waste_kb") · 고를 수 있는 곳: ${dup_top:-없음}${cloud_note}" "폴더 쌍마다 남길 쪽을 고른다(/optimize-mac 중복 절차)"
  else
    emit PASS space dup_content "내용이 같은 큰 파일(10MB+)" "없음${cloud_note}" ""
  fi
fi


# ─────────────── 1b. 공간 (v2 추가) ───────────────
# 앱 로그 — 1GB 이상 WARN. A 등급(오프라인 재생성)
lk=$(size_kb "$HOME_DIR/Library/Logs")
if [ -z "$lk" ]; then emit PASS space user_logs "앱 로그(~/Library/Logs)" "없음" ""
elif [ "$lk" = "DENIED" ]; then emit UNKNOWN space user_logs "앱 로그(~/Library/Logs)" "읽기 거부" ""
elif [ "$lk" -ge 1048576 ]; then emit WARN space user_logs "앱 로그(~/Library/Logs)" "$(human "$lk")" "A 등급 — mac_care_fix.sh apply --grade A user_logs"
else emit PASS space user_logs "앱 로그(~/Library/Logs)" "$(human "$lk")" ""
fi

# 사용불가 시뮬레이터(런타임이 지워져 더는 못 켜는 기기) — A 등급
if command -v xcrun >/dev/null 2>&1 && [ -d "$HOME_DIR/Library/Developer/CoreSimulator" ]; then
  su_n=$(run_to 30 xcrun simctl list devices 2>/dev/null | grep -c unavailable)
  if [ -z "$su_n" ]; then emit UNKNOWN space sim_unavail "사용불가 시뮬레이터" "simctl 조회 실패" ""
  elif [ "$su_n" -gt 0 ]; then emit WARN space sim_unavail "사용불가 시뮬레이터" "${su_n}개" "A 등급 — mac_care_fix.sh apply --grade A sim_unavail"
  else emit PASS space sim_unavail "사용불가 시뮬레이터" "없음" ""
  fi
else emit PASS space sim_unavail "사용불가 시뮬레이터" "Xcode/시뮬레이터 없음" ""
fi

# 다운로드 폴더의 90일 넘은 설치 파일만 — 폴더 전체가 아니다. B 등급
if [ -d "$HOME_DIR/Downloads" ]; then
  dl=$(find "$HOME_DIR/Downloads" -maxdepth 1 -type f \( -iname '*.dmg' -o -iname '*.pkg' -o -iname '*.zip' -o -iname '*.ipa' -o -iname '*.apk' -o -iname '*.iso' \) -mtime +90 2>/dev/null)
  dl_n=$(printf '%s' "$dl" | grep -c .)
  if [ "$dl_n" -gt 0 ]; then
    dl_kb=$(printf '%s\n' "$dl" | tr '\n' '\0' | xargs -0 du -sk 2>/dev/null | awk '{t+=$1} END{print t+0}')
    emit WARN space downloads_old "다운로드 폴더의 오래된 설치 파일(90일+)" "${dl_n}개 · $(human "$dl_kb"): $(printf '%s\n' "$dl" | xargs -I{} basename {} | head -6 | tr '\n' ';')" "B 등급 — 파일별 승인 후 mac_care_fix.sh apply --grade B downloads_old <파일>"
  else emit PASS space downloads_old "다운로드 폴더의 오래된 설치 파일(90일+)" "없음" ""
  fi
else emit PASS space downloads_old "다운로드 폴더의 오래된 설치 파일(90일+)" "폴더 없음" ""
fi

# ~/.cache — 하위 폴더마다 성격이 다르다(모델·패키지 저장소·도구 캐시). 전부 B 등급(재다운로드 필요)
if [ -d "$HOME_DIR/.cache" ]; then
  dc_total=0; dc_list=""
  while IFS=$'\t' read -r k d; do
    [ -n "$k" ] || continue; dc_total=$((dc_total + k)); b=$(basename "$d")
    case "$b" in huggingface|whisper*|torch|models|ollama|*-models) kind="모델";; uv|pip|pnpm|yarn|go-build|cargo|bazel|gradle) kind="패키지 저장소";; *) kind="도구 캐시";; esac
    dc_list="$dc_list ${b}=$(human "$k")[$kind];"
  done < <(du -sk "$HOME_DIR"/.cache/* 2>/dev/null | sort -rn | head -6)
  if [ "$dc_total" -ge 1048576 ]; then emit WARN space dot_cache "~/.cache 하위" "합 $(human "$dc_total") · 큰 순:${dc_list}" "B 등급 — 하위 폴더별 승인. 모델·패키지 저장소는 지우면 다시 내려받아야 한다"
  else emit PASS space dot_cache "~/.cache 하위" "합 $(human "$dc_total")" ""
  fi
else emit PASS space dot_cache "~/.cache 하위" "없음" ""
fi

# 안 쓰는 앱 후보 — 판정은 mac_care_apps.py 한 곳에서 한다(폴더째 앱·사용 기록 없는 앱·보안 프로그램 포함). B 등급
{  # 앱 검사는 몇 초뿐이고 정리 직후 달라지는 항목이라 --quick 에서도 잰다
  apps_out=$(python3 -I "$(dirname "$0")/mac_care_apps.py" 2>/dev/null); apps_rc=$?
  if [ "$apps_rc" != 0 ] && [ "$apps_rc" != 2 ]; then
    emit UNKNOWN space unused_apps "안 쓰는 앱 후보" "앱 목록 검사 실패(종료코드 $apps_rc)" "mac_care_apps.py 를 직접 실행해 원인을 본다"
  else
    ua_n=$(printf '%s\n' "$apps_out" | awk -F'\t' '$1=="SUMMARY"{print $3}')
    ua_kb=$(printf '%s\n' "$apps_out" | awk -F'\t' '$1=="SUMMARY"{sub("KB=","",$4); print $4}')
    ua_unk=$(printf '%s\n' "$apps_out" | awk -F'\t' '$1=="SUMMARY"{sub("unknown=","",$5); print $5}')
    ua=$(printf '%s\n' "$apps_out" | awk -F'\t' '$1=="APP"&&($2=="kr_security"||$2=="never"||$2=="unused"||$2=="rare"){n++; if(n<=8) printf " %s;", $3}')
    if [ "${ua_n:-0}" -gt 0 ]; then emit WARN space unused_apps "안 쓰는 앱 후보" "${ua_n}개 · $(human "${ua_kb:-0}"):${ua}" "B 등급 — 앱별 승인 후 정리(/optimize-mac 5.5단계)"
    elif [ "${ua_unk:-0}" -gt 0 ]; then emit UNKNOWN space unused_apps "안 쓰는 앱 후보" "사용일을 읽지 못한 앱 ${ua_unk}개" "mac_care_apps.py 결과에서 unknown 행을 본다"
    else emit PASS space unused_apps "안 쓰는 앱 후보" "없음" ""
    fi
  fi
}

# /optimize-mac 보관소 — 옮겨 둔 것이 쌓이면 그것도 공간이다. 비우기는 /optimize-mac 0단계에서 묻는다
ct_dir="${MAC_CARE_ROOT:-$HOME_DIR/.mac-care}/trash"
ck=$(size_kb "$ct_dir")
if [ -z "$ck" ]; then emit PASS space care_trash "/optimize-mac 보관소" "없음" ""
else
  ct_n=$(ls -d "$ct_dir"/*/ 2>/dev/null | wc -l | tr -d ' ')
  if [ "$ck" = "DENIED" ]; then emit UNKNOWN space care_trash "/optimize-mac 보관소" "읽기 거부" ""
  elif [ "$ck" -ge 5242880 ]; then emit WARN space care_trash "/optimize-mac 보관소" "${ct_n}차수 · $(human "$ck")" "다음 /optimize-mac 0단계에서 차수별로 비울지 묻는다 — mac_care_fix.sh status"
  else emit PASS space care_trash "/optimize-mac 보관소" "${ct_n}차수 · $(human "$ck")" ""
  fi
fi

# ─────────────────────────── 2. macOS 기본 방어 ───────────────────────────
fv=$(fdesetup status 2>/dev/null)
case "$fv" in
  *"FileVault is On"*) emit PASS base filevault "디스크 암호화(FileVault)" "켜짐" "" ;;
  *"FileVault is Off"*) emit FAIL base filevault "디스크 암호화(FileVault)" "꺼짐 — 맥을 잃어버리면 파일을 누구나 읽는다" "시스템 설정 > 개인정보 보호 및 보안 > FileVault 켜기" ;;
  *) emit UNKNOWN base filevault "디스크 암호화(FileVault)" "상태 판독 실패: ${fv}" "" ;;
esac

fw=$(/usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate 2>/dev/null)
case "$fw" in
  *enabled*) emit PASS base firewall "방화벽" "켜짐" "" ;;
  *disabled*) emit FAIL base firewall "방화벽" "꺼짐" "시스템 설정 > 네트워크 > 방화벽 켜기" ;;
  *) emit UNKNOWN base firewall "방화벽" "상태 판독 실패" "" ;;
esac

stealth=$(/usr/libexec/ApplicationFirewall/socketfilterfw --getstealthmode 2>/dev/null)
case "$stealth" in
  *"is on"*|*enabled*) emit PASS base stealth "스텔스 모드" "켜짐" "" ;;
  *"is off"*|*disabled*) emit WARN base stealth "스텔스 모드" "꺼짐 — 외부 탐색(ping)에 응답한다" "시스템 설정 > 네트워크 > 방화벽 > 옵션 > 스텔스 모드" ;;
  *) emit UNKNOWN base stealth "스텔스 모드" "상태 판독 실패" "" ;;
esac

sip=$(csrutil status 2>/dev/null)
case "$sip" in
  *enabled.*) emit PASS base sip "시스템 무결성 보호(SIP)" "켜짐" "" ;;
  *disabled*) emit FAIL base sip "시스템 무결성 보호(SIP)" "꺼짐 — 악성코드가 시스템 파일을 바꿀 수 있다" "복구 모드에서 csrutil enable" ;;
  *) emit UNKNOWN base sip "시스템 무결성 보호(SIP)" "상태 판독 실패: ${sip}" "" ;;
esac

gk=$(spctl --status 2>/dev/null)
case "$gk" in
  *"assessments enabled"*) emit PASS base gatekeeper "앱 검증(Gatekeeper)" "켜짐" "" ;;
  *"assessments disabled"*) emit FAIL base gatekeeper "앱 검증(Gatekeeper)" "꺼짐 — 출처 모를 앱이 검사 없이 실행된다" "sudo spctl --master-enable" ;;
  *) emit UNKNOWN base gatekeeper "앱 검증(Gatekeeper)" "상태 판독 실패" "" ;;
esac

al=$(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null)
if [ -n "$al" ]; then emit FAIL base autologin "자동 로그인" "켜짐(${al}) — 전원만 켜면 누구나 들어온다" "시스템 설정 > 사용자 및 그룹 > 자동 로그인 끔"
else emit PASS base autologin "자동 로그인" "꺼짐" ""
fi

guest=$(defaults read /Library/Preferences/com.apple.loginwindow GuestEnabled 2>/dev/null)
if [ "$guest" = "1" ]; then emit WARN base guest "손님 계정" "켜짐" "시스템 설정 > 사용자 및 그룹 > 손님 사용자 끔"
else emit PASS base guest "손님 계정" "꺼짐" ""
fi

sl=$(sysadminctl -screenLock status 2>&1)
case "$sl" in
  *"screenLock delay is immediate"*|*"delay is 0 seconds"*) emit PASS base screenlock "화면 잠금 즉시 암호" "즉시" "" ;;
  *"screenLock is off"*) emit FAIL base screenlock "화면 잠금 즉시 암호" "꺼짐" "시스템 설정 > 잠금 화면 > 암호 요구: 즉시" ;;
  *"screenLock delay is"*) emit WARN base screenlock "화면 잠금 즉시 암호" "$(printf '%s' "$sl" | grep -o 'delay is.*' | head -1)" "시스템 설정 > 잠금 화면 > 암호 요구: 즉시" ;;
  *) emit UNKNOWN base screenlock "화면 잠금 즉시 암호" "판독 실패(관리자 인증 필요할 수 있음)" "시스템 설정 > 잠금 화면에서 직접 확인" ;;
esac

au=$(defaults read /Library/Preferences/com.apple.SoftwareUpdate AutomaticallyInstallMacOSUpdates 2>/dev/null)
cr=$(defaults read /Library/Preferences/com.apple.SoftwareUpdate CriticalUpdateInstall 2>/dev/null)
if [ "$cr" = "0" ]; then emit FAIL base auto_security "보안 대응 자동 설치" "꺼짐" "시스템 설정 > 일반 > 소프트웨어 업데이트 > 자동 업데이트 > 보안 대응 켜기"
elif [ "$au" = "1" ]; then emit PASS base auto_security "보안 대응 자동 설치" "켜짐(macOS 업데이트 자동 설치 포함)" ""
else emit PASS base auto_security "보안 대응 자동 설치" "기본값(켜짐) · macOS 업데이트 자동 설치는 꺼짐" ""
fi

if [ $QUICK -eq 1 ]; then
  emit UNKNOWN base os_update "대기 중인 OS 업데이트" "--quick 로 생략" ""
else
  su=$(run_to 90 softwareupdate -l 2>&1); rc=$?
  if [ $rc -ne 0 ] && [ -z "$su" ]; then emit UNKNOWN base os_update "대기 중인 OS 업데이트" "조회 실패·시간 초과" "시스템 설정 > 일반 > 소프트웨어 업데이트"
  elif printf '%s' "$su" | grep -q 'No new software available'; then emit PASS base os_update "대기 중인 OS 업데이트" "최신 ($(sw_vers -productVersion))" ""
  elif printf '%s' "$su" | grep -q '\* Label:'; then
    labels=$(printf '%s' "$su" | grep '\* Label:' | sed 's/.*Label: //')
    cur_major=$(sw_vers -productVersion | cut -d. -f1)
    # 「macOS <다른 주 버전>」 만 남았으면 새 버전 업그레이드일 뿐 — 보안 패치 누락이 아니다
    patches=$(printf '%s\n' "$labels" | grep -vE "^macOS [^0-9]*[0-9]" ; printf '%s\n' "$labels" | grep -E "^macOS [^0-9]*${cur_major}\.")
    if [ -n "$(printf '%s' "$patches" | tr -d '[:space:]')" ]; then
      emit FAIL base os_update "대기 중인 OS 업데이트" "보안·버그 수정: $(printf '%s' "$patches" | grep . | tr '\n' ';')" "시스템 설정 > 일반 > 소프트웨어 업데이트"
    else
      emit WARN base os_update "대기 중인 OS 업데이트" "새 주 버전만 대기: $(printf '%s' "$labels" | tr '\n' ';')(현재 $(sw_vers -productVersion))" "급하지 않다 — 쓰는 앱 호환을 확인한 뒤 업그레이드"
    fi
  else emit UNKNOWN base os_update "대기 중인 OS 업데이트" "결과 판독 실패" "시스템 설정 > 일반 > 소프트웨어 업데이트"
  fi
fi

# ─────────────────────────── 3. 몰래 실행되는 항목 ───────────────────────────
# 외부에 열린 포트(루프백 제외). netstat 은 sudo 없이 모든 소켓을 보여 준다.
open_ports=$(netstat -anv -p tcp 2>/dev/null | awk '$6=="LISTEN" && $4 !~ /^127\./ && $4 !~ /^::1/ {print $4}' | sed 's/.*[.:]//' | sort -un | tr '\n' ' ')
if [ -z "$open_ports" ]; then emit PASS persist open_ports "외부에 열린 포트" "없음" ""
else
  risky=""
  for p in $open_ports; do
    case "$p" in 22) risky="$risky 22(SSH원격로그인)";; 445) risky="$risky 445(파일공유)";; 5900) risky="$risky 5900(화면공유)";; 3283) risky="$risky 3283(원격관리)";; 548) risky="$risky 548(AFP)";; 5000|7000) risky="$risky $p(AirPlay수신)";; esac
  done
  names=$(lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | awk 'NR>1 && $9 !~ /^127\./ && $9 !~ /^\[::1\]/ {print $1"@"$9}' | sort -u | head -15 | tr '\n' ' ')
  emit WARN persist open_ports "외부에 열린 포트" "포트: ${open_ports}| 공유 서비스:${risky:- 없음} | 내 프로세스: ${names:-판독 불가}" "안 쓰는 공유는 시스템 설정 > 일반 > 공유에서 끄기 · 개발 서버는 127.0.0.1 로 바인딩"
fi

# LaunchAgents/Daemons: 실행 파일이 없거나 서명이 없으면 WARN
check_launch_dir() {  # dir id title
  local dir="$1" bad="" total=0 plist prog
  [ -d "$dir" ] || { emit PASS persist "$2" "$3" "폴더 없음" ""; return; }
  for plist in "$dir"/*.plist; do
    [ -e "$plist" ] || continue
    total=$((total + 1))
    prog=$(/usr/libexec/PlistBuddy -c 'Print :Program' "$plist" 2>/dev/null)
    [ -z "$prog" ] && prog=$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$plist" 2>/dev/null)
    if [ -z "$prog" ]; then
      # 내용이 빈 plist 는 아무것도 실행하지 않는다(예: 비활성화된 업데이터 자리표시자)
      [ "$(plutil -p "$plist" 2>/dev/null | tr -d ' \n')" = "{}" ] && continue
      bad="$bad $(basename "$plist")(판독불가);"; continue
    fi
    if [ ! -e "$prog" ]; then bad="$bad $(basename "$plist")(실행파일 없음: $prog);"; continue; fi
    case "$prog" in /bin/*|/usr/bin/*|/usr/sbin/*|/sbin/*|/System/*) continue;; esac
    # 스크립트(sh·python 등)는 서명이 없는 게 정상 — 내용 확인이 필요하다는 뜻으로 표시만
    if ! codesign -v "$prog" >/dev/null 2>&1; then
      if head -c 2 "$prog" 2>/dev/null | grep -q '#!'; then bad="$bad $(basename "$plist")(스크립트: ${prog/#$HOME_DIR/~});"
      else bad="$bad $(basename "$plist")(서명 없음: ${prog/#$HOME_DIR/~});"; fi
    fi
  done
  if [ -n "$bad" ]; then emit WARN persist "$2" "$3" "${total}개 중 확인 필요:${bad}" "모르는 항목이면 제작사 확인 — 지울 땐 launchctl bootout 후 plist 제거"
  else emit PASS persist "$2" "$3" "${total}개 모두 서명된 실행 파일" ""
  fi
}
check_launch_dir "$HOME_DIR/Library/LaunchAgents" user_agents "자동 실행 서비스(내 계정)"
check_launch_dir "/Library/LaunchAgents" sys_agents "자동 실행 서비스(모든 사용자)"
check_launch_dir "/Library/LaunchDaemons" sys_daemons "백그라운드 데몬(관리자 권한)"

# 로그인 항목은 sudo(sfltool) 또는 자동화 권한 창이 필요하다 — 창을 띄우지 않으려고 판정하지 않는다.
emit UNKNOWN persist login_items "로그인 항목" "자동 판독 불가(권한 창이 뜨는 방식만 있음)" "시스템 설정 > 일반 > 로그인 항목 및 확장 프로그램에서 직접 확인"

ct=$(crontab -l 2>/dev/null | grep -v '^\s*#' | grep -c .)
if [ "$ct" -gt 0 ]; then emit WARN persist crontab "cron 예약 작업" "${ct}줄 — 내가 등록한 것인지 확인" "crontab -l 로 확인"
else emit PASS persist crontab "cron 예약 작업" "없음" ""
fi

if [ $QUICK -eq 1 ]; then
  emit UNKNOWN persist app_sign "서명 없는 앱(/Applications)" "--quick 로 생략" ""
else
  unsigned=""; napps=0
  for app in /Applications/*.app; do
    [ -d "$app" ] || continue; napps=$((napps + 1))
    run_to 20 codesign -v "$app" >/dev/null 2>&1 || unsigned="$unsigned $(basename "$app");"
  done
  if [ -n "$unsigned" ]; then emit WARN persist app_sign "서명 없는·변조된 앱(/Applications)" "${napps}개 중:${unsigned}" "출처를 확인하고, 모르면 삭제 후 공식 사이트에서 다시 설치"
  else emit PASS persist app_sign "서명 없는·변조된 앱(/Applications)" "${napps}개 모두 정상" ""
  fi
fi


# ─────────────── 3b. 몰래 실행 (v2 추가) ───────────────
# 지운 앱이 남긴 자동 실행 설정 — 실행 파일이 없는 plist. B 등급(plist 를 보관소로)
oa=""; oa_n=0
for plist in "$HOME_DIR"/Library/LaunchAgents/*.plist; do
  [ -e "$plist" ] || continue
  prog=$(/usr/libexec/PlistBuddy -c 'Print :Program' "$plist" 2>/dev/null)
  [ -z "$prog" ] && prog=$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$plist" 2>/dev/null)
  [ -n "$prog" ] || continue
  case "$prog" in /*) [ -e "$prog" ] || { oa_n=$((oa_n + 1)); oa="$oa $(basename "$plist");"; } ;; esac
done
if [ "$oa_n" -gt 0 ]; then emit WARN persist orphan_agents "지운 앱이 남긴 자동 실행 설정" "${oa_n}개:${oa}" "B 등급 — launchctl bootout gui/\$(id -u)/<라벨> 뒤 mac_care_fix.sh apply --grade B orphan_agents <plist>"
else emit PASS persist orphan_agents "지운 앱이 남긴 자동 실행 설정" "없음" ""
fi

# 민감 권한을 받은 앱 — 전체 디스크·화면 녹화·손쉬운 사용·입력 감시는 시스템 DB, 카메라·마이크·자동화는 사용자 DB 에 있다.
# 애플 외 앱이 있으면 WARN(확인용, 위험 단정 아님). C 등급. 시스템 DB 는 터미널에 전체 디스크 접근 권한이 있어야 읽힌다
tcc_sys="/Library/Application Support/com.apple.TCC/TCC.db"
tcc_usr="$HOME_DIR/Library/Application Support/com.apple.TCC/TCC.db"
tcc_q="select service, client from access where auth_value=2 and service in (%s)"
if ! command -v sqlite3 >/dev/null 2>&1; then emit UNKNOWN persist tcc_grants "민감 권한을 받은 앱(애플 외)" "sqlite3 없음" ""
else
  tcc_sys_out=$(sqlite3 -separator '	' "$tcc_sys" "$(printf "$tcc_q" "'kTCCServiceSystemPolicyAllFiles','kTCCServiceScreenCapture','kTCCServiceAccessibility','kTCCServiceListenEvent'")" 2>/dev/null); sys_rc=$?
  tcc_usr_out=$(sqlite3 -separator '	' "$tcc_usr" "$(printf "$tcc_q" "'kTCCServiceCamera','kTCCServiceMicrophone','kTCCServiceAppleEvents'")" 2>/dev/null); usr_rc=$?
  tcc_non=$(printf '%s\n%s\n' "$tcc_sys_out" "$tcc_usr_out" | awk -F'\t' 'NF==2 && $2 !~ /^com\.apple\./ {gsub("kTCCService","",$1); gsub("SystemPolicy","",$1); print $1"="$2}' | sort -u)
  tcc_n=$(printf '%s' "$tcc_non" | grep -c .)
  note=""; [ $sys_rc -ne 0 ] && note=" · 시스템 DB 읽기 거부(전체 디스크·화면 녹화·손쉬운 사용은 못 봄)"
  if [ $sys_rc -ne 0 ] && [ $usr_rc -ne 0 ]; then emit UNKNOWN persist tcc_grants "민감 권한을 받은 앱(애플 외)" "권한 DB 읽기 거부(터미널에 전체 디스크 접근 권한 필요)" "시스템 설정 > 개인정보 보호 및 보안에서 직접 확인"
  elif [ "$tcc_n" -gt 0 ]; then emit WARN persist tcc_grants "민감 권한을 받은 앱(애플 외)" "${tcc_n}건: $(printf '%s\n' "$tcc_non" | head -14 | tr '\n' ';')${note}" "안 쓰는 앱의 권한은 시스템 설정 > 개인정보 보호 및 보안에서 끄기"
  else emit PASS persist tcc_grants "민감 권한을 받은 앱(애플 외)" "없음${note}" ""
  fi
fi

# 브라우저 확장 프로그램 — 많을수록 느리고, 확장 하나가 모든 페이지를 읽는다. C 등급
ext_n=0; ext_names=""
for prof in "$HOME_DIR/Library/Application Support/Google/Chrome/Default" "$HOME_DIR/Library/Application Support/Google/Chrome/Profile "*; do
  [ -d "$prof/Extensions" ] || continue
  for e in "$prof"/Extensions/*/; do
    [ -d "$e" ] || continue; id=$(basename "$e"); [ "$id" = "Temp" ] && continue
    ext_n=$((ext_n + 1))
    mf=$(ls "$e"*/manifest.json 2>/dev/null | head -1)
    nm=$( [ -n "$mf" ] && grep -o '"name"[[:space:]]*:[[:space:]]*"[^"]*"' "$mf" | head -1 | sed 's/.*: *"//; s/"$//')
    case "$nm" in ""|__MSG_*) nm="${id:0:8}";; esac
    [ $ext_n -le 15 ] && ext_names="$ext_names $nm;"
  done
done
if [ "$ext_n" -ge 10 ]; then emit WARN persist browser_ext "크롬 확장 프로그램" "${ext_n}개:${ext_names}" "chrome://extensions 에서 안 쓰는 것 제거"
elif [ "$ext_n" -gt 0 ]; then emit PASS persist browser_ext "크롬 확장 프로그램" "${ext_n}개:${ext_names}" ""
else emit PASS persist browser_ext "크롬 확장 프로그램" "크롬 없음 또는 0개" ""
fi

# ─────────────────────────── 4. 비밀 정보 노출 ───────────────────────────
perm() { stat -f '%Lp' "$1" 2>/dev/null; }

hp=$(perm "$HOME_DIR")
case "$hp" in
  700|750|710) emit PASS secret home_perm "홈 폴더 권한" "$hp(다른 사용자 접근 불가)" "" ;;
  "") emit UNKNOWN secret home_perm "홈 폴더 권한" "판독 실패" "" ;;
  *) emit WARN secret home_perm "홈 폴더 권한" "$hp(다른 사용자가 목록을 볼 수 있다)" "chmod 700 ~" ;;
esac

if [ -d "$HOME_DIR/.ssh" ]; then
  sp=$(perm "$HOME_DIR/.ssh"); issues=""; nopass=""
  [ "$sp" != "700" ] && issues="$issues ~/.ssh=$sp(700 이어야 함);"
  for k in "$HOME_DIR"/.ssh/*; do
    [ -f "$k" ] || continue
    head -1 "$k" 2>/dev/null | grep -q 'PRIVATE KEY' || continue
    kp=$(perm "$k")
    [ "$kp" != "600" ] && [ "$kp" != "400" ] && issues="$issues $(basename "$k")=$kp(600 이어야 함);"
    # 빈 암호로 열리면 암호 없는 키다(공개키만 /dev/null 로 버린다)
    ssh-keygen -y -P "" -f "$k" >/dev/null 2>&1 && nopass="$nopass $(basename "$k")"
  done
  if [ -n "$issues" ]; then emit FAIL secret ssh_perm "SSH 키 권한" "$issues" "chmod 700 ~/.ssh && chmod 600 ~/.ssh/<키>"
  else emit PASS secret ssh_perm "SSH 키 권한" "정상" ""
  fi
  if [ -n "$nopass" ]; then emit WARN secret ssh_nopass "암호 없는 SSH 키" "$nopass" "ssh-keygen -p -f ~/.ssh/<키> 로 암호 추가 + 키체인 연동(UseKeychain yes)"
  else emit PASS secret ssh_nopass "암호 없는 SSH 키" "없음" ""
  fi
else
  emit PASS secret ssh_perm "SSH 키 권한" "~/.ssh 없음" ""
fi

cred_files=".aws/credentials .netrc .npmrc .pypirc .docker/config.json .config/gh/hosts.yml .git-credentials"
loose=""
for f in $cred_files; do
  p="$HOME_DIR/$f"; [ -f "$p" ] || continue
  fp=$(perm "$p")
  case "$fp" in 600|400) ;; *) loose="$loose ~/$f=$fp;";; esac
done
[ -f "$HOME_DIR/.git-credentials" ] && loose="$loose ~/.git-credentials(토큰을 평문 저장 — osxkeychain 헬퍼 권장);"
if [ -n "$loose" ]; then emit WARN secret cred_files "인증 파일 권한" "$loose" "chmod 600 <파일>"
else emit PASS secret cred_files "인증 파일 권한" "정상(또는 없음)" ""
fi

# 셸 설정 파일에 값이 박힌 비밀 — 변수명만 출력
rc_hits=""
for rc in .zshrc .zprofile .zshenv .bashrc .bash_profile .profile; do
  p="$HOME_DIR/$rc"; [ -f "$p" ] || continue
  vars=$(grep -E '^\s*export\s+[A-Za-z_]*(KEY|TOKEN|SECRET|PASSWORD|PASSWD)[A-Za-z_]*=' "$p" 2>/dev/null \
         | grep -vE '=\s*["'"'"']?\$' | sed -E 's/^\s*export\s+([A-Za-z_]+)=.*/\1/' | sort -u | tr '\n' ',')
  [ -n "$vars" ] && rc_hits="$rc_hits ~/$rc: ${vars%,};"
done
if [ -n "$rc_hits" ]; then emit WARN secret rc_secrets "셸 설정에 박힌 비밀 값" "$rc_hits" "값을 .env 등 별도 파일(권한 600)로 옮기고 셸 설정에서는 불러오기만"
else emit PASS secret rc_secrets "셸 설정에 박힌 비밀 값" "없음" ""
fi

# 셸 기록 속 비밀 — 건수만
hist_hits=""
for h in .zsh_history .bash_history; do
  p="$HOME_DIR/$h"; [ -f "$p" ] || continue
  n=$(LC_ALL=C grep -aEc '(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|xox[bpa]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}|(password|passwd|token|secret)[=:][^ ]{6,})' "$p" 2>/dev/null)
  [ "${n:-0}" -gt 0 ] && hist_hits="$hist_hits ~/$h: ${n}줄;"
done
if [ -n "$hist_hits" ]; then emit FAIL secret history "셸 기록에 남은 비밀" "$hist_hits" "해당 키는 폐기·재발급하고 기록에서 그 줄 삭제 · 앞으로는 명령 앞에 공백(HIST_IGNORE_SPACE)"
else emit PASS secret history "셸 기록에 남은 비밀" "없음" ""
fi

# .env 파일 — git 이 추적하는 파일을 내용(변수 이름만)과 원격 연결 여부로 나눈다
#   원격 있는 저장소의 비밀 = FAIL(이미 밖으로 나갔을 수 있다)
#   원격 없는 저장소의 비밀 = WARN(아직 이 맥 안) · 공개용 값만 = WARN · 무시 목록 누락 = WARN
# 공개용 접두사: 빌드 때 앱에 그대로 실려 누구나 볼 수 있도록 설계된 값
PUBLIC_ENV_RE='^(EXPO_PUBLIC_|NEXT_PUBLIC_)'
if [ $QUICK -eq 1 ]; then
  emit UNKNOWN secret env_files ".env 파일 노출" "--quick 로 생략" ""
else
  pushed=""; local_only=""; public_only=""; unignored=""; nenv=0
  while IFS= read -r e; do
    nenv=$((nenv + 1)); d=$(dirname "$e"); b=$(basename "$e"); short="${e/#$HOME_DIR/~}"
    git -C "$d" rev-parse --is-inside-work-tree >/dev/null 2>&1 || continue
    if git -C "$d" ls-files --error-unmatch "$b" >/dev/null 2>&1; then
      # 값은 읽지 않는다 — 「이름=」 앞부분만 뽑는다
      secret_names=$(grep -oE '^[[:space:]]*(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*=' "$e" 2>/dev/null \
                     | sed -E 's/^[[:space:]]*(export[[:space:]]+)?//; s/=$//' | grep -vE "$PUBLIC_ENV_RE" | sort -u | tr '\n' ',')
      if [ -z "$secret_names" ]; then public_only="$public_only $short;"
      elif [ -n "$(git -C "$d" remote 2>/dev/null)" ]; then pushed="$pushed $short(${secret_names%,});"
      else local_only="$local_only $short(${secret_names%,});"
      fi
    elif ! git -C "$d" check-ignore -q "$b" 2>/dev/null; then unignored="$unignored $short;"
    fi
  done < <(run_to 180 find "$HOME_DIR" -maxdepth 7 \( -path "$HOME_DIR/Library" -o -path "$HOME_DIR/.Trash" -o -name node_modules -o -name .git \) -prune -o -type f -name '.env*' ! -name '*.example' ! -name '*.sample' ! -name '*.template' -print 2>/dev/null)
  detail=""
  [ -n "$pushed" ]      && detail="$detail 원격 저장소에 연결됨:${pushed}"
  [ -n "$local_only" ]  && detail="$detail | 원격 없음(아직 이 맥 안):${local_only}"
  [ -n "$public_only" ] && detail="$detail | 공개용 값만:${public_only}"
  [ -n "$unignored" ]   && detail="$detail | 무시 목록(.gitignore)에 없음:${unignored}"
  detail="${detail# | }"; detail="${detail# }"
  if [ -n "$pushed" ]; then
    emit FAIL secret env_files ".env 파일 노출" "$detail" "키 폐기·재발급 → git rm --cached → .gitignore 등재 (이미 올라간 기록은 남으므로 폐기가 먼저)"
  elif [ -n "$local_only$public_only$unignored" ]; then
    emit WARN secret env_files ".env 파일 노출" "$detail" "비밀이 든 파일은 원격에 올리기 전에 git rm --cached + .gitignore 등재 · 공개용 값만이면 의도된 것인지 확인"
  else
    emit PASS secret env_files ".env 파일 노출" "${nenv}개 모두 git 밖이거나 무시됨" ""
  fi
fi

# ─────────────────────────── 5. 개발 도구 취약점 ───────────────────────────
if command -v brew >/dev/null 2>&1; then
  if [ $QUICK -eq 1 ]; then emit UNKNOWN devtool brew "Homebrew 오래된 패키지" "--quick 로 생략" ""
  else
    bo=$(HOMEBREW_NO_AUTO_UPDATE=1 run_to 120 brew outdated --quiet 2>/dev/null); rc=$?
    n=$(printf '%s' "$bo" | grep -c .)
    if [ $rc -ne 0 ]; then emit UNKNOWN devtool brew "Homebrew 오래된 패키지" "조회 실패" "brew update && brew outdated"
    elif [ "$n" -gt 0 ]; then emit WARN devtool brew "Homebrew 오래된 패키지" "${n}개: $(printf '%s' "$bo" | head -15 | tr '\n' ' ')" "보고만 — 올릴지는 사용자 판단(P4: 프로젝트가 쓰는 버전이 바뀔 수 있다). 올린다면 brew upgrade <패키지> 로 하나씩"
    else emit PASS devtool brew "Homebrew 오래된 패키지" "없음(마지막 brew update 기준)" ""
    fi
  fi
else emit PASS devtool brew "Homebrew 오래된 패키지" "brew 없음" ""
fi

if command -v npm >/dev/null 2>&1; then
  if [ $QUICK -eq 1 ]; then emit UNKNOWN devtool npm_global "npm 전역 패키지" "--quick 로 생략" ""
  else
    no=$(run_to 90 npm -g outdated --parseable 2>/dev/null | awk -F: '{print $3}' | sed 's/@[^@]*$//' | sort -u)
    n=$(printf '%s' "$no" | grep -c .)
    if [ "$n" -gt 0 ]; then emit WARN devtool npm_global "npm 전역 패키지" "오래된 ${n}개: $(printf '%s' "$no" | tr '\n' ' ')" "보고만 — 올릴지는 사용자 판단(P4). npm -g update <패키지> 로 하나씩"
    else emit PASS devtool npm_global "npm 전역 패키지" "최신(또는 조회 실패 없음)" ""
    fi
  fi
fi

# 알려진 취약점(CVE) 검사는 전용 도구가 있어야 한다 — 없으면 모름.
if command -v osv-scanner >/dev/null 2>&1 || command -v pip-audit >/dev/null 2>&1; then
  emit PASS devtool cve_tool "취약점(CVE) 검사 도구" "$(command -v osv-scanner pip-audit 2>/dev/null | xargs -n1 basename | tr '\n' ' ')있음 — /optimize-mac 가 추가로 돌린다" ""
else
  emit UNKNOWN devtool cve_tool "취약점(CVE) 검사 도구" "osv-scanner·pip-audit 없음 — 오래됨만 알 뿐 취약 여부는 모른다" "brew install osv-scanner (설치는 사용자 판단)"
fi


# ─────────────── 6. 속도 (v2 추가 — 측정 가능한 것만) ───────────────
mp=$(memory_pressure 2>/dev/null | awk '/free percentage/{gsub("%","",$NF); print $NF}')
if [ -z "$mp" ]; then emit UNKNOWN speed mem_pressure "메모리 여유율" "memory_pressure 판독 실패" ""
elif [ "$mp" -lt 20 ]; then emit WARN speed mem_pressure "메모리 여유율" "${mp}% — 압박 상태" "메모리를 많이 쓰는 앱(활성 상태 보기 > 메모리)을 닫거나 재시동"
else emit PASS speed mem_pressure "메모리 여유율" "${mp}%" ""
fi

sw=$(sysctl -n vm.swapusage 2>/dev/null | sed -n 's/.*used = \([0-9.]*\)M.*/\1/p')
if [ -z "$sw" ]; then emit UNKNOWN speed swap_used "스왑(디스크를 메모리처럼 쓴 양)" "판독 실패" ""
elif [ "${sw%.*}" -ge 4096 ]; then emit WARN speed swap_used "스왑(디스크를 메모리처럼 쓴 양)" "${sw}MB" "4GB 이상 — 메모리가 모자라 디스크를 쓰고 있다. 앱 정리 또는 재시동"
else emit PASS speed swap_used "스왑(디스크를 메모리처럼 쓴 양)" "${sw}MB" ""
fi

# 5분 넘게 떠 있으면서 CPU 20% 이상인 프로세스 — 정체는 Claude 가 해석한다
hogs=$(ps -Ao pcpu,etime,comm -r 2>/dev/null | awk 'NR>1 && $1>=20 {
  e=$2; long=0
  if (e ~ /-/) long=1; else { n=split(e,a,":"); if (n==3) long=1; else if (n==2 && a[1]>=5) long=1 }
  if (long) { c=$3; sub(".*/","",c); printf "%s(%.0f%%,%s);", c, $1, e } }' | head -c 400)
if [ -n "$hogs" ]; then emit WARN speed hog_procs "오래 떠서 CPU 를 많이 쓰는 프로세스" "$hogs" "정체를 확인하고 필요 없으면 종료 — 활성 상태 보기"
else emit PASS speed hog_procs "오래 떠서 CPU 를 많이 쓰는 프로세스" "없음" ""
fi

sc_user=$(ls "$HOME_DIR"/Library/LaunchAgents/*.plist 2>/dev/null | wc -l | tr -d ' ')
sc_sys=$(ls /Library/LaunchAgents/*.plist 2>/dev/null | wc -l | tr -d ' ')
sc=$((sc_user + sc_sys))
if [ "$sc" -ge 15 ]; then emit WARN speed startup_count "로그인 때 자동으로 뜨는 것(개수)" "${sc}개(내 계정 ${sc_user} + 모든 사용자 ${sc_sys}) · 로그인 항목은 별도 — 시스템 설정에서 확인" "안 쓰는 것부터 끄기 — 시스템 설정 > 일반 > 로그인 항목 및 확장 프로그램"
else emit PASS speed startup_count "로그인 때 자동으로 뜨는 것(개수)" "${sc}개(내 계정 ${sc_user} + 모든 사용자 ${sc_sys})" ""
fi

# Spotlight 제외 목록은 관리자 권한이 있어야 읽힌다 — 모름으로 둔다
emit UNKNOWN speed spotlight_excl "Spotlight 색인 제외 목록(코드 폴더 제외 여부)" "관리자 권한 필요 — 자동 판독 안 함" "시스템 설정 > Spotlight > 검색 개인 정보 보호에 ~/coding 추가(node_modules 색인이 디스크·CPU 를 먹는다)"

bt=$(sysctl -n kern.boottime 2>/dev/null | sed -n 's/^{ sec = \([0-9]*\),.*/\1/p')
if [ -z "$bt" ]; then emit UNKNOWN speed uptime_days "마지막 재시동 뒤 지난 날" "판독 실패" ""
else
  ud=$(( ( $(date +%s) - bt ) / 86400 ))
  if [ "$ud" -ge 7 ]; then emit WARN speed uptime_days "마지막 재시동 뒤 지난 날" "${ud}일" "재시동 — 쌓인 메모리·임시 파일이 정리된다"
  else emit PASS speed uptime_days "마지막 재시동 뒤 지난 날" "${ud}일" ""
  fi
fi

# ─────────────── 7. 건강 (v2 추가 — 측정만) ───────────────
pw=$(run_to 30 system_profiler SPPowerDataType 2>/dev/null)
if [ -z "$pw" ]; then emit UNKNOWN health battery "배터리 상태" "system_profiler 실패" ""
elif ! printf '%s' "$pw" | grep -q 'Cycle Count'; then emit PASS health battery "배터리 상태" "배터리 없음(데스크탑)" ""
else
  cyc=$(printf '%s' "$pw" | awk -F': ' '/Cycle Count/{print $2; exit}')
  cond=$(printf '%s' "$pw" | awk -F': ' '/Condition/{print $2; exit}')
  cap=$(printf '%s' "$pw" | awk -F': ' '/Maximum Capacity/{gsub("%","",$2); print $2; exit}')
  if [ "$cond" != "Normal" ] || [ "${cap:-100}" -lt 80 ]; then emit WARN health battery "배터리 상태" "${cyc}회 · 최대 용량 ${cap}% · ${cond}" "80% 미만이거나 Normal 이 아니면 배터리 교체 검토(Apple 서비스)"
  else emit PASS health battery "배터리 상태" "${cyc}회 · 최대 용량 ${cap}% · ${cond}" ""
  fi
fi

sm=$(diskutil info disk0 2>/dev/null | awk -F': *' '/SMART Status/{print $2; exit}')
case "$sm" in
  Verified) emit PASS health disk_smart "디스크 자가진단(SMART)" "Verified" "" ;;
  "") emit UNKNOWN health disk_smart "디스크 자가진단(SMART)" "판독 실패" "" ;;
  "Not Supported") emit UNKNOWN health disk_smart "디스크 자가진단(SMART)" "지원 안 함" "" ;;
  *) emit FAIL health disk_smart "디스크 자가진단(SMART)" "$sm — 디스크 이상 신호" "지금 바로 백업하고 Apple 서비스 문의" ;;
esac

tmd=$(tmutil destinationinfo 2>&1)
if printf '%s' "$tmd" | grep -q 'No destinations configured'; then
  emit FAIL health tm_backup "Time Machine 백업" "백업 목적지 없음 — 디스크가 죽으면 전부 잃는다" "외장 디스크나 NAS 를 연결하고 시스템 설정 > 일반 > Time Machine 에서 추가"
else
  lb=$(tmutil latestbackup 2>/dev/null | tail -1)
  lbd=$(basename "$lb" 2>/dev/null | sed -n 's/^\([0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\}\)-.*/\1/p')
  if [ -z "$lbd" ]; then emit UNKNOWN health tm_backup "Time Machine 백업" "목적지는 있으나 마지막 백업 시각 판독 실패(디스크 미연결?)" "시스템 설정 > 일반 > Time Machine 에서 마지막 백업 확인"
  else
    lbs=$(date -j -f %Y-%m-%d "$lbd" +%s 2>/dev/null); ago=$(( ( $(date +%s) - ${lbs:-0} ) / 86400 ))
    if [ "$ago" -ge 7 ]; then emit WARN health tm_backup "Time Machine 백업" "마지막 백업 ${ago}일 전($lbd)" "백업 디스크를 연결해 백업"
    else emit PASS health tm_backup "Time Machine 백업" "마지막 백업 ${ago}일 전($lbd)" ""
    fi
  fi
fi

# ─────────────── 5b. 개발 환경 (v2 추가 — C 등급, P4: 보고만) ───────────────
pys=$(ls /opt/homebrew/bin/python3.[0-9]* /usr/local/bin/python3.[0-9]* 2>/dev/null | grep -v -- '-config' | wc -l | tr -d ' ')
mgrs=""
for t in pyenv mise asdf conda uv volta fnm; do command -v "$t" >/dev/null 2>&1 && mgrs="$mgrs $t"; done
[ -d "$HOME_DIR/.nvm" ] && mgrs="$mgrs nvm"
mg_n=$(printf '%s' "$mgrs" | wc -w | tr -d ' ')
if [ "$pys" -ge 3 ] || [ "$mg_n" -ge 2 ]; then emit WARN devtool py_multi "Python·버전 관리자 중복" "brew Python ${pys}판 · 관리자 ${mg_n}개:${mgrs:- 없음}" "보고만(P4) — 어느 프로젝트가 무엇을 쓰는지 확인 전에는 지우지 않는다"
else emit PASS devtool py_multi "Python·버전 관리자 중복" "brew Python ${pys}판 · 관리자 ${mg_n}개:${mgrs:- 없음}" ""
fi

xn=$(ls -d /Applications/Xcode*.app 2>/dev/null | wc -l | tr -d ' ')
if [ "$xn" -ge 2 ]; then emit WARN devtool xcode_multi "Xcode 여러 판" "${xn}개: $(ls -d /Applications/Xcode*.app | xargs -n1 basename | tr '\n' ' ')" "보고만(P4) — 쓰는 판을 확인한 뒤 옛 판은 사용자가 직접 삭제(각 10GB 이상)"
else emit PASS devtool xcode_multi "Xcode 여러 판" "${xn}개" ""
fi

# ─────────────────────────── 종료 ───────────────────────────
echo "# summary FAIL=$N_FAIL UNKNOWN=$N_UNKNOWN quick=$QUICK" >&2
if [ $N_FAIL -gt 0 ]; then exit 1; elif [ $N_UNKNOWN -gt 0 ]; then exit 2; else exit 0; fi
