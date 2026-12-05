#!/usr/bin/env python3
r"""/optimize-space 감시자 — 「검사는 했는데 판정을 안 한」 두 길을 막는다.

  bundle <WORK>   보존 판정이 폴더 하나로 파일을 «묶어» 통과시켰는가
  trace  <WORK>   스캔이 찾은 후보가 승인표·보고서 «어디에도» 안 실렸는가
  need   <WORK>   보존 판정에 «등급»이 있는가 · 선택·모름을 사용자에게 물었는가
  selftest        need 검사 자체 시험
  names  <저장소> [rev]  같은 폴더·같은 확장자 형제 중 «소수 이름 방식» 파일(rev 기본 HEAD)

종료코드: 0 통과 · 1 실패 · 3 검사 못 함(입력 파일 없음 — 통과가 아니다)

2026-11-01 App_Example 실측 — 원장 대사에서 git 밖 300여 파일을
`docs/drawing/`·`docs/reference/`·`assets/video/` 같은 «폴더 규칙» 하나로 보존해
「미분류 0」을 냈다. 그 안의 빈 폴더 · 엉뚱한 자리의 PDF · 틀 밖 이름 23개 ·
짝 잃은 기록 파일이 판정 없이 통과했다. 스캔은 그것들을 «찾았지만» 질문 칸
제한(4문항)에 밀려 승인표에서 빠졌고, 대조하는 장치가 없어 그대로 사라졌다.

입력 규약(WORK 안):
  keep-*.txt         한 줄 = `<경로>\t<사유코드>\t<근거>\t<등급>` (근거 = 그 파일을 남기는 이유)
                     등급 = 필수(지우면 무엇이 깨지나) · 기록(지우면 무엇을 잃나) · 선택(뿌리 없음) · 모름
                     ⚠ 근거 칸이 없는 줄은 «근거 없음»으로 센다.
  cat-*.txt          스캔 후보(경로 줄만 센다 — `./` 로 시작하거나 들여쓴 경로)
  decided.txt        사용자가 판정한 경로(한 줄 하나) — 승인표에 올려 답을 받은 것
  report.md          최종 보고 초안(경로가 글자 그대로 들어 있으면 «실렸다»)
  trace-exempt.txt   (선택) 후보에서 뺄 경로 정규식 — 한 줄에 사유를 `\t` 뒤에 적는다.
                     예: `\.DS_Store$\tR — 늘 다시 생긴다`
"""
import glob
import os
import re
import sys
import unicodedata as u
from collections import defaultdict

BUNDLE_MAX = 10  # 같은 근거 문장 하나가 이보다 많은 파일을 덮으면 «묶음 판정»
# 묶어도 되는 사유 — 내용을 볼 필요가 없거나(K0) 파일마다 소비처를 이미 따로 본 것
BUNDLE_OK = {"K0", "R"}


def nfc(s: str) -> str:
    return u.normalize("NFC", s.strip())


def path_lines(fp: str):
    for line in open(fp, encoding="utf-8", errors="ignore"):
        s = line.strip()
        if not s or s.startswith(("#", "[", "==")):
            continue
        p = s.split("\t")[0].strip()
        if p.startswith("./") or "/" in p:
            yield nfc(p if p.startswith("./") else "./" + p.lstrip("/"))


def bundle(work: str) -> int:
    files = sorted(glob.glob(os.path.join(work, "keep*.txt")))
    if not files:
        print(f"검사 못 함 — {work}/keep*.txt 가 없다(보존 판정을 파일로 남기지 않았다)")
        return 3
    groups = defaultdict(list)
    no_reason = []
    for fp in files:
        for line in open(fp, encoding="utf-8", errors="ignore"):
            if not line.strip() or line.startswith("#"):
                continue
            cols = [c.strip() for c in line.rstrip("\n").split("\t")]
            path = nfc(cols[0])
            code = cols[1] if len(cols) > 1 else ""
            why = cols[2] if len(cols) > 2 else ""
            if code.split()[0:1] and code.split()[0] in BUNDLE_OK:
                continue
            # K1(추적)은 미디어·문서만 소비처 근거를 요구한다(본문 2.5 의 검산이 따로 본다)
            if code.startswith("K1") and not why:
                continue
            if not why:
                no_reason.append(f"{os.path.basename(fp)}: {path}")
                continue
            groups[(code, why)].append(path)
    bad = {k: v for k, v in groups.items() if len(v) > BUNDLE_MAX}
    for (code, why), paths in sorted(bad.items(), key=lambda kv: -len(kv[1])):
        tops = defaultdict(int)
        for p in paths:
            tops["/".join(p.split("/")[:3])] += 1
        print(f"✗ 묶음 판정 {len(paths)}건 — [{code}] {why}")
        for t, n in sorted(tops.items(), key=lambda kv: -kv[1])[:5]:
            print(f"    {n:4d}  {t}")
    for x in no_reason[:20]:
        print(f"✗ 근거 없음 — {x}")
    if len(no_reason) > 20:
        print(f"  … 근거 없음 {len(no_reason) - 20}건 더")
    if bad or no_reason:
        print(f"\n보존 판정은 파일(또는 하위 폴더)마다 근거를 적는다. 같은 근거 하나로 {BUNDLE_MAX}건을 넘게 덮으면 "
              "그 안의 빈 폴더·엉뚱한 자리·틀 밖 이름이 판정 없이 통과한다. 하위 폴더로 쪼개 각각 확인한다.")
        return 1
    print(f"✓ 묶음 판정 없음 — 보존 {sum(len(v) for v in groups.values())}건 · 근거 {len(groups)}종")
    return 0


