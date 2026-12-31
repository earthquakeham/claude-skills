#!/bin/bash
# mac_care_test.sh — mac_care_fix.sh / mac_care_scan.sh 픽스처 테스트. 실제 홈은 건드리지 않는다(HOME 을 임시 폴더로 바꾼다).
# 사용: tests/mac_care_test.sh          종료코드 0 = 전부 통과, 1 = 실패 있음
HERE="$(cd "$(dirname "$0")/.." && pwd -P)"
FIX="$HERE/mac_care_fix.sh"
SCAN="$HERE/mac_care_scan.sh"
STOR="$HERE/mac_care_storage.sh"
REPORT="$HERE/mac_care_report.py"
DRILL="$HERE/mac_care_drill.py"
APPS="$HERE/mac_care_apps.py"
PASS=0; FAIL=0
export MAC_CARE_APPS_NO_BREW=1   # brew 는 자기 캐시를 $HOME 에 쓴다 — 가짜 홈 변화 검사가 오탐한다
ok()   { PASS=$((PASS+1)); echo "  ✓ $1"; }
bad()  { FAIL=$((FAIL+1)); echo "  ✗ $1 — $2"; }
t_rc() { # name expected_rc cmd...
  local name="$1" want="$2"; shift 2
  "$@" >"$OUT" 2>"$ERR"; local rc=$?
  if [ "$rc" = "$want" ]; then ok "$name (rc=$rc)"; else bad "$name" "rc=$rc, 기대 $want · stderr: $(head -2 "$ERR" | tr '\n' ' ')"; fi
}
t_true() { # name test-expression...
  local name="$1"; shift
  if eval "$*"; then ok "$name"; else bad "$name" "조건 거짓: $*"; fi
}

TMP=$(mktemp -d /tmp/mac_care_test.XXXXXX)
OUT="$TMP/out"; ERR="$TMP/err"
make_home() { # 가짜 홈을 만들고 경로를 출력
  local h="$TMP/home"; rm -rf "$h"; mkdir -p "$h"
  mkdir -p "$h/.Trash" "$h/Library/Logs" "$h/coding/foo/node_modules" "$h/Library/Caches/AppX" "$h/.cache/uv" "$h/Downloads" "$h/.ssh"
  dd if=/dev/zero of="$h/.Trash/a.bin" bs=1024 count=1024 2>/dev/null
  mkdir -p "$h/.cache/longname_cache_dir_xyz"; echo z > "$h/.cache/longname_cache_dir_xyz/z.bin"
  mkdir -p "$h/Documents/[1.개인]/[6.조사관련]/자료"; dd if=/dev/zero of="$h/Documents/[1.개인]/[6.조사관련]/자료/big.pdf" bs=1024 count=64 2>/dev/null
  echo log > "$h/Library/Logs/x.log"
  echo js > "$h/coding/foo/node_modules/m.js"
  echo c > "$h/Library/Caches/AppX/c.bin"
  echo u > "$h/.cache/uv/u.bin"
  echo key > "$h/.ssh/id_test"; chmod 644 "$h/.ssh/id_test"; chmod 755 "$h/.ssh"
  echo "$h"
}
H=$(make_home); H_C=$(cd "$H" && pwd -P)
export HOME="$H" MAC_CARE_ROOT="$H/.mac-care" MAC_CARE_ROUND="2026-01-01_0000"
R="$MAC_CARE_ROOT/trash/$MAC_CARE_ROUND"

echo "# T0 인자 검사"
t_rc "인자 없음 → 64" 64 "$FIX"
t_rc "모르는 서브커맨드 → 64" 64 "$FIX" frobnicate
t_rc "apply 등급 누락 → 64" 64 "$FIX" apply trash

echo "# T8 정적: purge() 밖에 삭제 명령(rm ) 없음"
outside=$(awk '/^purge\(\)/{inp=1} inp&&/^}/{inp=0; next} !inp' "$FIX" | grep -nE '(^|[^A-Za-z_-])rm ' | grep -v '^\s*#' | head -3)
t_true "purge() 밖 rm 0건" '[ -z "$outside" ]' || echo "    $outside"

echo "# T1 A 등급 apply → 보관소 이동 + manifest + TOTAL_KB"
t_rc "apply --grade A trash → 0" 0 "$FIX" apply --grade A trash
t_true ".Trash 비었음" '[ -z "$(ls -A "$H/.Trash")" ]'
t_true "보관소에 원경로대로 존재" '[ -f "$R$H_C/.Trash/a.bin" ]'
t_true "manifest 1행" '[ "$(grep -c . "$R/manifest.tsv")" = 1 ]'
want_kb=$(du -sk "$R$H_C/.Trash/a.bin" | awk '{print $1}')
t_true "마지막 줄 TOTAL_KB 일치" '[ "$(tail -1 "$OUT")" = "TOTAL_KB=$want_kb" ]'

echo "# T2 금지구역 → 65, 아무것도 안 옮김"
t_rc "B user_caches 로 <작업 폴더> 하위 → 65" 65 "$FIX" apply --grade B user_caches "$H/coding/foo/node_modules"
t_true "node_modules 그대로" '[ -f "$H/coding/foo/node_modules/m.js" ]'
t_rc "B dot_cache 로 홈 밖(/usr) → 65" 65 "$FIX" apply --grade B dot_cache /usr/share
t_rc "B user_caches 로 다른 루트(.cache) → 65" 65 "$FIX" apply --grade B user_caches "$H/.cache/uv"

echo "# T2b 조사 관련 폴더 → 65 (2026-10-17 사용자 지시)"
t_rc "B dup_content 로 [6.조사관련] 하위 → 65" 65 "$FIX" apply --grade B dup_content "$H/Documents/[1.개인]/[6.조사관련]/자료/big.pdf"
t_true "조사관련 파일 그대로" '[ -f "$H/Documents/[1.개인]/[6.조사관련]/자료/big.pdf" ]'

echo "# T2e 개인 폴더 [1.개인] 전체 — 조사관련 밖이어도 → 65 (NFD 이름 포함)"
mkdir -p "$H/Documents/[1.개인]/[2.가족]"; echo x > "$H/Documents/[1.개인]/[2.가족]/p.bin"
t_rc "B dup_content 로 [1.개인] 하위 → 65" 65 "$FIX" apply --grade B dup_content "$H/Documents/[1.개인]/[2.가족]/p.bin"
t_rc "B app_support 로 [1.개인] 폴더 자체 → 65" 65 "$FIX" apply --grade B app_support "$H/Documents/[1.개인]"
NFD_P=$(python3 -I -c 'import unicodedata,sys;print(sys.argv[1]+"/Documents/"+unicodedata.normalize("NFD","[1.개인]/[2.가족]/p.bin"))' "$H")
t_rc "NFD 꼴 [1.개인] 경로 → 65" 65 "$FIX" apply --grade B dup_content "$NFD_P"
t_true "개인 폴더 파일 그대로" '[ -f "$H/Documents/[1.개인]/[2.가족]/p.bin" ]'
t_true "중복 찾기도 [1.개인] 을 금지로 봄" 'python3 -I -c "import sys,importlib.util as u;sp=u.spec_from_file_location(\"d\",sys.argv[1]);m=u.module_from_spec(sp);sp.loader.exec_module(m);sys.exit(0 if m.forbidden(m.HOME+\"/Documents/[1.개인]/x\") and not m.forbidden(m.HOME+\"/Documents/다른/x\") else 1)" "$HERE/mac_care_dups.py"'

