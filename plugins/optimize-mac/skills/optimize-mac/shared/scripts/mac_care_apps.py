#!/usr/bin/env python3
"""mac_care_apps.py — /optimize-mac 의 앱 목록 검사기. 설치된 앱을 재서 정리 후보를 가린다. **읽기만** 한다.

정리 단위
  /Applications/<앱>.app · ~/Applications/<앱>.app 은 앱 하나가 한 단위다.
  /Applications/<폴더>/ 안에 앱이 있으면 폴더째 한 단위다(게임 데이터·제거 프로그램이 같이 있어 앱만 빼면 깨진다).

판정(CLASS)
  protect     맥 기본 애플 앱(App Store 에서 따로 받은 애플 앱은 일반 앱처럼 판정)·Xcode·Python(도구 버전 불변 P4)·Claude — 후보로 내지 않는다
  keep        사용자가 「남긴다」고 한 앱(~/.mac-care/keep_apps.txt) — 다시 묻지 않는다
  kr_security 금융·공공 사이트용 보안 프로그램 — 항상 떠 있어 사용일로 판단할 수 없어 따로 묻는다
  never       설치 90일 넘었는데 사용 기록 없음
  unused      마지막 사용 90일 이상
  rare        마지막 사용 30~89일 + 사용 횟수 3회 이하
  active      쓰는 앱 또는 최근 설치 — 후보 아님
  unknown     사용일·설치일을 모두 읽지 못함 — 후보로 올리지도, 쓰는 앱으로 치지도 않는다

출력(stdout, 탭 12열)
  APP  CLASS NAME PATH KB LAST_DAYS USES SOURCE ACTION RUNNING BUNDLE NOTE
  LEFT leftover <앱 이름> PATH KB - - - app_leftovers 0 BUNDLE NOTE      후보 앱이 ~/Library 에 남긴 데이터(이름이 정확히 같은 것만)
  SUMMARY candidates N KB=<합계> unknown=<모름 수> ...
  ACTION = vendor:<제거 프로그램 경로> | brew:<토큰> | move | move_admin | none

--cards  후보마다 질문 재료를 쉬운 말로 낸다(탭 8열): CARD 이름 마지막사용 사용빈도 용량 지우면 추천 주의
         기술 용어(경로·번들 ID·KB)를 쓰지 않는다. 「무엇을 하는 앱인지」는 스크립트가 모르므로 Claude 가 붙인다.

종료코드  0 모름 없음 · 2 모름 1건 이상 · 64 잘못된 인자
환경변수  MAC_CARE_ROOT · MAC_CARE_APPS_ROOT(기본 /Applications) · MAC_CARE_APPS_META(테스트용 사용일 JSON) · MAC_CARE_APPS_NO_BREW
"""
import datetime, glob, json, os, plistlib, re, subprocess, sys

HOME = os.path.expanduser("~")
APPS_ROOT = os.environ.get("MAC_CARE_APPS_ROOT", "/Applications")
ROOT = os.environ.get("MAC_CARE_ROOT", HOME + "/.mac-care")
KEEP_FILE = ROOT + "/keep_apps.txt"
META_FILE = os.environ.get("MAC_CARE_APPS_META")
CANDIDATE = ("kr_security", "never", "unused", "rare")
KR_SECURITY = re.compile(
    r"astx|ahnlab|(^|[^a-z])raon|nprotect|anysign|magicline|veraport|ipinside|touchen|crossex|keysharp|kscertrelay"
    r"|delfino|wizvera|interezen|markany|softforum|softcamp|initech|inisafe|xecure", re.I)
DEVTOOL = re.compile(r"^(xcode|python|claude)\b", re.I)  # 지금 쓰는 도구는 사용일과 무관하게 후보에서 뺀다
UNINSTALLER = re.compile(r"un-?install", re.I)
CLASS_NOTE = {
    "protect": "애플 앱·도구 버전 — 손대지 않는다",
    "keep": "남기기로 한 앱",
    "kr_security": "금융·공공 사이트용 보안 프로그램 — 항상 떠 있어 사용일로 판단 못 함. 해당 사이트를 안 쓰면 삭제 권장, 필요할 때 사이트가 다시 설치한다",
    "never": "설치 90일이 넘었는데 사용 기록 없음",
    "unused": "90일 이상 안 씀",
    "rare": "30일 이상 안 썼고 사용 3회 이하",
    "active": "사용 중이거나 최근 설치",
    "unknown": "사용일을 읽지 못함 — 사용자 확인 필요",
}


