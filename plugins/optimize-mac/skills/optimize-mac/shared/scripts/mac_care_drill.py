#!/usr/bin/env python3
"""mac_care_drill.py — 사용자가 지정한 저장 공간 분류를 하위 항목까지 쪼개 분석하고, 추가 개선 여부를 판정한다(읽기 전용).

사용:  mac_care_drill.py <분류>... [--top N]
  분류: photos(사진) developer(개발자) system(시스템 데이터) documents(문서) apps(응용 프로그램) music(음악 생성)
출력(탭):  CAT  ITEM  KB  GRADE  PATH  NOTE
  GRADE: A 자동 · B 승인(mac_care_fix.sh 의 B 항목ID 를 NOTE 앞에 [id] 로 적는다) · C 안내 · R 보고만 · X 금지(~/Documents/[1.개인]·조사관련·<작업 폴더>)
마지막 줄들: SUMMARY  <CAT>  improvable_kb=<A+B+C>  blocked_kb=<R+X>  total_kb=<합>
원칙: 아무것도 바꾸지 않는다. 조사 관련 폴더·<작업 폴더> 은 크기만 재고 X 로 둔다(2026-10-17 사용자 지시).
  <작업 폴더> 안의 1GB 이상 임시 저장물은 C 로 따로 보인다 — 지우는 것은 사용자가 그 폴더를 허락했을 때만(2026-12-27).
"""
import os, sys, subprocess, re, glob, time, plistlib, unicodedata
def nfc(t): return unicodedata.normalize("NFC", t or "")  # macOS 파일 이름은 NFD — 비교 전에 맞춘다(2026-10-18)

HOME = os.path.expanduser("~")
CATS = ["photos", "developer", "system", "documents", "apps", "music"]

def du(p):
    try:
        out = subprocess.run(["du", "-skx", p], capture_output=True, text=True, timeout=900).stdout.split()
        return int(out[0]) if out else 0
    except Exception:
        return 0

def short(p): return p.replace(HOME, "~")

def forbidden(p):
    p = nfc(p)
    if p == HOME + "/Documents/[1.개인]" or p.startswith(HOME + "/Documents/[1.개인]/"): return "개인 폴더 — 전혀 건드리지 않는다(2026-11-22 사용자 지시)"
    if "조사관련" in p: return "조사 관련 폴더 — 어떤 경우에도 건드리지 않는다"
    if p == HOME + "/coding" or p.startswith(HOME + "/coding/"): return "프로젝트 폴더 — 어떤 경우에도 건드리지 않는다"
    return None

ROWS = []
MIN_KB = 10 * 1024  # 10MB 미만은 표에서 뺀다(0 줄이 결론을 가린다)
APPLE_SYS = {"fileprovider", "clouddocs", "addressbook", "callhistorydb", "knowledge", "dock", "icdd", "ubiquity", "callhistorytransactions", "crashreporter", "accounts", "syncservices"}
def running_cmdlines():
    try: return subprocess.run(["ps", "-Ao", "command"], capture_output=True, text=True, timeout=10).stdout
    except Exception: return ""
PS = running_cmdlines()
def row(cat, item, path, grade, note, kb=None):
    if path and os.path.basename(path).startswith((".DS_Store", ".localized")): return
    if kb is None: kb = du(path) if path and os.path.exists(path) else 0
    if kb < MIN_KB and not item.startswith("Time Machine"): return
    f = forbidden(path or "")
    if f: grade, note = "X", f
    ROWS.append((cat, item, kb, grade, short(path or "-"), note))

def children(p):
    try: return [os.path.join(p, n) for n in os.listdir(p)]
    except Exception: return []

def gradle_in_use():
    vers = set()
    for f in glob.glob(HOME + "/coding/**/gradle-wrapper.properties", recursive=True):
        try:
            m = re.search(r"gradle-([0-9.]+)-", open(f, errors="ignore").read())
            if m: vers.add(m.group(1))
        except Exception: pass
    return vers