echo "# T2c 조사관련 폴더가 실제 macOS 처럼 NFD(자모 분리) 이름일 때도 → 65"
NFD_DIR=$(python3 -I -c 'import unicodedata,sys;print(sys.argv[1]+"/Documents/[1.개인]/"+unicodedata.normalize("NFD","[7.조사관련]"))' "$H")
mkdir -p "$NFD_DIR"; dd if=/dev/zero of="$NFD_DIR/a.bin" bs=1024 count=4 2>/dev/null
REAL_NFD=$(find "$H/Documents" -maxdepth 2 -name '*7.*' | head -1)
t_true "만든 이름이 NFD 다" 'python3 -I -c "import unicodedata,sys;n=sys.argv[1];sys.exit(0 if n!=unicodedata.normalize(\"NFC\",n) else 1)" "$REAL_NFD"'
t_rc "NFD 조사관련 경로 → 65" 65 "$FIX" apply --grade B dup_content "$REAL_NFD"
t_true "NFD 조사관련 파일 그대로" '[ -f "$REAL_NFD/a.bin" ]'

echo "# T2d 이름에 [ ] . 이 있어도 「실행 중」 오탐 없음"
mkdir -p "$H/.cache/[9.zz]"; dd if=/dev/zero of="$H/.cache/[9.zz]/b.bin" bs=1024 count=8 2>/dev/null
t_rc "B dot_cache [9.zz] → 0" 0 "$FIX" apply --grade B dot_cache "$H/.cache/[9.zz]"
t_true "SKIP 아니라 MOVED" 'grep -q "^MOVED" "$OUT"'

echo "# T17 남의 소유(옮길 권한 없음) 항목은 건너뛰고 나머지는 계속 옮긴다"
mkdir -p "$H/.cache/locked_parent_dir/inner" "$H/.cache/free_item_dir"; dd if=/dev/zero of="$H/.cache/free_item_dir/c.bin" bs=1024 count=8 2>/dev/null
chmod 555 "$H/.cache/locked_parent_dir"
t_rc "B dot_cache (잠긴 것 + 자유로운 것) → 0" 0 "$FIX" apply --grade B dot_cache "$H/.cache/locked_parent_dir/inner" "$H/.cache/free_item_dir"
t_true "잠긴 것은 SKIP · 관리자 소유 안내" 'grep -q "^SKIP.*inner.*관리자 소유" "$OUT"'
t_true "자유로운 것은 MOVED · 끝까지 진행(TOTAL_KB 있음)" 'grep -q "^MOVED.*free_item_dir" "$OUT" && grep -q "^TOTAL_KB=" "$OUT"'
chmod 755 "$H/.cache/locked_parent_dir"

echo "# T3 A 고정목록 밖 → 66 · B 는 허용"
t_rc "apply --grade A dot_cache → 66" 66 "$FIX" apply --grade A dot_cache
t_true "uv 그대로" '[ -f "$H/.cache/uv/u.bin" ]'
t_rc "apply --grade B dot_cache ~/.cache/uv → 0" 0 "$FIX" apply --grade B dot_cache "$H/.cache/uv"
t_true "uv 보관소로 이동" '[ -f "$R$H_C/.cache/uv/u.bin" ] && [ ! -e "$H/.cache/uv" ]'
t_true "manifest 4행(T1·T2d·T17·T3b)" '[ "$(grep -c . "$R/manifest.tsv")" = 4 ]'

echo "# T11 내 명령줄에 경로가 있어도 「실행 중」 오탐이 없다"
t_rc "apply --grade B dot_cache longname_cache_dir_xyz → 0" 0 "$FIX" apply --grade B dot_cache "$H/.cache/longname_cache_dir_xyz"
t_true "SKIP 아니라 MOVED" 'grep -q "^MOVED" "$OUT" && ! grep -q "^SKIP" "$OUT"'

echo "# T3c B chmod 항목(ssh_perm) → 권한만 고치고 manifest 에 이전 값 기록"
t_rc "apply --grade B ssh_perm → 0" 0 "$FIX" apply --grade B ssh_perm
t_true ".ssh 700 · 키 600" '[ "$(stat -f %Lp "$H/.ssh")" = 700 ] && [ "$(stat -f %Lp "$H/.ssh/id_test")" = 600 ]'
t_true "manifest 에 chmod 행" 'grep -q "chmod:" "$R/manifest.tsv"'

echo "# T9 status / plan 은 변경 없음"
before=$(find "$H" -not -path "*/.mac-care/*" | sort | md5)
t_rc "status → 0" 0 "$FIX" status
t_true "status 에 차수·KB" 'grep -q "$MAC_CARE_ROUND" "$OUT"'
printf 'WARN\tspace\ttrash\t휴지통\t1MB\tx\nFAIL\tbase\tfilevault\tFV\t꺼짐\ty\nWARN\tspace\tdot_cache\tcache\t1GB\tz\n' > "$TMP/scan.tsv"
t_rc "plan → 0" 0 "$FIX" plan "$TMP/scan.tsv"
t_true "plan 에 A/B/C 등급 행" 'grep -q "^trash	A" "$OUT" && grep -q "^dot_cache	B" "$OUT" && grep -q "^filevault	C" "$OUT"'
after=$(find "$H" -not -path "*/.mac-care/*" | sort | md5)
t_true "status/plan 뒤 홈 변화 없음" '[ "$before" = "$after" ]'

echo "# T4 restore → 원위치 복원"
t_rc "restore 차수 → 0" 0 "$FIX" restore "$MAC_CARE_ROUND"
t_true "a.bin · u.bin 원위치" '[ -f "$H/.Trash/a.bin" ] && [ -f "$H/.cache/uv/u.bin" ]'
t_true "ssh 권한 원복(755/644)" '[ "$(stat -f %Lp "$H/.ssh")" = 755 ] && [ "$(stat -f %Lp "$H/.ssh/id_test")" = 644 ]'
t_true "차수 폴더에 파일 0" '[ "$(find "$R" -type f ! -name manifest.tsv | wc -l | tr -d " ")" = 0 ]'
t_rc "restore 없는 차수 → 69" 69 "$FIX" restore 1999-01-01_0000

echo "# T5 purge 는 --yes 필수"
"$FIX" apply --grade A trash >/dev/null 2>&1
t_rc "purge 차수 (--yes 없음) → 68" 68 "$FIX" purge "$MAC_CARE_ROUND"
t_true "폴더 그대로" '[ -d "$R" ]'
t_rc "purge 차수 --yes → 0" 0 "$FIX" purge "$MAC_CARE_ROUND" --yes
t_true "폴더 없음" '[ ! -e "$R" ]'
t_rc "purge 없는 차수 --yes → 69" 69 "$FIX" purge "$MAC_CARE_ROUND" --yes

echo "# T6 버전 지문 변경 → 67"
MAC_CARE_FP_AFTER="forced-different" t_rc "apply 중 지문 변경 → 67" 67 "$FIX" apply --grade A user_logs

echo "# T10 대상 없음 → 69"
t_rc "A xcode_dd (폴더 없음) → 69" 69 "$FIX" apply --grade A xcode_dd