def du_kb(path):
    try:
        out = subprocess.run(["du", "-sk", path], capture_output=True, text=True, timeout=120).stdout
        return int(out.split()[0]) if out else 0
    except Exception:
        return 0


def bundle_id(app):
    try:
        with open(app + "/Contents/Info.plist", "rb") as f:
            return plistlib.load(f).get("CFBundleIdentifier", "") or ""
    except Exception:
        return ""


def days_since(raw):
    if not raw or raw == "(null)":
        return None
    try:
        t = datetime.datetime.strptime(raw.strip(), "%Y-%m-%d %H:%M:%S %z")
        return int((datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() // 86400)
    except ValueError:
        return None


def load_test_meta():
    if not META_FILE:
        return None
    with open(META_FILE, encoding="utf-8") as f:
        return json.load(f)


def spotlight(path, test_meta):
    """(마지막 사용 경과일, 사용 횟수, 설치 경과일). 읽지 못하면 None."""
    if test_meta is not None:
        m = test_meta.get(path, {})
        return m.get("days"), m.get("uses"), m.get("added_days")
    try:
        out = subprocess.run(
            ["mdls", "-raw", "-name", "kMDItemLastUsedDate", "-name", "kMDItemUseCount", "-name", "kMDItemDateAdded",
             "-name", "kMDItemFSCreationDate", path],
            capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return None, None, None
    # mdls -raw 는 값을 이름의 알파벳 순(DateAdded · FSCreationDate · LastUsedDate · UseCount)으로 NUL 구분해 낸다
    parts = out.split("\0")
    if len(parts) < 4:
        return None, None, None
    uses = int(parts[3]) if parts[3].strip().isdigit() else None
    # 추가일은 맥 업데이트·옮기기 때 한날로 다시 매겨진다(2026-11-22 실측: 앱 44개 중 36개가 09-09) — 더 이른 날을 쓴다
    added = [d for d in (days_since(parts[0]), days_since(parts[1])) if d is not None]
    return days_since(parts[2]), uses, (max(added) if added else None)


def brew_app_tokens():
    if os.environ.get("MAC_CARE_APPS_NO_BREW"):
        return {}
    try:
        env = dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1")
        out = subprocess.run(["brew", "info", "--cask", "--installed", "--json=v2"],
                             capture_output=True, text=True, timeout=90, env=env).stdout
        mapping = {}
        for cask in json.loads(out).get("casks", []):
            for art in cask.get("artifacts", []):
                for name in (art.get("app") or []) if isinstance(art, dict) else []:
                    if isinstance(name, str):
                        mapping[os.path.basename(name)] = cask["token"]
        return mapping
    except Exception:
        return {}


def read_keep():
    try:
        with open(KEEP_FILE, encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    except OSError:
        return set()


def launch_items():
    """(라벨, 실행 경로) 목록 — 앱을 옮겨도 남는 백그라운드 구성을 찾는다."""
    items = []
    for d in ("/Library/LaunchDaemons", "/Library/LaunchAgents", HOME + "/Library/LaunchAgents"):
        for p in glob.glob(d + "/*.plist"):
            try:
                with open(p, "rb") as f:
                    pl = plistlib.load(f)
                args = pl.get("ProgramArguments") or [pl.get("Program", "")]
                items.append((pl.get("Label", ""), str(args[0]) if args else ""))
            except Exception:
                continue
    return items


def collect_units():
    """정리 단위 목록: dict(name, path, apps, uninstallers)."""
    units, loose_uninstallers = [], []
    for root in (APPS_ROOT, HOME + "/Applications"):
        if not os.path.isdir(root):
            continue
        for entry in sorted(os.listdir(root)):
            path = os.path.join(root, entry)
            if entry.startswith(".") or os.path.islink(path):
                continue
            if entry.endswith(".app"):
                if UNINSTALLER.search(entry):
                    loose_uninstallers.append(path)
                else:
                    units.append({"name": entry[:-4], "path": path, "apps": [path], "uninstallers": []})
            elif os.path.isdir(path) and root == APPS_ROOT:
                found = glob.glob(glob.escape(path) + "/*.app") + glob.glob(glob.escape(path) + "/*/*.app")
                uninst = [a for a in found if UNINSTALLER.search(os.path.basename(a))]
                apps = [a for a in found if a not in uninst]
                if apps or uninst or KR_SECURITY.search(entry):
                    units.append({"name": entry, "path": path, "apps": apps, "uninstallers": uninst})
    for u in loose_uninstallers:
        stem = UNINSTALLER.sub("", os.path.basename(u)[:-4]).strip(" -_").lower()
        for unit in units:
            if stem and stem in unit["name"].lower():
                unit["uninstallers"].append(u)
                break
    return units


def classify(unit, bundles, days, uses, added, keep, appstore=False):
    joined = unit["name"] + " " + " ".join(bundles)
    # 애플 앱 보호는 맥 기본 앱만 — App Store 에서 따로 받은 것(Configurator·Pages 등)은 일반 앱처럼 본다
    if (not appstore and any(b.startswith("com.apple.") for b in bundles)) or DEVTOOL.search(unit["name"]):
        return "protect"
    if unit["path"] in keep or keep.intersection(bundles):
        return "keep"
    if KR_SECURITY.search(joined):
        return "kr_security"
    if days is None:
        if added is None:
            return "unknown"
        return "never" if added >= 90 else "active"
    if days >= 90:
        return "unused"
    if days >= 30 and (uses or 0) <= 3:
        return "rare"
    return "active"


def needs_admin(path):
    try:
        return not os.access(os.path.dirname(path), os.W_OK) or os.stat(path).st_uid != os.getuid()
    except OSError:
        return True


def leftovers(unit, bundles):
    """이름이 정확히 같은 데이터만 — 비슷한 이름은 다른 앱 것일 수 있어 잡지 않는다."""
    lib = HOME + "/Library"
    names = [os.path.basename(a)[:-4] for a in unit["apps"]]
    if unit["path"] not in unit["apps"]:
        names.append(unit["name"])
    paths = []
    for b in bundles:
        paths += [f"{lib}/Application Support/{b}", f"{lib}/Caches/{b}", f"{lib}/Preferences/{b}.plist",
                  f"{lib}/Saved Application State/{b}.savedState", f"{lib}/Containers/{b}",
                  f"{lib}/HTTPStorages/{b}", f"{lib}/WebKit/{b}", f"{lib}/Logs/{b}"]
    for n in names:
        paths += [f"{lib}/Application Support/{n}", f"{lib}/Caches/{n}", f"{lib}/Logs/{n}"]
    return sorted({p for p in paths if os.path.exists(p)})


def clean(text):
    return str(text).replace("\t", " ").replace("\n", " ")


def plain_when(days):
    if days in ("-", None):
        return "쓴 기록 없음"
    days = int(days)
    if days == 0:
        return "오늘"
    if days < 30:
        return f"{days}일 전"
    if days < 365:
        return f"약 {round(days / 30)}개월 전"
    return f"약 {round(days / 365, 1):g}년 전"


def plain_uses(uses):
    if uses in ("-", None):
        return "기록 없음"
    uses = int(uses)
    if uses <= 5:
        return f"거의 안 씀({uses}번)"
    if uses <= 100:
        return f"가끔 씀({uses}번)"
    return f"자주 썼음({uses}번)"


def plain_size(kb):
    b = int(kb) * 1024  # macOS 화면과 같은 1000 단위
    if b >= 1e9:
        return f"{b / 1e9:.1f}GB"
    return f"{round(b / 1e6)}MB" if b >= 1e6 else "1MB 미만"


def card(row, left_kb):
    cls, name, kb, days, uses, action, running, note = row[1], row[2], row[4], row[5], row[6], row[8], row[9], row[11]
    if action.startswith(("vendor:", "brew:")):
        after = "완전히 지워져 되돌릴 수 없음. 필요하면 다시 설치"
    else:
        after = "보관함으로 옮겨 언제든 되돌릴 수 있음"
    if left_kb:
        after += f" · 설정·기록 {plain_size(left_kb)}는 따로 선택"
    if cls == "kr_security":
        rec = "이 맥으로 은행·공공 사이트를 안 쓰면 삭제. 쓰면 유지"
    elif uses != "-" and int(uses) > 100:
        rec = "다시 쓸 계획이 없으면 삭제"
    else:
        rec = "삭제 권장 — 거의 쓰지 않음"
    warn = []
    if int(running):
        warn.append("지금 실행 중")
    if "백그라운드" in note:
        warn.append("맥을 켤 때 저절로 실행됨")
    return ["CARD", name, plain_when(days), plain_uses(uses), plain_size(kb), after, rec, " · ".join(warn) or "없음"]


def main():
    args = sys.argv[1:]
    cards = args == ["--cards"]
    if args and not cards:
        print(f"사용법: mac_care_apps.py [--cards] — 받은 인자: {' '.join(args)}", file=sys.stderr)
        return 64
    test_meta = load_test_meta()
    keep = read_keep()
    brew = brew_app_tokens()
    launch = launch_items()
    try:
        ps = subprocess.run(["ps", "axo", "command"], capture_output=True, text=True, timeout=15).stdout
    except Exception:
        ps = ""

    rows, left_rows, n_cand, kb_cand, n_unknown = [], [], 0, 0, 0
    for unit in collect_units():
        apps = unit["apps"]
        bundles = [b for b in (bundle_id(a) for a in apps) if b]
        metas = [spotlight(a, test_meta) for a in apps] or [spotlight(unit["path"], test_meta)]
        known_days = [m[0] for m in metas if m[0] is not None]
        known_added = [m[2] for m in metas if m[2] is not None]
        days = min(known_days) if known_days else None
        added = min(known_added) if known_added else None
        uses = sum(m[1] or 0 for m in metas) if any(m[1] is not None for m in metas) else None
        appstore = any(os.path.exists(a + "/Contents/_MASReceipt") for a in apps)
        cls = classify(unit, bundles, days, uses, added, keep, appstore)
        n_unknown += cls == "unknown"
        running = int(unit["path"] + "/" in ps)
        kb = du_kb(unit["path"])

        source = "manual"
        if appstore:
            source = "appstore"
        token = next((brew[os.path.basename(a)] for a in apps if os.path.basename(a) in brew), None)
        if token:
            source = "brew"

        action, note = "none", CLASS_NOTE[cls]
        if cls in CANDIDATE:
            n_cand += 1
            kb_cand += kb
            if unit["uninstallers"]:
                source, action = "vendor", "vendor:" + unit["uninstallers"][0]
            elif token:
                action = "brew:" + token
            else:
                action = "move_admin" if needs_admin(unit["path"]) else "move"
            bits = [lbl for lbl, prog in launch
                    if prog.startswith(unit["path"] + "/") or any(lbl.startswith(b) for b in bundles)]
            if bits:
                note += f" · 백그라운드 구성 {len(bits)}개({', '.join(bits[:3])}) — 앱만 옮기면 남는다"
            if running:
                note += " · 실행 중 — 종료해야 옮길 수 있다"
            for p in leftovers(unit, bundles):
                left_rows.append(["LEFT", "leftover", unit["name"], p, du_kb(p), "-", "-", "-", "app_leftovers", 0,
                                  ",".join(bundles), "앱이 남긴 데이터 — 설정·기록이 함께 사라진다"])
        rows.append(["APP", cls, unit["name"], unit["path"], kb, "-" if days is None else days,
                     "-" if uses is None else uses, source, action, running, ",".join(bundles), note])

    order = {c: i for i, c in enumerate(CANDIDATE)}
    rows.sort(key=lambda r: (order.get(r[1], 99), -int(r[4])))
    if cards:
        for row in rows:
            if row[1] in CANDIDATE:
                left_kb = sum(int(l[4]) for l in left_rows if l[2] == row[2])
                print("\t".join(clean(c) for c in card(row, left_kb)))
        return 2 if n_unknown else 0
    for row in rows + left_rows:
        print("\t".join(clean(c) for c in row))
    print(f"SUMMARY\tcandidates\t{n_cand}\tKB={kb_cand}\tunknown={n_unknown}\t" + "\t".join(["-"] * 7))
    return 2 if n_unknown else 0


if __name__ == "__main__":
    sys.exit(main())