def trace(work: str) -> int:
    cats = sorted(glob.glob(os.path.join(work, "cat-*.txt")))
    sinks = [os.path.join(work, n) for n in ("decided.txt", "report.md")]
    have = [s for s in sinks if os.path.exists(s)]
    if not cats or not have:
        print("검사 못 함 — " + ("cat-*.txt 없음 " if not cats else "") +
              ("decided.txt·report.md 둘 다 없음" if not have else ""))
        return 3
    exempt = []
    ex_fp = os.path.join(work, "trace-exempt.txt")
    if os.path.exists(ex_fp):
        for line in open(ex_fp, encoding="utf-8"):
            if line.strip() and not line.startswith("#"):
                exempt.append(re.compile(line.split("\t")[0].strip()))
    sink_text = nfc("\n".join(open(s, encoding="utf-8", errors="ignore").read() for s in have))
    decided = set()
    dp = os.path.join(work, "decided.txt")
    if os.path.exists(dp):
        decided = {nfc(l) for l in open(dp, encoding="utf-8") if l.strip()}
    missing = defaultdict(list)
    total = 0
    for fp in cats:
        for p in path_lines(fp):
            if any(rx.search(p) for rx in exempt):
                continue
            total += 1
            bare = p[2:] if p.startswith("./") else p
            if p in decided or bare in decided or bare in sink_text:
                continue
            # 상위 폴더가 통째로 판정됐으면 실린 것으로 본다
            parts = bare.split("/")
            if any("/".join(parts[:i]) + "/" in sink_text for i in range(1, len(parts))):
                continue
            missing[os.path.basename(fp)].append(bare)
    n = sum(len(v) for v in missing.values())
    if n:
        print(f"✗ 찾았는데 어디에도 안 실린 후보 {n}건 / {total}건")
        for cat, paths in missing.items():
            print(f"  [{cat}] {len(paths)}건")
            for p in paths[:8]:
                print(f"    {p}")
            if len(paths) > 8:
                print(f"    … {len(paths) - 8}건 더")
        print("\n승인표에 올려 답을 받거나(decided.txt), 보고서의 「남긴 것」·「검사 못 함」에 경로로 적는다. "
              "질문 칸이 모자라면 다음 질문 묶음으로 넘긴다 — 빠뜨려도 되는 칸은 없다.")
        return 1
    print(f"✓ 후보 {total}건 전부 승인표·보고서에 실렸다")
    return 0


GRADES = {"필수", "기록", "선택", "모름"}
ASK = {"선택", "모름"}  # 보존으로 확정하지 않고 사용자에게 묻는 등급


def need(work: str) -> int:
    """2026-11-30 App_Example 실측 — 616건을 «쓰는 곳 있음»으로 보존했는데, 그 안의 테스터
    안내서 묶음(5MB)은 서로만 부르고 뿌리가 없었다. 사용자가 「정말 필요한가」를 두 번 되물어 드러났다."""
    files = sorted(glob.glob(os.path.join(work, "keep*.txt")))
    if not files:
        print(f"검사 못 함 — {work}/keep*.txt 가 없다")
        return 3
    dp = os.path.join(work, "decided.txt")
    decided = {nfc(l) for l in open(dp, encoding="utf-8") if l.strip()} if os.path.exists(dp) else set()
    no_grade, no_why, unasked, count = [], [], [], defaultdict(int)
    for fp in files:
        for line in open(fp, encoding="utf-8", errors="ignore"):
            if not line.strip() or line.startswith("#"):
                continue
            cols = [c.strip() for c in line.rstrip("\n").split("\t")]
            path = nfc(cols[0])
            code = cols[1] if len(cols) > 1 else ""
            if code.split()[0:1] and code.split()[0] in BUNDLE_OK:
                continue
            why = cols[2] if len(cols) > 2 else ""
            grade = cols[3] if len(cols) > 3 else ""
            if grade not in GRADES:
                no_grade.append(path)
                continue
            count[grade] += 1
            if grade in ASK:
                bare = path[2:] if path.startswith("./") else path
                if path not in decided and bare not in decided:
                    unasked.append(f"[{grade}] {path}")
            elif not why and not code.startswith("K1"):
                no_why.append(f"[{grade}] {path}")
    for title, rows in (("등급 없음", no_grade), ("근거 없음", no_why), ("묻지 않은 선택·모름", unasked)):
        for x in rows[:12]:
            print(f"✗ {title} — {x}")
        if len(rows) > 12:
            print(f"  … {title} {len(rows) - 12}건 더")
    if no_grade or no_why or unasked:
        print("\n보존 줄마다 등급을 적는다. 선택·모름은 보존이 아니다 — 승인표에 올려 답을 받고 decided.txt 에 적는다.")
        return 1
    print("✓ 등급 " + " · ".join(f"{g} {count[g]}" for g in ("필수", "기록", "선택", "모름")) + " — 선택·모름은 전부 물었다")
    return 0