echo "# T7 스캐너: --quick 종료코드·신규 ID·6열"
unset MAC_CARE_ROOT; export HOME="$H"
scan_before=$(find "$H" -not -path "*/.mac-care/*" | sort | md5)
"$SCAN" --quick > "$TMP/scan_out.tsv" 2>"$ERR"; rc=$?
t_true "스캐너 종료코드 0/1/2 (rc=$rc)" '[ "$rc" = 0 ] || [ "$rc" = 1 ] || [ "$rc" = 2 ]'
t_true "모든 행 6열" '[ -z "$(awk -F"\t" "NF!=6" "$TMP/scan_out.tsv")" ]'
missing=""
for id in user_logs sim_unavail downloads_old dot_cache unused_apps care_trash orphan_agents tcc_grants browser_ext mem_pressure swap_used hog_procs startup_count spotlight_excl uptime_days battery disk_smart tm_backup py_multi xcode_multi; do
  cut -f3 "$TMP/scan_out.tsv" | grep -qx "$id" || missing="$missing $id"
done
t_true "신규 ID 20개 모두 출력" '[ -z "$missing" ]' || echo "    빠짐:$missing"
t_true "스캐너가 홈을 바꾸지 않음" '[ "$scan_before" = "$(find "$H" -not -path "*/.mac-care/*" | sort | md5)" ]'

echo "# T13 저장 공간 분류 측정: 키 10개 · 3열 · 숫자"
"$STOR" > "$TMP/storage.tsv" 2>/dev/null; rc=$?
t_true "storage 종료코드 0 (rc=$rc)" '[ "$rc" = 0 ]'
t_true "storage 3열" '[ -z "$(awk -F"\t" "NF!=3" "$TMP/storage.tsv")" ]'
smiss=""; for k in documents apps photos developer music care macos system used total; do cut -f1 "$TMP/storage.tsv" | grep -qx "$k" || smiss="$smiss $k"; done
t_true "storage 키 10개" '[ -z "$smiss" ]' || echo "    빠짐:$smiss"
t_true "storage KB 가 숫자" '[ -z "$(cut -f2 "$TMP/storage.tsv" | grep -vE "^[0-9]+$")" ]'

echo "# T14 전·후 HTML 보고서 생성(전 추정 포함)"
"$FIX" apply --grade A trash >/dev/null 2>&1 || true
python3 -I "$REPORT" --round "$MAC_CARE_ROUND" --before "$TMP/scan_out.tsv" --after "$TMP/scan_out.tsv" --storage-after "$TMP/storage.tsv" --manifest "$R/manifest.tsv" --out "$TMP/report.html" > "$OUT" 2>"$ERR"; rc=$?
t_true "report 종료코드 0 (rc=$rc)" '[ "$rc" = 0 ]'
t_true "report 에 막대 2개·범례·표" '[ "$(grep -o "class=\"bar\"" "$TMP/report.html" | wc -l | tr -d " ")" = 2 ] && grep -q "class=\"legend\"" "$TMP/report.html" && grep -q "id=\"p-documents\"" "$TMP/report.html"'
t_true "storage_before 없으면 추정 표시" 'grep -q "ESTIMATED_BEFORE=1" "$OUT" && grep -q "추정" "$TMP/report.html"'

echo "# T15 상세 분석: 인자 검사 · 6열 · 요약 줄 · 조사관련=금지(X)"
t_rc "drill 모르는 분류 → 64" 64 python3 -I "$DRILL" nothing
mkdir -p "$H/Documents/큰자료"; dd if=/dev/zero of="$H/Documents/큰자료/x.bin" bs=1024 count=20480 2>/dev/null
# 「제가 합니다」 행의 근거를 픽스처에 둔다 — 실제 /Applications 의 안 쓰는 앱에 기대면 앱을 정리한 뒤 테스트가 깨진다(2026-11-05 실측)
mkdir -p "$H/Downloads" "$H/Library/Caches"; dd if=/dev/zero of="$H/Downloads/old.bin" bs=1024 count=20480 2>/dev/null; dd if=/dev/zero of="$H/Library/Caches/big.bin" bs=1024 count=20480 2>/dev/null
dd if=/dev/zero of="$H/Documents/[1.개인]/[6.조사관련]/자료/big2.pdf" bs=1024 count=20480 2>/dev/null
python3 -I "$DRILL" documents developer system apps photos music > "$TMP/drill.tsv" 2>"$ERR"; rc=$?
t_true "drill 종료코드 0 (rc=$rc)" '[ "$rc" = 0 ]'
t_true "drill 6열" '[ -z "$(awk -F"\t" "NF!=6" "$TMP/drill.tsv")" ]'
t_true "drill 요약 6줄" '[ "$(grep -c "^SUMMARY" "$TMP/drill.tsv")" = 6 ]'
t_true "조사관련 → X(금지) — NFD 이름 포함" 'python3 -I "$HERE/tests/check_forbidden_rows.py" "$TMP/drill.tsv"'
t_true "[1.개인] 이 통째로 정리 후보가 되지 않음(펼쳐짐)" '! python3 -I -c "import unicodedata,sys;sys.exit(0 if any(unicodedata.normalize(\"NFC\",l).split(\"\t\")[1].endswith(\"[1.개인]\") for l in open(sys.argv[1],encoding=\"utf-8\")) else 1)" "$TMP/drill.tsv"'
t_true "drill 이 홈을 바꾸지 않음" '[ -f "$H/Documents/큰자료/x.bin" ]'

echo "# T16 교정기 새 B 자리: 경로 없이 부르면 64 · 조사관련은 65"
t_rc "android_avd 경로 없음 → 64" 64 "$FIX" apply --grade B android_avd
mkdir -p "$H/.npm/_npx/abc"; echo x > "$H/.npm/_npx/abc/p.bin"
t_rc "npx_cache 를 A 로 → 66" 66 "$FIX" apply --grade A npx_cache
t_rc "npx_cache B 이동 → 0" 0 "$FIX" apply --grade B npx_cache "$H/.npm/_npx/abc"
t_true "npx 캐시가 보관소로" '[ ! -e "$H/.npm/_npx/abc" ]'
t_rc "app_support 로 조사관련 → 65" 65 "$FIX" apply --grade B app_support "$H/Documents/[1.개인]/[6.조사관련]"
python3 -I "$REPORT" --round "$MAC_CARE_ROUND" --before "$TMP/scan_out.tsv" --after "$TMP/scan_out.tsv" --storage-after "$TMP/storage.tsv" --drill "$TMP/drill.tsv" --out "$TMP/report2.html" >/dev/null 2>&1
t_true "누르면 열리는 분류 패널(문서·개발자·시스템)" 'grep -q "id=\"p-documents\"" "$TMP/report2.html" && grep -q "id=\"p-developer\"" "$TMP/report2.html" && grep -q "id=\"p-system\"" "$TMP/report2.html"'
t_true "막대·범례가 패널을 연다(data-k 버튼 + 스크립트)" 'grep -q "<button class=\"seg\" data-k=" "$TMP/report2.html" && grep -q "<button class=\"lg\" data-k=" "$TMP/report2.html" && grep -q "getElementById(.p-.+k)" "$TMP/report2.html"'
t_true "맨 위에 긴 설명문 없음(근사치 안내는 바닥글로)" '! grep -q "class=\"sub\"" "$TMP/report2.html" && grep -q "<footer>" "$TMP/report2.html"'
t_true "할 일 카드가 맨 위 · 나머지는 접힘" 'grep -q "지금 할 일" "$TMP/report2.html" && grep -q "<details>" "$TMP/report2.html" && [ "$(grep -bo "지금 할 일" "$TMP/report2.html" | head -1 | cut -d: -f1)" -lt "$(grep -bo "<details>" "$TMP/report2.html" | head -1 | cut -d: -f1)" ]'
t_true "할 일 7줄 이하" '[ "$(python3 -I "$REPORT" --round x --before "$TMP/scan_out.tsv" --after "$TMP/scan_out.tsv" --storage-after "$TMP/storage.tsv" --drill "$TMP/drill.tsv" --out "$TMP/r3.html" | grep -c "^ACTION")" -le 7 ]'
t_true "항목마다 누가 하는지 쉬운 말(제가 합니다·직접·손대지 않음·금지)" 'grep -q "class=\"who me\">제가 합니다" "$TMP/report2.html" && grep -q "class=\"who ban\">금지" "$TMP/report2.html"'