def last_used_days(app):
    try:
        out = subprocess.run(["mdls", "-name", "kMDItemLastUsedDate", "-raw", app], capture_output=True, text=True, timeout=10).stdout.strip()
        if not out or out == "(null)": return None
        t = time.mktime(time.strptime(out[:19], "%Y-%m-%d %H:%M:%S"))
        return int((time.time() - t) / 86400)
    except Exception: return None

def installed_app_names():
    names = set()
    for d in ("/Applications", HOME + "/Applications", "/System/Applications"):
        for a in glob.glob(d + "/*.app") + glob.glob(d + "/*/*.app"):
            n = os.path.basename(a)[:-4].lower(); names.add(n)
            try:
                bid = plistlib.load(open(a + "/Contents/Info.plist", "rb")).get("CFBundleIdentifier", "")
                if bid: names.add(bid.lower())
            except Exception: pass
    return names

# ───────────────────────── 분류별 규칙 ─────────────────────────
def drill_photos(top):
    lib = next(iter(glob.glob(HOME + "/Pictures/*.photoslibrary")), None)
    if lib:
        # iCloud 업로드 비율 — 보관함 DB 를 읽기 전용(immutable)으로 연다. 최적화 설정 자체는 읽을 자리가 없다(2026-10-18 실측)
        total = synced = None
        try:
            out = subprocess.run(["sqlite3", "-readonly", f"file:{lib}/database/Photos.sqlite?immutable=1",
                                  "select count(*), sum(case when ZCLOUDLOCALSTATE=1 then 1 else 0 end) from ZASSET"],
                                 capture_output=True, text=True, timeout=30).stdout.strip().split("|")
            total, synced = int(out[0]), int(out[1] or 0)
        except Exception: pass
        if total and synced / total >= 0.95:
            row("photos", f"원본 사진·영상(originals) — iCloud 업로드 {synced/total*100:.1f}%", lib + "/originals", "R",
                "iCloud 사진이 켜져 있고 거의 다 올라가 있다. 「Mac 저장 공간 최적화」가 켜져 있으면 macOS 가 공간이 부족하다고 판단할 때 원본을 작은 사본으로 저절로 바꾼다 — 강제로 실행할 방법은 없다(추가로 할 일 없음). 꺼져 있다면 사진 앱 > 설정 > iCloud 에서 켠다")
        elif total:
            row("photos", f"원본 사진·영상(originals) — iCloud 업로드 {synced/total*100:.1f}%", lib + "/originals", "C",
                "iCloud 에 다 올라가지 않았다. 사진 앱 > 설정 > iCloud 에서 「iCloud 사진」과 「Mac 저장 공간 최적화」를 켜면 업로드가 끝난 뒤 원본이 작은 사본으로 바뀐다(iCloud 용량 확인). 폴더를 직접 건드리면 보관함이 깨진다")
        else:
            row("photos", "원본 사진·영상(originals)", lib + "/originals", "C",
                "iCloud 상태를 읽지 못했다. 사진 앱 > 설정 > iCloud 에서 「Mac 저장 공간 최적화」가 켜져 있는지 확인. 폴더를 직접 건드리면 보관함이 깨진다")
        row("photos", "미리보기·편집본(resources)", lib + "/resources", "R", "사진 앱이 관리하는 미리보기·편집 결과. 원본을 최적화하면 함께 줄어든다 — 직접 건드리지 않는다")
        row("photos", "사진 데이터베이스(database)", lib + "/database", "R", "보관함 색인 — 건드리면 보관함이 깨진다")
        rest = du(lib) - sum(r[2] for r in ROWS if r[0] == "photos")
        row("photos", "보관함 기타", lib, "R", "얼굴 인식·장면 분석 결과 등", kb=max(0, rest))
    for p in children(HOME + "/Pictures"):
        if p == lib: continue
        row("photos", "사진 폴더: " + os.path.basename(p), p, "B" if os.path.isdir(p) else "R", "[dup_content] 사용자 폴더 — 중복이 있으면 항목별 승인")

