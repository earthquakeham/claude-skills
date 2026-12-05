#!/usr/bin/env python3
"""mac_care_dups.py — /optimize-mac 의 중복 파일 검사기. 내용이 같은 10MB 이상 파일을 **폴더 쌍 단위**로 묶는다. 읽기만 한다.

왜 폴더 쌍인가
  파일 수백 개를 하나씩 물을 수 없다. 「A 폴더와 B 폴더에 같은 파일 N개, X GB — 어느 쪽을 남길까」로 묻는다.

사용
  mac_care_dups.py                   홈 전체 검사
  mac_care_dups.py --list KEEP DROP  DROP 안의 파일 중 KEEP 에 같은 내용이 있는 것만 경로로 낸다(남길 쪽을 정한 뒤 옮길 목록)

출력(탭 6열)
  PAIR    CLASS 폴더A 폴더B 파일수 낭비KB     CLASS = choose(남길 쪽을 고름) | build(빌드 복사본 — 건드리지 않음) | report(금지구역 — 보고만)
  SUMMARY groups <묶음수> KB=<낭비합> partial=<0|1> cloud_only=<iCloud 에만 있어 열지 않은 파일 수>
  FILE    <경로> <KB> - - -                   --list 일 때

시간 제한
  같은 크기 → 앞 1MB 지문 → 전체 지문 순으로 좁혀 작은 파일부터 잰다. 제한(MAC_CARE_DUP_SEC, 기본 300초)을 넘기면 멈추고 partial=1.
  다 못 잰 결과를 「중복 없음」으로 말하지 않기 위한 자리다.

종료코드  0 완료 · 2 시간 제한으로 일부만 잼 · 64 인자 오류 · 65 금지구역을 DROP 으로 지정
"""
import hashlib, os, sys, time, unicodedata

HOME = os.path.expanduser("~")
MIN_BYTES = 10 * 1024 * 1024
HEAD_BYTES = 1024 * 1024
PRUNE_NAMES = {"node_modules", ".git"}
PRUNE_SUFFIX = (".photoslibrary", ".musiclibrary")
PRUNE_PATHS = {HOME + "/Library", HOME + "/.Trash", HOME + "/.mac-care"}  # 보관소는 이미 옮긴 것 — 다시 세면 낭비가 부풀고 느려진다
BUILD_PARTS = {"build", "DerivedData", "Pods", ".gradle", "dist", ".espressif", "temp_build", ".dart_tool", "target"}
BUDGET = float(os.environ.get("MAC_CARE_DUP_SEC", "300"))
SF_DATALESS = 0x40000000  # macOS: 내용이 iCloud 에만 있는 파일 — 열면 내려받기가 시작되고 read() 가 끝없이 막힐 수 있다(2026-12-05 실측 35분)
CLOUD_ONLY = [0]


def is_cloud_only(st):
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS)


def nfc(path):
    return unicodedata.normalize("NFC", path)


def forbidden(path):
    p = nfc(path)
    personal = HOME + "/Documents/[1.개인]"  # 2026-11-22 사용자 지시: 전혀 건드리지 않는다
    return ("조사관련" in p or p == HOME + "/coding" or p.startswith(HOME + "/coding/")
            or p == personal or p.startswith(personal + "/"))


def is_build(path):
    return any(part in BUILD_PARTS for part in path.split("/"))