echo "# T18 앱 판정: 사용 기록 없음·90일·드문 사용·보안 프로그램·보호·모름"
export MAC_CARE_ROOT="$H/.mac-care" MAC_CARE_APPS_NO_BREW=1
AR="$TMP/Apps"; mkdir -p "$AR"; AR_C=$(cd "$AR" && pwd -P)
mkapp() { # 경로 번들ID
  mkdir -p "$1/Contents/MacOS"; printf '<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>%s</string></dict></plist>' "$2" > "$1/Contents/Info.plist"; echo x > "$1/Contents/MacOS/bin"
}
mkapp "$AR/Never.app" com.t.never; mkapp "$AR/Old.app" com.t.old; mkapp "$AR/Rare.app" com.t.rare; mkapp "$AR/Using.app" com.t.using
mkapp "$AR/New.app" com.t.new; mkapp "$AR/NoMeta.app" com.t.nometa; mkapp "$AR/Pages.app" com.apple.iWork.Pages; mkapp "$AR/Xcode.app" com.t.xc
mkapp "$AR/Veraport.app" com.t.vera; mkapp "$AR/Keepme.app" com.t.keepme
mkapp "$AR/Config.app" com.apple.configurator.ui; mkdir -p "$AR/Config.app/Contents/_MASReceipt"
mkapp "$AR/Game/Launcher.app" com.t.game; mkapp "$AR/Game/Uninstall Game.app" com.t.gameun; echo data > "$AR/Game/data.bin"
mkdir -p "$H/Library/Application Support/com.t.old" "$H/Library/Caches/Old" "$H/Library/Application Support/OldOther" "$H/Library/Preferences"
echo p > "$H/Library/Preferences/com.t.old.plist"
cat > "$TMP/meta.json" <<JSON
{"$AR/Never.app":{"added_days":200},"$AR/Old.app":{"days":120,"uses":50,"added_days":400},"$AR/Rare.app":{"days":40,"uses":2,"added_days":100},
 "$AR/Using.app":{"days":2,"uses":90,"added_days":300},"$AR/New.app":{"added_days":3},"$AR/Pages.app":{"days":500,"uses":1,"added_days":900},
 "$AR/Xcode.app":{"days":500,"uses":1,"added_days":900},"$AR/Veraport.app":{"days":0,"uses":99,"added_days":90},"$AR/Keepme.app":{"days":300,"uses":1,"added_days":900},
 "$AR/Game/Launcher.app":{"days":200,"uses":3,"added_days":400},"$AR/Config.app":{"added_days":200}}
JSON
export MAC_CARE_APPS_ROOT="$AR" MAC_CARE_APPS_META="$TMP/meta.json"
cls() { awk -F'\t' -v n="$1" '$1=="APP"&&$3==n{print $2}' "$TMP/apps.tsv"; }
act() { awk -F'\t' -v n="$1" '$1=="APP"&&$3==n{print $9}' "$TMP/apps.tsv"; }
t_rc "apps 모르는 인자 → 64" 64 python3 -I "$APPS" --bad
"$FIX" keep com.t.keepme >/dev/null
python3 -I "$APPS" > "$TMP/apps.tsv" 2>"$ERR"; rc=$?
t_true "모름이 있으면 종료코드 2 (rc=$rc)" '[ "$rc" = 2 ]'
t_true "apps 12열" '[ -z "$(awk -F"\t" "NF!=12" "$TMP/apps.tsv")" ]'
t_true "기록 없음+90일 지남 → never" '[ "$(cls Never)" = never ]'
t_true "90일 이상 → unused" '[ "$(cls Old)" = unused ]'
t_true "30일+3회 이하 → rare" '[ "$(cls Rare)" = rare ]'
t_true "쓰는 앱·최근 설치 → active" '[ "$(cls Using)" = active ] && [ "$(cls New)" = active ]'
t_true "읽지 못하면 unknown(후보로 안 올림)" '[ "$(cls NoMeta)" = unknown ] && [ "$(act NoMeta)" = none ]'
t_true "애플 앱·Xcode → protect" '[ "$(cls Pages)" = protect ] && [ "$(cls Xcode)" = protect ]'
t_true "App Store 로 받은 애플 앱은 일반 판정(→ never)" '[ "$(cls Config)" = never ]'
t_true "방금 쓴 보안 프로그램도 kr_security" '[ "$(cls Veraport)" = kr_security ]'
t_true "keep 기록 → keep(다시 안 물음)" '[ "$(cls Keepme)" = keep ] && [ "$(act Keepme)" = none ]'
t_true "폴더째 한 단위 + 제거 프로그램 우선" '[ "$(cls Game)" = unused ] && [ "$(act Game)" = "vendor:$AR/Game/Uninstall Game.app" ]'
t_true "제거 프로그램은 따로 후보로 안 나옴" '[ -z "$(cls "Uninstall Game")" ]'
t_true "남은 데이터는 이름이 같은 것만" 'grep -q "^LEFT.*Application Support/com.t.old" "$TMP/apps.tsv" && grep -q "^LEFT.*Preferences/com.t.old.plist" "$TMP/apps.tsv" && ! grep -q "OldOther" "$TMP/apps.tsv"'
t_true "요약 줄 후보 수(Never·Old·Rare·Veraport·Game·Config = 6)" '[ "$(awk -F"\t" "\$1==\"SUMMARY\"{print \$3}" "$TMP/apps.tsv")" = 6 ]'