def drill_developer(top):
    use = gradle_in_use()
    for p in sorted(children(HOME + "/.android/avd")):
        if p.endswith(".avd") and ("-avd " + os.path.basename(p)[:-4]) in PS:
            row("developer", "안드로이드 에뮬레이터: " + os.path.basename(p)[:-4] + " (지금 실행 중)", p, "R", "켜져 있는 기기 — 남긴다")
        elif p.endswith(".avd"):
            row("developer", "안드로이드 에뮬레이터: " + os.path.basename(p)[:-4], p, "B",
                "[android_avd] 에뮬레이터 디스크·스냅샷. 안 쓰는 기기만 옮긴다 — 되돌리면 그대로 켜진다. 쓰는 기기는 「Cold Boot」 스냅샷만 지워도 수 GB 줄어든다(Android Studio > Device Manager > Wipe Data 는 하지 않는다)")
    for p in sorted(children(HOME + "/Library/Android/sdk/system-images")):
        row("developer", "SDK 시스템 이미지: " + os.path.basename(p), p, "B", "[android_sdk_img] 에뮬레이터를 만드는 원본. 그 판을 쓰는 에뮬레이터가 없을 때만 옮긴다 — SDK Manager 로 다시 받을 수 있다")
    for n in ("ndk", "emulator", "build-tools", "platforms", "platform-tools", "sources", "cmake"):
        p = HOME + "/Library/Android/sdk/" + n
        if os.path.exists(p): row("developer", "Android SDK " + n, p, "C", "SDK Manager 에서 안 쓰는 판만 제거(빌드 설정이 요구하는 판은 남긴다 — P4)")
    for p in sorted(children(HOME + "/.gradle/caches")):
        v = os.path.basename(p)
        if re.match(r"^\d+(\.\d+)+$", v):
            if v in use: row("developer", "Gradle " + v + " (사용 중)", p, "R", "프로젝트 gradle-wrapper 가 쓰는 판 — 남긴다")
            else: row("developer", "Gradle " + v + " (사용 안 함)", p, "B", "[gradle] 어느 프로젝트 wrapper 도 이 판을 쓰지 않는다 — 옮겨도 빌드 영향 없음")
        elif v == "modules-2": row("developer", "Gradle 의존성 캐시(modules-2)", p, "B", "[gradle] 공용 라이브러리 캐시 — 옮기면 다음 빌드 때 다시 받는다(네트워크·시간)")
    devs = HOME + "/Library/Developer/CoreSimulator/Devices"
    row("developer", "iOS 시뮬레이터(남은 기기)", devs, "B", "[simulators] 최근 쓴 기기만 남은 상태 — 더 줄이려면 기기별 승인")
    for n, g, note in ((".npm", "A", "[npm_cache] npm 이 내려받아 둔 사본 — 다음 설치 때 다시 받는다"), (".cache", "B", "[dot_cache] 모델·패키지 저장소 — 하위별 승인"),
                       (".espressif", "C", "ESP-IDF 툴체인 — idf_tools.py 로 안 쓰는 판만 제거(P4)"), (".pub-cache", "C", "Flutter 패키지 — flutter pub cache clean 은 사용자 판단"),
                       (".cocoapods", "C", "CocoaPods 저장소 — pod cache clean 은 사용자 판단"), (".local", "R", "uv·pipx 등 실행 파일 — 건드리지 않는다"),
                       (".pyenv", "C", "Python 판들 — 안 쓰는 판만 pyenv uninstall(P4)"), (".bun", "C", "bun 캐시 — bun pm cache rm 은 사용자 판단")):
        p = HOME + "/" + n
        if os.path.exists(p): row("developer", n, p, g, note)
    for n, g, note in (("Xcode/DerivedData", "A", "[xcode_dd] 빌드 찌꺼기"), ("Xcode/Archives", "B", "[xcode_arch] 배포 기록 — 옛 판만"),
                       ("Xcode/iOS DeviceSupport", "B", "[xcode_devsup] 연결했던 기기용 기호 파일")):
        p = HOME + "/Library/Developer/" + n
        if os.path.exists(p): row("developer", n, p, g, note)

