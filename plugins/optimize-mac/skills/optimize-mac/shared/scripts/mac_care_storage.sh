#!/bin/bash
# mac_care_storage.sh — 디스크 사용량을 macOS 「저장 공간」 화면과 같은 분류로 잰다(읽기 전용 · 근사치).
#   분류: documents(문서) apps(응용 프로그램) photos(사진) developer(개발자) music(음악 생성)
#         care(optimize-mac 보관소) macos(macOS 시스템 볼륨) system(시스템 데이터 = 나머지)
#   출력(탭): KEY  KB  DETAIL        · 마지막에 used/total(데이터 볼륨 기준)
#   근사치다 — macOS 의 분류 알고리즘은 공개돼 있지 않다. 시스템 데이터는 「쓴 양 − 나머지 분류 합」으로 둔다(스냅샷·퍼지 가능 공간 포함).
#   소요: 홈 폴더 전체를 한 번 훑는다(사진 보관함·node_modules 가 많으면 3~6분).
HOME_DIR="$HOME"
sum_kb() { local t=0 k; for p in "$@"; do [ -e "$p" ] || continue; k=$(du -skx "$p" 2>/dev/null | awk '{print $1}'); t=$((t + ${k:-0})); done; echo $t; }

used_kb=$(df -k /System/Volumes/Data 2>/dev/null | awk 'NR==2{print $3}'); [ -n "$used_kb" ] || used_kb=$(df -k / | awk 'NR==2{print $3}')
total_kb=$(df -k /System/Volumes/Data 2>/dev/null | awk 'NR==2{print $2}'); [ -n "$total_kb" ] || total_kb=$(df -k / | awk 'NR==2{print $2}')
macos_kb=$(df -k / | awk 'NR==2{print $3}')

# 홈의 1단계 항목을 한 번씩 재서 분류한다(홈 전체 1회 순회)
docs=0; dev=0; photos=0; apps_home=0; lib=0; care=0; docs_detail=""; dev_detail=""
while IFS=$'\t' read -r k p; do
  [ -n "$k" ] || continue; b=$(basename "$p")
  case "$b" in
    Library) lib=$k ;;
    Pictures) photos=$k ;;
    Applications) apps_home=$k ;;
    .mac-care) care=$k ;;
    .android|.gradle|.npm|.cache|.cargo|.rustup|.pyenv|.espressif|.pub-cache|.m2|.cocoapods|.nvm|.bun|.docker|.local|.flutter|.swiftpm|.konan|.ollama) dev=$((dev + k)); dev_detail="$dev_detail $b=$k;" ;;
    .Trash) dev=$dev ;;  # 휴지통은 시스템 데이터로 남긴다(분류 밖)
    *) docs=$((docs + k)); [ "$k" -ge 1048576 ] && docs_detail="$docs_detail $b=$k;" ;;
  esac
done < <(du -skx "$HOME_DIR"/* "$HOME_DIR"/.[!.]* 2>/dev/null)

# Library 안에서 개발자·음악 몫을 떼어 낸다
lib_dev=$(sum_kb "$HOME_DIR/Library/Developer" "$HOME_DIR/Library/Android")
lib_music=$(sum_kb "$HOME_DIR/Library/Application Support/GarageBand" "$HOME_DIR/Library/Application Support/Logic" "$HOME_DIR/Library/Audio")
dev=$((dev + lib_dev)); dev_detail="$dev_detail Library/Developer+Android=$lib_dev;"
sys_music=$(sum_kb "/Library/Application Support/GarageBand" "/Library/Application Support/Logic" "/Library/Audio/Apple Loops")
music=$((lib_music + sys_music))
apps=$(( $(sum_kb /Applications) + apps_home ))
lib_rest=$((lib - lib_dev - lib_music)); [ $lib_rest -lt 0 ] && lib_rest=0
lib_caches=$(sum_kb "$HOME_DIR/Library/Caches"); lib_containers=$(sum_kb "$HOME_DIR/Library/Containers" "$HOME_DIR/Library/Group Containers"); lib_mail=$(sum_kb "$HOME_DIR/Library/Mail"); lib_msgs=$(sum_kb "$HOME_DIR/Library/Messages")
brew_kb=$(sum_kb /opt/homebrew /usr/local)

known=$((docs + apps + photos + dev + music + care + macos_kb))
system=$((used_kb - known)); [ $system -lt 0 ] && system=0

printf 'documents\t%s\t%s\n' "$docs" "홈의 문서·데스크탑·다운로드·동영상·음악·코드 폴더 등(1GB+ 항목:${docs_detail:- 없음})"
printf 'apps\t%s\t%s\n' "$apps" "/Applications + ~/Applications"
printf 'photos\t%s\t%s\n' "$photos" "~/Pictures(사진 보관함 포함)"
printf 'developer\t%s\t%s\n' "$dev" "Xcode·시뮬레이터·Android SDK·패키지 캐시(${dev_detail})"
printf 'music\t%s\t%s\n' "$music" "GarageBand·Logic 사운드 라이브러리"
printf 'care\t%s\t%s\n' "$care" "~/.mac-care 보관소(비우면 돌아오는 공간)"
printf 'macos\t%s\t%s\n' "$macos_kb" "시스템 볼륨(봉인된 macOS)"
printf 'system\t%s\t%s\n' "$system" "나머지 전부 — ~/Library ${lib_rest}KB(캐시 ${lib_caches} · 컨테이너 ${lib_containers} · 메일 ${lib_mail} · 메시지 ${lib_msgs}) · Homebrew ${brew_kb} · /private/var(관리자 권한 필요라 측정 밖) · 스냅샷·퍼지 가능 공간"
printf 'used\t%s\t%s\n' "$used_kb" "데이터 볼륨 사용량(df)"
printf 'total\t%s\t%s\n' "$total_kb" "디스크 전체"