def walk_files(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in PRUNE_NAMES and not d.endswith(PRUNE_SUFFIX)
                   and os.path.join(base, d) not in PRUNE_PATHS]
        for name in files:
            path = os.path.join(base, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if os.path.islink(path) or st.st_size < MIN_BYTES:
                continue
            if is_cloud_only(st):
                CLOUD_ONLY[0] += 1
                continue
            yield path, st.st_size, (st.st_dev, st.st_ino)


def digest(path, head_only, deadline):
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            if head_only:
                h.update(f.read(HEAD_BYTES))
            else:
                while True:
                    if time.monotonic() > deadline:
                        return "TIMEOUT"
                    chunk = f.read(4 * HEAD_BYTES)
                    if not chunk:
                        break
                    h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


def group_by(items, keyfn):
    out = {}
    for it in items:
        k = keyfn(it)
        if k is not None:
            out.setdefault(k, []).append(it)
    return [v for v in out.values() if len(v) > 1]


def find_groups(roots, deadline):
    """내용이 같은 파일 묶음과 시간 초과 여부. 하드 링크는 같은 공간이므로 한 번만 센다."""
    seen, files = set(), []
    for root in roots:
        for path, size, ident in walk_files(root):
            if ident not in seen:
                seen.add(ident)
                files.append((path, size))
    groups, partial = [], False
    same_size = group_by(files, lambda f: f[1])
    for bucket in sorted(same_size, key=lambda b: b[0][1]):
        if partial:
            break
        for same_head in group_by(bucket, lambda f: digest(f[0], True, deadline)):
            results = {}
            for f in same_head:
                d = digest(f[0], False, deadline)
                if d == "TIMEOUT":
                    partial = True
                    break
                if d:
                    results.setdefault(d, []).append(f)
            if partial:
                break
            groups += [g for g in results.values() if len(g) > 1]
    return groups, partial


def split_pair(a, b):
    """처음 갈라지는 지점까지 올라간 두 폴더. 같은 폴더 안이면 둘 다 그 폴더."""
    pa, pb = os.path.dirname(a).split("/"), os.path.dirname(b).split("/")
    i = 0
    while i < min(len(pa), len(pb)) and pa[i] == pb[i]:
        i += 1
    return "/".join(pa[:i + 1]), "/".join(pb[:i + 1])


def pair_class(a, b):
    if forbidden(a) or forbidden(b):
        return "report"
    if is_build(a) or is_build(b):
        return "build"
    return "choose"


def scan_home():
    groups, partial = find_groups([HOME], time.monotonic() + BUDGET)
    pairs, waste = {}, 0
    for g in groups:
        g = sorted(g)
        size_kb = g[0][1] // 1024
        waste += size_kb * (len(g) - 1)
        for other in g[1:]:
            # 판정은 실제 파일 경로로 한다 — 상위 폴더로 묶은 이름에는 안에 숨은 금지구역이 안 보인다(테스트 T26 이 잡았다)
            a, b = split_pair(g[0][0], other[0])
            e = pairs.setdefault((pair_class(g[0][0], other[0]), a, b), [0, 0])
            e[0] += 1
            e[1] += size_kb
    for (cls, a, b), (n, kb) in sorted(pairs.items(), key=lambda x: -x[1][1]):
        print("\t".join(["PAIR", cls, a, b, str(n), str(kb)]))
    print(f"SUMMARY\tgroups\t{len(groups)}\tKB={waste}\tpartial={int(partial)}\tcloud_only={CLOUD_ONLY[0]}")
    return 2 if partial else 0


def list_drop(keep, drop):
    keep, drop = os.path.realpath(keep), os.path.realpath(drop)
    if not (os.path.isdir(keep) and os.path.isdir(drop)):
        print("mac_care_dups: KEEP·DROP 은 있는 폴더여야 한다", file=sys.stderr)
        return 64
    if keep == drop or keep.startswith(drop + "/") or drop.startswith(keep + "/"):
        print("mac_care_dups: KEEP·DROP 이 겹친다 — 남길 파일까지 목록에 들 수 있다", file=sys.stderr)
        return 64
    if forbidden(drop):
        print(f"mac_care_dups: 금지구역 — {drop}", file=sys.stderr)
        return 65
    groups, partial = find_groups([keep, drop], time.monotonic() + BUDGET)
    for g in groups:
        if any(p.startswith(keep + "/") for p, _ in g):
            for path, size in g:
                if path.startswith(drop + "/") and not forbidden(path) and not is_build(path):
                    print("\t".join(["FILE", path, str(size // 1024), "-", "-", "-"]))
    return 2 if partial else 0


def main():
    args = sys.argv[1:]
    if not args:
        return scan_home()
    if len(args) == 3 and args[0] == "--list":
        return list_drop(args[1], args[2])
    print(f"사용법: mac_care_dups.py [--list KEEP DROP] — 받은 인자: {' '.join(args)}", file=sys.stderr)
    return 64


if __name__ == "__main__":
    sys.exit(main())