echo "# T19 앱 이동: 일반 앱·폴더 이동 + 애플 앱·도구·깊은 경로 거부"
export MAC_CARE_ROUND="2026-02-02_0000"; R2="$MAC_CARE_ROOT/trash/$MAC_CARE_ROUND"
t_rc "경로 없는 unused_apps → 64" 64 "$FIX" apply --grade B unused_apps
t_rc "일반 앱 이동 → 0" 0 "$FIX" apply --grade B unused_apps "$AR/Old.app"
t_true "보관소로 옮겨짐" '[ ! -e "$AR/Old.app" ] && [ -d "$R2$AR_C/Old.app" ]'
t_rc "애플 앱 → 65" 65 "$FIX" apply --grade B unused_apps "$AR/Pages.app"
t_rc "App Store 애플 앱 이동 → 0" 0 "$FIX" apply --grade B unused_apps "$AR/Config.app"
t_rc "Xcode → 65" 65 "$FIX" apply --grade B unused_apps "$AR/Xcode.app"
mkapp "$AR/Claude Code URL Handler.app" com.t.cc
t_rc "Claude 도구 → 65" 65 "$FIX" apply --grade B unused_apps "$AR/Claude Code URL Handler.app"
t_rc "폴더 안 깊은 경로 → 65" 65 "$FIX" apply --grade B unused_apps "$AR/Game/Launcher.app"
t_true "거부된 앱은 그대로" '[ -d "$AR/Pages.app" ] && [ -d "$AR/Xcode.app" ] && [ -d "$AR/Game/Launcher.app" ]'
t_rc "폴더째 이동 → 0" 0 "$FIX" apply --grade B unused_apps "$AR/Game"
t_true "폴더 데이터까지 함께 이동" '[ ! -e "$AR/Game" ] && [ -f "$R2$AR_C/Game/data.bin" ]'
mkdir -p "$H/Applications"; mkapp "$H/Applications/Shim.app" com.t.shim
t_rc "~/Applications 앱 이동 → 0" 0 "$FIX" apply --grade B unused_apps "$H/Applications/Shim.app"
t_rc "restore unused_apps → 0" 0 "$FIX" restore "$MAC_CARE_ROUND" unused_apps
t_true "앱·폴더 원위치" '[ -d "$AR/Old.app" ] && [ -f "$AR/Game/data.bin" ] && [ -d "$H/Applications/Shim.app" ]'

echo "# T20 남은 데이터: 허용 폴더 바로 아래 항목만"
t_rc "경로 없음 → 64" 64 "$FIX" apply --grade B app_leftovers
t_rc "앱 데이터 이동 → 0" 0 "$FIX" apply --grade B app_leftovers "$H/Library/Application Support/com.t.old"
t_true "이동됨" '[ ! -e "$H/Library/Application Support/com.t.old" ]'
mkdir -p "$H/Library/Application Support/com.apple.x" "$H/Library/Mail" "$H/Library/Application Support/Deep/inner"
t_rc "애플 데이터 → 65" 65 "$FIX" apply --grade B app_leftovers "$H/Library/Application Support/com.apple.x"
t_rc "허용 밖 폴더(Mail) → 65" 65 "$FIX" apply --grade B app_leftovers "$H/Library/Mail"
t_rc "분류 폴더보다 깊은 경로 → 65" 65 "$FIX" apply --grade B app_leftovers "$H/Library/Application Support/Deep/inner"
t_true "거부된 항목 그대로" '[ -d "$H/Library/Application Support/com.apple.x" ] && [ -d "$H/Library/Mail" ]'

echo "# T21 관리자 소유 앱: --admin 없으면 SKIP · 취소하면 SKIP · 승인하면 이동"
mkapp "$AR/Locked.app" com.t.locked; mkapp "$AR/Other.app" com.t.other
chmod 555 "$AR"
t_rc "--admin 없음 → 0" 0 "$FIX" apply --grade B unused_apps "$AR/Locked.app"
t_true "SKIP · 그대로" 'grep -q "^SKIP.*Locked.app.*관리자 소유" "$OUT" && [ -d "$AR/Locked.app" ]'
printf '#!/bin/bash\nexit 1\n' > "$TMP/admin_no"; chmod +x "$TMP/admin_no"
MAC_CARE_ADMIN_MV="$TMP/admin_no" t_rc "암호 취소 → 0" 0 "$FIX" apply --grade B --admin unused_apps "$AR/Locked.app"
t_true "취소는 SKIP · 끝까지 진행" 'grep -q "^SKIP.*Locked.app.*취소" "$OUT" && grep -q "^TOTAL_KB=" "$OUT" && [ -d "$AR/Locked.app" ]'
printf '#!/bin/bash\nchmod 755 "$(dirname "$1")" && mv "$1" "$2"; rc=$?; chmod 555 "$(dirname "$1")"; exit $rc\n' > "$TMP/admin_ok"; chmod +x "$TMP/admin_ok"
MAC_CARE_ADMIN_MV="$TMP/admin_ok" t_rc "승인 → 0" 0 "$FIX" apply --grade B --admin unused_apps "$AR/Locked.app"
t_true "승인하면 보관소로" '[ -d "$R2$AR_C/Locked.app" ] && grep -q "^MOVED.*Locked.app" "$OUT"'
# 2026-11-05 실측 재현: 이동은 됐는데 소유자 변경이 막혀 명령이 실패로 끝난 경우
printf '#!/bin/bash\nchmod 755 "$(dirname "$1")" && mv "$1" "$2"; chmod 555 "$(dirname "$1")"; chmod 555 "$2"; exit 1\n' > "$TMP/admin_half"; chmod +x "$TMP/admin_half"
MAC_CARE_ADMIN_MV="$TMP/admin_half" t_rc "이동 후 소유자 변경 실패 → 0" 0 "$FIX" apply --grade B --admin unused_apps "$AR/Other.app"
t_true "실패로 보고하지 않고 MOVED" 'grep -q "^MOVED.*Other.app" "$OUT" && ! grep -q "^SKIP" "$OUT"'
t_true "manifest 에 기록(되돌릴 수 있음)" 'grep -q "Other.app" "$R2/manifest.tsv"'
chmod 755 "$AR"
printf '#!/bin/bash\nchmod -R u+w "$1" 2>/dev/null; mkdir -p "$(dirname "$2")"; mv "$1" "$2"\n' > "$TMP/admin_back"; chmod +x "$TMP/admin_back"
t_rc "잠긴 항목 restore 암호 취소 → 0" 0 env MAC_CARE_ADMIN_MV="$TMP/admin_no" "$FIX" restore "$MAC_CARE_ROUND" unused_apps
t_true "되돌리지 못하면 manifest 유지" 'grep -q "^SKIP.*Other.app" "$OUT" && grep -q "Other.app" "$R2/manifest.tsv" && [ ! -e "$AR/Other.app" ]'
t_rc "잠긴 항목 restore 승인 → 0" 0 env MAC_CARE_ADMIN_MV="$TMP/admin_back" "$FIX" restore "$MAC_CARE_ROUND" unused_apps
t_true "관리자 경로로 원위치" '[ -d "$AR/Other.app" ] && ! grep -q "Other.app" "$R2/manifest.tsv"'
R3="$MAC_CARE_ROOT/trash/2026-03-03_0000"; mkdir -p "$R3/locked/inner"; echo x > "$R3/locked/inner/f"; chmod 555 "$R3/locked/inner" "$R3/locked"
printf '#!/bin/bash\nexit 1\n' > "$TMP/rm_no"; chmod +x "$TMP/rm_no"
t_rc "잠긴 차수 purge 취소 → 1" 1 env MAC_CARE_ADMIN_RM="$TMP/rm_no" "$FIX" purge 2026-03-03_0000 --yes
t_true "취소하면 남아 있음" '[ -d "$R3" ]'
printf '#!/bin/bash\nchmod -R u+w "$1"; /bin/rm -rf "$1"\n' > "$TMP/rm_ok"; chmod +x "$TMP/rm_ok"
t_rc "잠긴 차수 purge 승인 → 0" 0 env MAC_CARE_ADMIN_RM="$TMP/rm_ok" "$FIX" purge 2026-03-03_0000 --yes
t_true "승인하면 비워짐" '[ ! -e "$R3" ]'
t_rc "--admin 을 다른 항목에 → 64" 64 "$FIX" apply --grade B --admin dot_cache
t_rc "--admin 을 A 등급에 → 64" 64 "$FIX" apply --grade A --admin trash