CLOUDDOCS = HOME + "/Library/Mobile Documents/com~apple~CloudDocs"
GB = 1000000  # KB
CODE_TEMP_LABEL = "코드 폴더 임시 저장물: "

def icloud_synced(p):
    """iCloud 가 관리하는 자리인가 — iCloud Drive 안이거나, 「데스크탑 및 문서」 동기화로 iCloud 가 맡은 폴더."""
    if p.startswith(CLOUDDOCS + "/"): return True
    for top in (HOME + "/Documents", HOME + "/Desktop"):
        if p == top or p.startswith(top + "/"):
            try:
                v = subprocess.run(["xattr", "-p", "com.apple.file-provider-domain-id", top], capture_output=True, text=True, timeout=5).stdout
            except Exception: return False
            return "CloudDocs" in v
    return False

def last_change_days(p):
    """안의 파일이 마지막으로 바뀐 뒤 지난 날 — Finder 가 만드는 .DS_Store 는 뺀다(2026-11-22 실측: 이것 때문에 6개월 안 쓴 폴더가 「최근 수정」으로 보였다)."""
    newest = 0
    for d, _, fs in os.walk(p):
        for f in fs:
            if f == ".DS_Store": continue
            try: newest = max(newest, os.lstat(os.path.join(d, f)).st_mtime)
            except OSError: pass
    return None if not newest else int((time.time() - newest) // 86400)

def icloud_rows(cat, base, top, skip=()):
    """iCloud 폴더 중 맥에 내려와 있는 1GB 이상 덩어리를 찾는다 — 큰 하위가 있으면 내려가서 더 잘게(최대 4단계).
    맥 사본 비우기(B · icloud_evict): 클라우드에만 두고 열면 다시 받는다. 최근 30일 안에 바뀐 폴더는 지금 쓰는 것이라 R."""
    out = []
    def walk(p, depth):
        kids = [(du(q), q) for q in children(p) if os.path.isdir(q) and os.path.basename(q) not in skip]
        big = [(k, q) for k, q in kids if k >= GB]
        if big and depth < 4 and not forbidden(p):
            for k, q in big: walk(q, depth + 1)
        else:
            k = du(p)
            if k >= GB: out.append((k, p))
    walk(base, 0)
    for kb, p in sorted(out, reverse=True)[:top]:
        days = last_change_days(p)
        when = "바뀐 기록 없음" if days is None else f"마지막 수정 {days}일 전"
        if days is not None and days < 30:
            row(cat, "iCloud 맥 사본: " + short(p), p, "R", f"iCloud 에 있는 파일의 맥 사본 · {when} — 지금 쓰는 폴더라 비우지 않는다(열 때마다 다시 받게 된다)", kb=kb)
        else:
            stale = " · 6개월 넘게 안 바뀜 — 아예 지울지도 사용자에게 묻는다" if days is None or days >= 180 else ""
            row(cat, "iCloud 맥 사본: " + short(p), p, "B", f"[icloud_evict] iCloud 에 있는 파일의 맥 사본 · {when}{stale} — 비우면 클라우드에만 남고 열면 다시 받는다", kb=kb)

def is_dataless(p):
    """클라우드에만 있고 맥에는 이름만 있는 파일인가(SF_DATALESS)."""
    try: return bool(getattr(os.lstat(p), "st_flags", 0) & 0x40000000)
    except OSError: return False

def is_streaming(base):
    """클라우드에만 있는 파일이 하나라도 있으면 이미 스트리밍이다. 없으면 «모름»이다."""
    return any(is_dataless(os.path.join(d, f)) for d, _, fs in os.walk(base) for f in fs)

def drill_system(top):
    md = HOME + "/Library/Mobile Documents"
    if os.path.exists(md):
        kids = sorted(((du(p), p) for p in children(md)), reverse=True)
        for kb, p in kids[:top]:
            b = os.path.basename(p)
            name = "iCloud Drive(데스크탑·문서 포함)" if b == "com~apple~CloudDocs" else "iCloud 앱 저장소: " + b
            row("system", name, p, "C",
                "iCloud 파일의 로컬 사본. 시스템 설정 > Apple 계정 > iCloud > Drive > 「Mac 저장 공간 최적화」를 켜면 오래 안 연 파일은 클라우드에만 둔다(필요하면 다시 받음). 폴더를 직접 옮기거나 지우면 iCloud 에서도 지워진다 — 절대 직접 건드리지 않는다", kb=kb)
    if os.path.isdir(CLOUDDOCS): icloud_rows("system", CLOUDDOCS, top, skip=("Documents", "Desktop"))
    cs = HOME + "/Library/CloudStorage"
    for p in children(cs):
        if is_streaming(p):
            row("system", "클라우드 맥 사본: " + os.path.basename(p), p, "C",
                "이미 스트리밍으로 쓰는 중 — 내려온 사본만 비우면 된다(Finder 에서 폴더 오른쪽 클릭 > 다운로드 항목 제거). 업로드가 끝난 것만. 직접 지우면 클라우드에서도 지워진다")
        else:
            row("system", "클라우드 동기화: " + os.path.basename(p), p, "C",
                "Google Drive·OneDrive 등의 로컬 사본. 스트리밍인지 확인하지 못했다 — 앱 설정을 먼저 본다. 직접 지우면 클라우드에서도 지워진다")
    asup = HOME + "/Library/Application Support"
    inst = installed_app_names()
    for kb, p in sorted(((du(p), p) for p in children(asup)), reverse=True)[:top]:
        b = os.path.basename(p); bl = b.lower()
        apple = bl.startswith("com.apple") or bl in APPLE_SYS
        orphan = not apple and not any(bl == n or bl in n or n in bl for n in inst if len(n) > 3)
        if b in ("MobileSync",): row("system", "iPhone 백업", p, "B", "[ios_backup] Finder > 기기 > 백업 관리에서 옛 백업만", kb=kb)
        elif apple: row("system", "macOS 구성 요소: " + b, p, "R", "애플 시스템 데이터 — 건드리지 않는다", kb=kb)
        elif orphan: row("system", "지원 폴더(설치된 앱 없음?): " + b, p, "B", "[app_support] 이 이름의 앱을 찾지 못했다 — 지운 앱의 잔재일 수 있다. 정체를 확인한 뒤 승인", kb=kb)
        else: row("system", "앱 지원 폴더: " + b, p, "R", "설치된 앱의 데이터 — 앱 안에서 정리(설정·캐시 비우기)", kb=kb)
    for n, g, note in (("Containers", "R", "샌드박스 앱 데이터 — 앱 안에서 정리"), ("Group Containers", "R", "앱 그룹 공유 데이터"),
                       ("Caches", "B", "[user_caches] 앱 캐시 — 하위별 승인"), ("Mail", "C", "메일 앱 > 설정 > 계정 > 첨부 파일 다운로드: 「최근」 또는 「없음」"),
                       ("Messages", "C", "시스템 설정 > Apple 계정 > iCloud > 메시지 켜기, 메시지 앱 > 설정 > 메시지 보관: 1년"), ("Metadata", "R", "Spotlight 색인 등"),
                       ("pnpm", "B", "[pnpm_prune] pnpm 전역 저장소 — 설치용 부품 창고. 프로젝트가 복사본을 쓰면 거의 다 비워진다 — 설치된 부품은 그대로, 다음 설치 때 다시 받는다(pnpm store prune)")):
        p = HOME + "/Library/" + n
        if os.path.exists(p): row("system", "~/Library/" + n, p, g, note)
    for p in ("/opt/homebrew", "/usr/local"):
        if os.path.isdir(p + "/Cellar"): row("system", "Homebrew 설치본", p, "C", "brew autoremove·안 쓰는 패키지 제거는 사용자 판단(P4)")
    try:
        n = subprocess.run(["tmutil", "listlocalsnapshots", "/"], capture_output=True, text=True, timeout=20).stdout.count("com.apple")
        row("system", f"Time Machine 로컬 스냅샷 {n}개", "", "R", "크기는 관리자 권한 없이 못 잰다 — 공간이 모자라면 macOS 가 자동으로 지운다", kb=0)
    except Exception: pass

# 도구가 다시 만드는 폴더 이름. temporary 는 원본 자료가 섞일 수 있어 안내 문구를 달리한다.
CODE_TEMP = {".next", ".turbo", "node_modules", "build", "DerivedData", ".gradle", "dist", ".venv", "venv", "target", "Pods", ".cxx", ".dart_tool", "temporary"}
CODE_MIN_KB = GB

def code_temp_rows(base):
    """코드 폴더 안의 1GB 이상 임시 저장물을 따로 보인다 — 지우지 않고 C(안내)로만. 돌려주는 값은 그 합(KB).
    2026-12-27 실측: 합계 244GB 만 보여, 그 안의 개발 캐시 185GB 를 놓쳤다."""
    total = 0
    for d, subs, _ in os.walk(base):
        for n in [n for n in subs if n in CODE_TEMP]:
            p = os.path.join(d, n); kb = du(p)
            if kb < CODE_MIN_KB or "조사관련" in nfc(p): continue
            note = ("프로젝트 임시 폴더 — 원본 자료가 섞였는지 확인한 뒤 사용자에게 묻는다" if n == "temporary"
                    else "빌드·설치 때 다시 만들어지는 폴더 — 쓰는 중인지 확인하고 사용자에게 묻는다")
            ROWS.append(("documents", CODE_TEMP_LABEL + short(p), kb, "C", short(p), note + ". 교정기는 코드 폴더를 거부한다(종료코드 65)")); total += kb
        subs[:] = [n for n in subs if n not in CODE_TEMP and n != ".git"]
    return total

def drill_documents(top):
    for kb, p in sorted(((du(p), p) for p in children(HOME) if os.path.basename(p) not in ("Library", "Pictures", "Applications", ".mac-care", ".Trash") and not os.path.basename(p).startswith(".")), reverse=True)[:top]:
        b = os.path.basename(p)
        if b == "Documents" or b == "Desktop":
            def holds_forbidden(q):  # 아래 두 단계 안에 조사관련 폴더가 있나
                return any("조사관련" in nfc(os.path.basename(x)) for x in children(q) + [y for c in children(q) for y in children(c)])
            items = []
            for q in children(p):
                if os.path.isdir(q) and "조사관련" not in nfc(q) and holds_forbidden(q): items += children(q)  # 펼쳐서 조사관련만 따로 「금지」로
                else: items.append(q)
            for kb2, p2 in sorted(((du(q), q) for q in items), reverse=True)[:top]:
                row("documents", short(p2), p2, "R", "내 자료 폴더 — 통째로 정리하지 않는다. 안의 중복 파일만 /optimize-mac 가 따로 찾아 하나씩 묻는다", kb=kb2)
            if icloud_synced(p): icloud_rows("documents", p, top)
        elif b == "coding": row("documents", "<작업 폴더>", p, "X", "", kb=kb - code_temp_rows(p))  # 따로 보인 만큼 빼서 두 번 세지 않는다
        elif b == "Movies": row("documents", "~/Movies", p, "C", "큰 영상 — 외장 디스크로 옮기면 줄어든다(직접 옮긴 뒤 원본을 지운다)", kb=kb)
        elif b == "Downloads": row("documents", "~/Downloads", p, "B", "[downloads_old] 90일 넘은 설치 파일만", kb=kb)
        else: row("documents", short(p), p, "R", "사용자·도구 폴더 — 내용 확인 전에는 보고만", kb=kb)

def drill_apps(top):
    """판정은 mac_care_apps.py 한 곳에서 한다 — 여기서 따로 재면 「계속 쓴다」고 한 앱이 다시 후보로 나온다(2026-11-05)."""
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        out = subprocess.run([sys.executable, "-I", here + "/mac_care_apps.py"], capture_output=True, text=True, timeout=300)
        lines = out.stdout.splitlines() if out.returncode in (0, 2) else None
    except Exception:
        lines = None
    if lines is None:
        row("apps", "앱 판정 실패 — mac_care_apps.py 를 직접 실행해 원인을 본다", "", "C", "확인하지 못함", kb=0)
        return
    rows = [l.split("\t") for l in lines if l.startswith("APP\t")]
    for r in sorted(rows, key=lambda x: -int(x[4]))[:top]:
        cls, n, path, kb, days = r[1], r[2], r[3], int(r[4]), r[5]
        when = "사용일 기록 없음" if days == "-" else f"{days}일 전 사용"
        if cls in ("kr_security", "never", "unused", "rare"):
            row("apps", f"{n} ({when})", path, "B", f"[unused_apps] {r[11]} — 앱마다 묻고 정리", kb=kb)
        elif cls == "unknown":
            row("apps", f"{n} ({when})", path, "R", "사용일을 읽지 못함 — 쓰는 앱인지 단정 못 함", kb=kb)
        elif cls == "keep":
            row("apps", f"{n} ({when})", path, "R", "계속 쓰기로 한 앱", kb=kb)
        elif cls == "protect":
            row("apps", f"{n} ({when})", path, "R", "애플 앱·도구 버전 — 손대지 않음", kb=kb)
        else:
            row("apps", f"{n} ({when})", path, "R", "쓰는 앱 — 남긴다", kb=kb)

def drill_music(top):
    for p in (HOME + "/Library/Application Support/GarageBand", HOME + "/Library/Application Support/Logic", "/Library/Application Support/GarageBand", "/Library/Application Support/Logic", "/Library/Audio/Apple Loops"):
        if os.path.exists(p): row("music", short(p), p, "C", "GarageBand·Logic 사운드 라이브러리 — 앱 > 사운드 라이브러리 > 「설치된 사운드 재배치/제거」에서 정리(앱을 안 쓰면 앱째 삭제 시 함께)")

def main():
    args = sys.argv[1:]; top = 12
    if "--top" in args:
        i = args.index("--top"); top = int(args[i + 1]); del args[i:i + 2]
    cats = [a for a in args if a in CATS]
    bad = [a for a in args if a not in CATS]
    if not cats or bad:
        print(f"사용법: mac_care_drill.py <{'|'.join(CATS)}>... [--top N] — 받은 인자: {' '.join(sys.argv[1:])}", file=sys.stderr); sys.exit(64)
    for c in cats: globals()["drill_" + c](top)
    for r in ROWS: print("\t".join(str(x) for x in r))
    for c in cats:
        rs = [r for r in ROWS if r[0] == c]
        imp = sum(r[2] for r in rs if r[3] in ("A", "B", "C")); blk = sum(r[2] for r in rs if r[3] in ("R", "X"))
        print(f"SUMMARY\t{c}\timprovable_kb={imp}\tblocked_kb={blk}\ttotal_kb={imp + blk}\t-")

if __name__ == "__main__":
    main()