def selftest() -> int:
    import tempfile
    def run(keep, decided=""):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "keep.txt"), "w", encoding="utf-8").write(keep)
            open(os.path.join(d, "decided.txt"), "w", encoding="utf-8").write(decided)
            return need(d)
    ok = "./a.kt\tK1\t\t필수\n./b.md\tK1\t지우면 감사 근거를 잃는다\t기록\n./.env\tK0\n"
    assert run(ok) == 0
    assert run("./a.kt\tK1\t빌드가 읽는다\n") == 1                       # 등급 없음
    assert run("./g.pdf\tK1\t부르는 곳 없음\t선택\n") == 1               # 묻지 않은 선택
    assert run("./g.pdf\tK1\t부르는 곳 없음\t선택\n", "./g.pdf\n") == 0  # 물었으면 통과
    assert run("./x.png\tK\t\t기록\n") == 1                              # 기록인데 근거 없음
    print("selftest 5건 통과")
    return 0


CODE_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".sh", ".kt", ".swift")
NAME_SKIP = re.compile(r"(^|/)(node_modules|android|ios|res/raw|migrations|__pycache__)/")


def style(name: str):
    stem = name.split(".")[0]
    if re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)+", stem):
        return "kebab"
    if re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)+", stem):
        return "snake"
    if re.fullmatch(r"[A-Z][a-z0-9]+([A-Z][a-z0-9]*)+|[A-Z][a-z0-9]{2,}", stem):
        return "Pascal"
    if re.fullmatch(r"[a-z]+[A-Z][A-Za-z0-9]*", stem):
        return "camel"
    return None  # 한 낱말 소문자 등 — 방식이 없다


def names(root: str, rev: str) -> int:
    import subprocess
    r = subprocess.run(["git", "-C", root, "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", rev],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"검사 못 함 — git 목록을 못 읽었다: {r.stderr.strip()[:120]}")
        return 3
    groups = defaultdict(lambda: defaultdict(list))
    for f in r.stdout.splitlines():
        f = nfc(f)
        if not f.endswith(CODE_EXT) or NAME_SKIP.search(f):
            continue
        base = os.path.basename(f)
        if re.match(r"use[A-Z]", base):  # React 훅 — `use` + camelCase 가 생태계 관례다
            continue
        st = style(base)
        if st:
            kind = ".test" if re.search(r"\.(test|spec)\.", base) else ""  # 테스트는 테스트끼리 비교한다
            groups[(os.path.dirname(f) or ".", kind + os.path.splitext(f)[1])][st].append(f)
    hits = []
    for (d, ext), by in sorted(groups.items()):
        if len(by) < 2:
            continue
        major, mlist = max(by.items(), key=lambda kv: len(kv[1]))
        if len(mlist) < 2:
            continue
        for st, fl in by.items():
            if st != major and len(fl) < len(mlist):
                hits += [(f, st, major, len(mlist)) for f in fl]
    for f, st, major, n in hits:
        print(f"✗ {f} — {st} (형제 {n}개는 {major})")
    if hits:
        print(f"\n같은 폴더 형제와 이름 방식이 다른 파일 {len(hits)}개. 개명 시 코드·설정·계약 참조는 고치고 "
              "결정 원장·작업 이력·마이그레이션 주석의 옛 이름은 기록으로 둔다.")
        return 1
    print(f"✓ 형제와 이름 방식이 다른 파일 없음 — 폴더 {len(groups)}곳")
    return 0


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "names":
        return names(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "HEAD")
    if len(sys.argv) == 2 and sys.argv[1] == "selftest":
        return selftest()
    if len(sys.argv) != 3 or sys.argv[1] not in ("bundle", "trace", "need"):
        print(__doc__)
        return 3
    work = sys.argv[2]
    if not os.path.isdir(work):
        print(f"검사 못 함 — 작업 폴더 없음: {work}")
        return 3
    return {"bundle": bundle, "trace": trace, "need": need}[sys.argv[1]](work)


if __name__ == "__main__":
    sys.exit(main())