echo "# T22 남기기 기록"
t_rc "keep 두 번 → 0" 0 "$FIX" keep com.t.keepme
t_true "중복 없이 한 줄" '[ "$(grep -c com.t.keepme "$MAC_CARE_ROOT/keep_apps.txt")" = 1 ]'
t_rc "unkeep → 0" 0 "$FIX" unkeep com.t.keepme
t_rc "없는 기록 unkeep → 69" 69 "$FIX" unkeep com.t.keepme
python3 -I "$APPS" > "$TMP/apps.tsv" 2>/dev/null
t_true "unkeep 뒤 다시 후보" '[ "$(cls Keepme)" = unused ]'
t_true "교정기 밖에서 앱을 지우는 명령 없음(apps 는 읽기 전용)" '! grep -nE "shutil|os\\.remove|os\\.rename|rmtree|\"(rm|mv)\"" "$APPS"'

echo "# T23 삭제 질문 재료: 8열 · 쉬운 말 · 기술 용어 없음 · 되돌리기 구분"
"$FIX" apply --grade B unused_apps "$AR/Using.app" >/dev/null 2>&1; "$FIX" restore "$MAC_CARE_ROUND" unused_apps >/dev/null 2>&1
python3 -I "$APPS" --cards > "$TMP/cards.tsv" 2>/dev/null
t_true "cards 8열" '[ -s "$TMP/cards.tsv" ] && [ -z "$(awk -F"\t" "NF!=8" "$TMP/cards.tsv")" ]'
t_true "기술 용어 없음(경로·번들·KB·plist·데몬)" '! grep -qE "/Applications|/Users|com\.|[0-9]KB|plist|데몬|번들|LaunchAgent|Containers" "$TMP/cards.tsv"'
t_true "개월로 표시(120일 → 약 4개월 전)" 'grep -q "^CARD	Old	약 4개월 전" "$TMP/cards.tsv"'
t_true "사용 빈도를 말로" 'grep -q "^CARD	Rare.*거의 안 씀(2번)" "$TMP/cards.tsv"'
t_true "기록 없으면 그렇게 적음" 'grep -q "^CARD	Never	쓴 기록 없음" "$TMP/cards.tsv"'
t_true "제거 프로그램 앱은 되돌릴 수 없다고 밝힘" 'grep -q "^CARD	Game.*되돌릴 수 없음" "$TMP/cards.tsv"'
t_true "보안 프로그램 추천은 사이트 사용 여부 기준" 'grep -q "^CARD	Veraport.*은행·공공 사이트를 안 쓰면" "$TMP/cards.tsv"'
t_true "후보가 아닌 앱은 안 나옴" '! grep -qE "^CARD	(Using|Pages|Xcode)	" "$TMP/cards.tsv"'

echo "# T24 상세 분석도 앱 판정을 같이 쓴다: 계속 쓰기로 한 앱은 후보로 안 나옴"
dd if=/dev/zero of="$AR/Old.app/Contents/MacOS/big" bs=1024 count=204800 2>/dev/null; dd if=/dev/zero of="$AR/Never.app/Contents/MacOS/big" bs=1024 count=204800 2>/dev/null
"$FIX" keep com.t.old >/dev/null
python3 -I "$DRILL" apps --top 50 > "$TMP/drill_apps.tsv" 2>/dev/null
t_true "keep 앱은 정리 후보 아님" 'grep -q "^apps	Old .*	R	.*계속 쓰기로" "$TMP/drill_apps.tsv"'
t_true "후보 앱은 B" 'grep -q "^apps	Never .*	B	" "$TMP/drill_apps.tsv"'
"$FIX" unkeep com.t.old >/dev/null

echo "# T25 계획표의 앱 용량 = 후보 합계(폴더 전체 아님)"
printf "WARN\tspace\tunused_apps\t앱\tx\ty\n" > "$TMP/scan_apps.tsv"
"$FIX" plan "$TMP/scan_apps.tsv" > "$OUT" 2>"$ERR"
want_app_kb=$(python3 -I "$APPS" | awk -F"\t" "\$1==\"SUMMARY\"{sub(\"KB=\",\"\",\$4); print \$4}")
t_true "plan KB 일치" 'grep -q "^unused_apps	B	앱 후보	$want_app_kb	" "$OUT"'
unset MAC_CARE_APPS_ROOT MAC_CARE_APPS_META MAC_CARE_APPS_NO_BREW

echo "# T26 중복 검사: 보관소·금지구역·빌드 구분 · 시간 제한 · 옮길 목록"
DUPS="$HERE/mac_care_dups.py"
mkf() { mkdir -p "$(dirname "$1")"; python3 -I -c "import sys;open(sys.argv[1],\"wb\").write(sys.argv[2].encode()*(11*1024*1024))" "$1" "$2"; }
mkf "$H/자료/old/a.bin" A; mkf "$H/자료/new/a.bin" A; mkf "$H/자료/new/only.bin" C
mkf "$H/.mac-care/trash/x/a.bin" A; mkf "$H/work/build/z.bin" Z; mkf "$H/work/src/z.bin" Z
mkf "$H/Documents/[1.개인]/[6.조사관련]/자료/y.bin" Y; mkf "$H/Documents/다른/y.bin" Y
mkf "$H/자료/differ1/h.bin" H; python3 -I -c "import sys;f=open(sys.argv[1],\"r+b\");f.seek(5*1024*1024);f.write(b\"Q\");f.close()" "$H/자료/differ1/h.bin"; mkf "$H/자료/differ2/h.bin" H
python3 -I "$DUPS" > "$TMP/dups.tsv" 2>/dev/null; rc=$?
t_true "완료 종료코드 0 (rc=$rc)" '[ "$rc" = 0 ]'
t_true "dups 6열" '[ -z "$(awk -F"\t" "NF!=6" "$TMP/dups.tsv")" ]'
t_true "보관소 파일은 세지 않음" '! grep -q ".mac-care" "$TMP/dups.tsv"'
t_true "폴더 쌍으로 묶음(old↔new)" 'grep -q "^PAIR	choose	.*자료/new	.*자료/old	1	" "$TMP/dups.tsv"'
t_true "빌드 복사본 구분" 'grep -q "^PAIR	build	.*work/build	.*work/src" "$TMP/dups.tsv"'
t_true "상위 폴더로 묶여도 안에 조사관련이 있으면 보고만" 'grep -q "^PAIR	report	.*Documents/" "$TMP/dups.tsv" && ! grep -q "^PAIR	choose	.*Documents/" "$TMP/dups.tsv"'
t_true "앞부분이 같아도 내용 다르면 중복 아님" '! grep -q "differ" "$TMP/dups.tsv"'
t_true "SUMMARY 에 cloud_only 칸" 'grep -q "^SUMMARY	.*	cloud_only=0$" "$TMP/dups.tsv"'
t_true "iCloud 전용(dataless) 판별" 'python3 -I -c "import sys,types,importlib.util as u;sp=u.spec_from_file_location(\"d\",sys.argv[1]);m=u.module_from_spec(sp);sp.loader.exec_module(m);S=types.SimpleNamespace;sys.exit(0 if m.is_cloud_only(S(st_flags=0x40000020)) and not m.is_cloud_only(S(st_flags=0x20)) and not m.is_cloud_only(S()) else 1)" "$DUPS"'
MAC_CARE_DUP_SEC=0 python3 -I "$DUPS" > "$TMP/dups0.tsv" 2>/dev/null; rc=$?
t_true "시간 초과 → 종료코드 2 · partial=1 (rc=$rc)" '[ "$rc" = 2 ] && grep -q "partial=1" "$TMP/dups0.tsv"'
t_rc "--list 겹치는 폴더 → 64" 64 python3 -I "$DUPS" --list "$H/자료" "$H/자료/old"
t_rc "--list 금지구역 → 65" 65 python3 -I "$DUPS" --list "$H/Documents/다른" "$H/Documents/[1.개인]/[6.조사관련]/자료"
python3 -I "$DUPS" --list "$H/자료/new" "$H/자료/old" > "$TMP/dl.tsv"
t_true "옮길 목록은 남길 쪽에 같은 내용이 있는 파일만" 'grep -q "자료/old/a.bin" "$TMP/dl.tsv" && [ "$(grep -c . "$TMP/dl.tsv")" = 1 ]'
python3 -I "$DUPS" --list "$H/Documents/다른" "$H/Documents/[1.개인]" > "$TMP/dl2.tsv"
t_true "옮길 목록에 조사관련 파일이 들어가지 않음" '[ ! -s "$TMP/dl2.tsv" ]'
python3 -I "$DUPS" --list "$H/work/src" "$H/work/build" > "$TMP/dl3.tsv"
t_true "옮길 목록에 빌드 복사본이 들어가지 않음" '[ ! -s "$TMP/dl3.tsv" ]'
t_true "dups 는 읽기 전용" '! grep -nE "os\\.(remove|rename|unlink)|shutil" "$DUPS"'

echo "# T27 재검사: 빠른 항목만 재고 느린 항목은 전 값을 잇는다 · 보관소 제외 · 1000 단위"
"$SCAN" --quick > "$TMP/q.tsv" 2>/dev/null
awk -F"\t" -v OFS="\t" "\$3==\"large_files\"{\$1=\"WARN\";\$5=\"3개 전값\"} {print}" "$TMP/q.tsv" > "$TMP/prev.tsv"
"$SCAN" --rescan "$TMP/prev.tsv" > "$TMP/re.tsv" 2>/dev/null; rc=$?
t_true "재검사 종료코드 정상 (rc=$rc)" '[ "$rc" = 0 ] || [ "$rc" = 1 ] || [ "$rc" = 2 ]'
t_true "재검사 6열" '[ -z "$(awk -F"\t" "NF!=6" "$TMP/re.tsv")" ]'
t_true "느린 항목은 전 값 + 표시" 'grep -q "^WARN	space	large_files	.*3개 전값 (전 검사값)" "$TMP/re.tsv"'
t_true "앱 후보는 --quick 에서도 잼" '! grep -q "^UNKNOWN	space	unused_apps" "$TMP/q.tsv"'
t_rc "재검사 전 파일 없음 → 64" 64 "$SCAN" --rescan "$TMP/없음.tsv"
t_true "스캐너 탐색에서 보관소 제외" '[ "$(grep -c "HOME_DIR/.mac-care" "$SCAN")" -ge 2 ]'
t_true "스캐너·교정기 용량 표기가 1000 단위" 'grep -q "b>=1e9" "$SCAN" && grep -q "b>=1e9" "$FIX"'

echo "# T28 스킬 문서 ↔ 참고 문서 연결"
D="$(cd "$HERE/../.." && pwd)"; CMD="$D/skills/ops/optimize-mac/command.md"; REF="$D/docs/claude/specs/2026-11-05-mac-care-reference.md"  # 저장소 자리(dot.py 의 배치)
t_true "참고 문서가 있고 표 3종을 담음" '[ -f "$REF" ] && grep -q "ControlCe" "$REF" && grep -q "Network-Settings" "$REF" && grep -q "보고서 화면 구조" "$REF"'
t_true "스킬 문서가 참고 문서를 가리킴" 'grep -q "2026-11-05-mac-care-reference.md" "$CMD"'
t_true "스킬 문서에 옮긴 표가 남아 있지 않음" '! grep -q "ControlCe" "$CMD" && ! grep -q "Network-Settings" "$CMD"'
t_true "보고서 문구에 「다음 실행」 안내 없음" '! grep -q "다음 /optimize-mac 실행" "$REPORT"'

echo "# T29 iCloud 맥 사본 비우기 · pnpm 정리 · 묻기 감시 · .DS_Store 를 뺀 수정일 (2026-11-22)"
export MAC_CARE_ROUND="2026-03-03_0000" MAC_CARE_TODAY="$(date +%F)"
printf '#!/bin/sh\n: > "$1"\n' > "$TMP/fake_evict"; chmod +x "$TMP/fake_evict"; export MAC_CARE_EVICT="$TMP/fake_evict"
mkdir -p "$H/Documents/[2.업무]/old" "$H/Documents/[1.개인]/z"; dd if=/dev/zero of="$H/Documents/[2.업무]/old/a.bin" bs=1024 count=256 2>/dev/null; echo x > "$H/Documents/[1.개인]/z/b.bin"
OUT="$TMP/t29.out"; "$FIX" apply --grade B icloud_evict "$H/Documents/[2.업무]/old" > "$OUT"; rc=$?
t_true "사본 비우기 → EVICTED·용량 줄어듦 (rc=$rc)" '[ "$rc" = 0 ] && grep -q "^EVICTED" "$OUT" && [ ! -s "$H/Documents/[2.업무]/old/a.bin" ] && ! grep -q "^TOTAL_KB=0$" "$OUT"'
t_true "기록에 evict 행" 'grep -q "	evict	" "$MAC_CARE_ROOT/trash/2026-03-03_0000/manifest.tsv"'
t_rc "사본 비우기도 [1.개인] → 65" 65 "$FIX" apply --grade B icloud_evict "$H/Documents/[1.개인]/z"
t_true "[1.개인] 파일 그대로" '[ -s "$H/Documents/[1.개인]/z/b.bin" ]'
mkdir -p "$H/Downloads/q"; t_rc "iCloud 자리 밖(다운로드) → 65" 65 "$FIX" apply --grade B icloud_evict "$H/Downloads/q"
t_rc "경로 없는 icloud_evict → 64" 64 "$FIX" apply --grade B icloud_evict
t_true "되돌리기는 「클라우드에 있음」으로 건너뜀" '"$FIX" restore 2026-03-03_0000 icloud_evict | grep -q "^SKIP.*iCloud 에 그대로"'
mkdir -p "$H/Library/pnpm/store/v3"; dd if=/dev/zero of="$H/Library/pnpm/store/v3/x.bin" bs=1024 count=128 2>/dev/null
printf '#!/bin/sh\nrm -f "$HOME/Library/pnpm/store/v3/x.bin"\n' > "$TMP/fake_pnpm"; chmod +x "$TMP/fake_pnpm"; export MAC_CARE_PNPM="$TMP/fake_pnpm"
"$FIX" apply --grade B pnpm_prune > "$OUT"; t_true "pnpm 정리 → PRUNED·용량 기록" 'grep -q "^PRUNED" "$OUT" && ! grep -q "^TOTAL_KB=0$" "$OUT"'
t_rc "pnpm_prune 에 경로 → 64" 64 "$FIX" apply --grade B pnpm_prune "$H/x"
printf 'documents\t처리함\t1\tB\t~/Documents/[2.업무]/old\t[icloud_evict] x\ndocuments\t안 물음\t1\tB\t~/Movies/big\t[x] y\ndocuments\t보고만\t1\tR\t~/z\tz\n' > "$TMP/drill29.tsv"
"$FIX" followup "$TMP/drill29.tsv" > "$OUT"; rc=$?
t_true "묻지 않은 B 후보가 있으면 1 · 그것만 PENDING (rc=$rc)" '[ "$rc" = 1 ] && grep -q "^PENDING.*Movies/big" "$OUT" && ! grep -q "PENDING.*old" "$OUT" && grep -q "^PENDING_N=1" "$OUT"'
"$FIX" decide "~/Movies/big" 나중에 >/dev/null
t_rc "답을 기록하면 followup → 0" 0 "$FIX" followup "$TMP/drill29.tsv"
mkdir -p "$TMP/stale"; echo a > "$TMP/stale/old.bin"; touch -t 202001010000 "$TMP/stale/old.bin"; echo d > "$TMP/stale/.DS_Store"
t_true ".DS_Store 만 새로우면 오래된 폴더로 본다" 'python3 -I -c "import sys,importlib.util as u;sp=u.spec_from_file_location(\"d\",sys.argv[1]);m=u.module_from_spec(sp);sp.loader.exec_module(m);sys.exit(0 if m.last_change_days(sys.argv[2])>=180 else 1)" "$DRILL" "$TMP/stale"'
unset MAC_CARE_EVICT MAC_CARE_PNPM MAC_CARE_TODAY

echo "# T30 코드 폴더 안의 큰 임시 저장물을 따로 보인다 · 지우지 않는다 · 두 번 세지 않는다 (2026-12-27)"
mkdir -p "$H/coding/web/.next/dev" "$H/coding/web/src"
dd if=/dev/zero of="$H/coding/web/.next/dev/c.bin" bs=1024 count=20480 2>/dev/null; dd if=/dev/zero of="$H/coding/web/src/s.bin" bs=1024 count=20480 2>/dev/null
python3 -I -c "import sys,importlib.util as u;sp=u.spec_from_file_location('d',sys.argv[1]);m=u.module_from_spec(sp);sp.loader.exec_module(m);m.CODE_MIN_KB=10240;m.drill_documents(50);[print(*r,sep='\t') for r in m.ROWS]" "$DRILL" > "$TMP/drill30.tsv"
t_true "임시 저장물이 C 로 따로 나옴" 'grep -q "^documents	코드 폴더 임시 저장물: <작업 폴더>/web/.next	.*	C	" "$TMP/drill30.tsv"'
t_true "소스 폴더는 후보가 아님" '! grep -q "coding/web/src" "$TMP/drill30.tsv"'
t_true "<작업 폴더> 은 여전히 X · 임시분을 뺀 크기" 'awk -F"\t" "\$2==\"<작업 폴더>\" && \$4==\"X\" && \$3>=20480 && \$3<30720{f=1} END{exit !f}" "$TMP/drill30.tsv"'
t_rc "교정기는 그 폴더를 거부 → 65" 65 "$FIX" apply --grade B dot_cache "$H/coding/web/.next"
printf 'documents\t코드 폴더 임시 저장물: <작업 폴더>/web/.next\t20000000\tC\t<작업 폴더>/web/.next\tx\n' > "$TMP/drill30b.tsv"
t_true "5GB 넘으면 「지금 할 일」에 오름" 'python3 -I "$REPORT" --round x --before "$TMP/scan_out.tsv" --after "$TMP/scan_out.tsv" --storage-after "$TMP/storage.tsv" --drill "$TMP/drill30b.tsv" --out "$TMP/r30.html" | grep -q "^ACTION.*코드 폴더 임시 저장물.*제가 합니다"'

echo "# T31 큰 임시 저장물은 묻기 감시 · 보관소 내용 표시 · 클라우드 상태 (2026-12-27)"
printf 'documents\t코드 폴더 임시 저장물: <작업 폴더>/small\t1000000\tC\t<작업 폴더>/small\tx\ndocuments\t~/Movies\t90000000\tC\t~/Movies\tx\n' >> "$TMP/drill30b.tsv"
"$FIX" followup "$TMP/drill30b.tsv" > "$OUT"; rc=$?
t_true "5GB 넘는 임시 저장물만 PENDING (rc=$rc)" '[ "$rc" = 1 ] && grep -q "^PENDING.*web/.next" "$OUT" && grep -q "^PENDING_N=1" "$OUT"'
"$FIX" decide "<작업 폴더>/web/.next" 삭제 >/dev/null; t_rc "답을 기록하면 0" 0 "$FIX" followup "$TMP/drill30b.tsv"
R31="$MAC_CARE_ROOT/trash/2026-03-31_0000"; mkdir -p "$R31"
printf '/a\t/x/a\t1\tB\txcode_arch\tt\n/b\tevict\t1\tB\ticloud_evict\tt\n' > "$R31/manifest.tsv"
t_true "보관소 내용을 쉬운 말로 · 실제 든 것만" '"$FIX" status | grep "^2026-03-31_0000" | grep -q "앱 배포 기록.* 1개$"'
mkdir -p "$H/Library/CloudStorage/Dropbox-t"; dd if=/dev/zero of="$H/Library/CloudStorage/Dropbox-t/a.bin" bs=1024 count=20480 2>/dev/null
cloud31() { python3 -I -c "import sys,importlib.util as u;sp=u.spec_from_file_location('d',sys.argv[1]);m=u.module_from_spec(sp);sp.loader.exec_module(m);m.is_dataless=(lambda p:True) if sys.argv[2]=='1' else m.is_dataless;m.drill_system(5);[print(*r,sep='\t') for r in m.ROWS]" "$DRILL" "$1"; }
t_true "클라우드 전용 파일이 있으면 「맥 사본」" 'cloud31 1 | grep -q "클라우드 맥 사본: Dropbox-t.*이미 스트리밍"'
t_true "없으면 단정하지 않음" 'cloud31 0 | grep -q "클라우드 동기화: Dropbox-t.*확인하지 못했다"'
D31="$(cd "$HERE/../.." && pwd)/skills/ops/optimize-mac/command.md"
t_true "스킬 문서에 네 절차가 있음" 'grep -q "5GB 이상은 폴더마다 반드시 묻는다" "$D31" && grep -q "무엇이 들었고 지우면 무엇을 잃는지" "$D31" && grep -q "창고가 거의 다 비워진다" "$D31" && grep -q "이미 스트리밍이다" "$D31"'

echo
echo "PASS=$PASS FAIL=$FAIL (임시 폴더: $TMP)"
[ $FAIL -eq 0 ] && rm -rf "$TMP"
[ $FAIL -eq 0 ]
