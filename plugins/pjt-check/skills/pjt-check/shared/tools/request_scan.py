#!/usr/bin/env python3
"""요청 ↔ 반영 대조 — 세션 노트의 「질문(요청)」이 실물에 닿았는가.

── 왜 이 도구가 생겼나 (2026-09-01) ──────────────────────────────────
`/pjt-check` 는 **문서를 진실로 삼는다**(MANUAL S4·S5 · SCHEMA · 마이그레이션).
그런데 사용자의 요청은 **누군가 문서에 옮겨 적어야만** 그 검사에 들어온다.
옮겨 적기 자체를 보는 장치는 **없었다.**

실측(2026-09-01): 어제·오늘 만든 기능 3건이 S5 에 없었는데 스캐너는 한 건도 알리지 않았다 —
목록에 없는 것은 셀 수가 없다. 게다가 그 코드에는 추적 ID 도 없어(최초 커밋 기준 0개)
「유령 검사」를 넣어도 **0건을 잡았을 것**이다.

→ 층이 셋인데 아래 둘만 보고 있었다:
     ① 요청 → 문서   (아무도 안 봄)   ← 이 도구가 여는 자리
     ② 문서 → 코드   (trace_scan 축 B)
     ③ 코드 → 문서   (유령 — 추적 ID 가 있을 때만)

── 왜 «노트»인가 ──────────────────────────────────────────────────
요청 원장을 새로 만들 뻔했으나, **이미 있었다**(사용자 지적 2026-09-01).
`/session-note` 가 매 세션 「**질문(요청)** : 사용자 원문 / **결론** : 산출물 경로」를
쌍으로 남긴다. 새 원장을 만들면 같은 것이 두 벌이 되고, 둘은 반드시 갈라진다.

── 무엇을 «판정»하고 무엇을 «후보»로 두는가 ─────────────────────────
· **판정(결정적)** — 결론이 가리키는 파일·커밋이 **실재하는가.** 없으면 그 결론은 거짓이다.
· **후보(사람이 가름)** — 결론에 산출물이 아예 없는 요청. 질문·확인·보고 요청일 수도 있어
  그 자체로 결함이 아니다. `/pjt-check` Step 2 에서 사람이 「안 됐나 / 다르게 됐나 /
  됐는데 안 적었나」를 가른다.

⚠️ **이 도구가 못 잡는 것** — 「요청을 잘못 이해하고 만든 것」. 그때는 문서·코드·계약이
   전부 정합해 초록불이 셋 나온다. 다만 노트에 **사용자 원문**이 남아 있으므로,
   다음 세션이 그 원문과 구현을 다시 대조할 수 있다 — 대화가 사라져도 남는다.

사용:
  python3 ${CLAUDE_SKILL_DIR}/shared/tools/request_scan.py <프로젝트 경로>          # 마지막 대조 이후 노트
  python3 ${CLAUDE_SKILL_DIR}/shared/tools/request_scan.py <경로> --all             # 그 프로젝트 노트 전부
  python3 ${CLAUDE_SKILL_DIR}/shared/tools/request_scan.py <경로> --mark            # 이번 회차를 완료로 기록
종료 코드: 확인 필요한 것이 있으면 1, 없으면 0.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from glob import glob

# 노트 자리 — `/session-note` 의 고정 SSoT 와 «같은 값»이어야 한다.
def _notes_root():
    """세션 노트의 3.Development 폴더 — 환경 변수 → ~/.config/claude-skills/session-notes.json 의 root → 운영체제별 기본 자리."""
    env = os.environ.get('SESSION_NOTES_ROOT') or os.environ.get('ANALYSIS_NOTE_ROOT')
    if env:
        return env
    try:
        return os.path.expanduser(json.load(open(os.path.expanduser('~/.config/claude-skills/session-notes.json')))['root'])
    except (OSError, ValueError, KeyError):
        pass
    if sys.platform == 'darwin':  # 맥: iCloud 의 옵시디언 볼트
        return os.path.expanduser('~/Library/Mobile Documents/iCloud~md~obsidian/Documents/3.Development')
    return os.path.expanduser('~/Notes/3.Development')  # 맥이 아니면: 설정 파일로 정하기 전의 자리(없으면 «모름»)


NOTE_DIR = os.path.join(_notes_root(), '1.History')
STATE_REL = "docs/pjt-start/REQUEST_SCAN.json"

ITEM_RE = re.compile(r"^###\s+\d+\.\s*(.+?)\s*$", re.M)
ASK_RE = re.compile(r"^\*\*질문\(요청\)\*\*\s*[:：]\s*(.+?)\s*$", re.M)
CONC_RE = re.compile(r"^\*\*결론\*\*\s*[:：]\s*(.+?)\s*$", re.M)
# 결론이 가리키는 «실물» — 경로와 커밋. 둘 다 결정적으로 확인된다.
PATH_RE = re.compile(r"`([\w./@-]+\.(?:ts|tsx|js|mjs|py|sql|md|json|yaml|css|xlsx))`")
# ⚠️ `#` 이 앞에 붙으면 **커밋이 아니다.** 이 제품의 노트는 경보를 `alert #103ddc12` 로 적는다 —
#    2026-09-01 첫 판이 그것을 커밋으로 읽어 「없는 커밋」이라 보고했다(같은 문장에 적힌
#    진짜 커밋 `3c8d6bd` 는 멀쩡히 있었다).
# ⚠️ **글·게시물 번호(UUID 앞 8자리)도 커밋이 아니다** — 2026-10-07 ExampleApp 실측: 커뮤니티 글을 `글 9a7dac2b…` 로 적자
#    「없는 커밋」 3건 오탐. 앞에 「글 」·「게시물 」·「id 」가 오거나 뒤에 `…`/`-`(UUID 가 이어짐)가 붙으면 건너뛴다.
# ⚠️ 2026-10-15 Web_Example 실측: UUID(`791546cd-e899-…-952ef6971ba2`)의 앞뒤 조각이 커밋 해시로
#    읽혀 「거짓 산출물」 2건 오탐. 하이픈에 붙은 16진수는 UUID 조각이므로 앞뒤 모두 제외한다.
COMMIT_RE = re.compile(r"(?<![#\w-])(?<!글 )(?<!게시물 )(?<!id )([0-9a-f]{7,40})\b(?![…-])")

# ── 「지금 없다」가 «정상»인 자리 ────────────────────────────────────
# 노트는 **그 시점의 기록**이다. 그때 있던 것이 지금 없을 수 있고, 그것이 곧 결함은 아니다:
#   · 스크래치패드·임시물 — 애초에 커밋되지 않는다(사라지는 것이 정상)
#   · 승계된 원장 — 내용을 다른 파일로 옮기고 원본을 지운다(2026-08-27 실측:
#     `.superpowers/sdd/progress.md` 496줄 → `docs/pjt-start/BACKLOG.md` 승계)
# 이 자리를 결함으로 적으면 **매 회차 같은 것이 뜨고**, 그 잡음에 진짜가 묻힌다.
EPHEMERAL = ("scratchpad/", "temporary/", ".superpowers/", "tmp/", "/tmp/", "node_modules/")


def project_name(root: str) -> str:
    return os.path.basename(os.path.abspath(root))


def notes_for(proj: str) -> list[str]:
    """그 프로젝트 노트. 파일명 슬러그와 frontmatter 를 «둘 다» 본다 —
    한쪽만 보면 제목을 바꾼 노트나 슬러그가 다른 노트를 놓친다."""
    out = []
    for f in glob(os.path.join(NOTE_DIR, "*.md")):
        base = os.path.basename(f)
        if f"_{proj}_" in base:
            out.append(f)
            continue
        try:
            head = open(f, encoding="utf-8").read(600)
        except OSError:
            continue
        if re.search(rf"^project:\s*{re.escape(proj)}\s*$", head, re.M):
            out.append(f)
    return sorted(out)


def load_state(root: str) -> dict:
    p = os.path.join(root, STATE_REL)
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return {}


def parse_note(path: str) -> list[dict]:
    """노트 → [{title, ask, conclusion}] . 항목 단위로 자른다."""
    try:
        s = open(path, encoding="utf-8").read()
    except OSError:
        return []
    body = s.split("## 질문·결론", 1)
    if len(body) < 2:
        return []
    text = body[1]
    marks = [(m.start(), m.group(1)) for m in ITEM_RE.finditer(text)]
    items = []
    for i, (pos, title) in enumerate(marks):
        chunk = text[pos: marks[i + 1][0] if i + 1 < len(marks) else len(text)]
        ask = ASK_RE.search(chunk)
        conc = CONC_RE.search(chunk)
        items.append({
            "title": title,
            "ask": ask.group(1) if ask else "",
            "conc": conc.group(1) if conc else "",
        })
    return items


_INDEX: list[str] | None = None


def _repo_files(root: str) -> list[str]:
    """저장소가 추적하는 파일 목록(1회만). 노트는 «짧은 경로»로 적는다 —
    `ui/tab-bar.tsx` 처럼. 루트 기준으로만 찾으면 멀쩡한 것이 전부 «없다»로 잡힌다
    (2026-09-01 첫 판 실측: 8건 전부 오탐이었다)."""
    global _INDEX
    if _INDEX is None:
        r = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True)
        _INDEX = r.stdout.split("\n") if r.returncode == 0 else []
    return _INDEX


# 프로젝트 밖 저장소 — 전역 도구·규칙 수정은 이쪽에 커밋된다. 노트가 그 커밋을 적어도
# 프로젝트 저장소에는 없으므로, 여기서도 찾아본다(2026-10-24 오탐: <설정 저장소> 의 52be8e2).
EXTRA_REPOS = [p for p in [os.path.expanduser("<설정 저장소>")] if os.path.isdir(p)]  # 설정 저장소가 있으면
UUID_RE = re.compile(r"\b([0-9a-f]{8})-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")


def _ancestor_repos(root: str) -> list[str]:
    """프로젝트를 감싸는 상위 폴더의 저장소 — 작업 공간 공용 설정(`<작업 폴더>/.gitignore` 등)은 거기 커밋된다.
    노트가 그 커밋을 적어도 프로젝트 저장소에는 없다(2026-11-11 오탐: <작업 폴더> 의 6ddcb7f·1d9edc3)."""
    out, d = [], os.path.dirname(os.path.abspath(root))
    while d and d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, ".git")):
            out.append(d)
        d = os.path.dirname(d)
    return out


def _commit_exists(root: str, h: str) -> bool:
    for repo in [root] + _ancestor_repos(root) + [r for r in EXTRA_REPOS if os.path.isdir(os.path.join(r, ".git"))]:
        if subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{h}^{{commit}}"],
                          capture_output=True).returncode == 0:
            return True
    return False


def verify_artifacts(root: str, conc: str, uuid_heads: frozenset = frozenset(),
                     alt_roots: tuple = ()) -> tuple[list[str], list[str]]:
    """결론이 가리키는 것이 실재하는가 → (없는 경로, 없는 커밋).

    uuid_heads — 같은 노트 어딘가에 UUID 로 적힌 값의 앞 8자리. 앞에서 UUID 전체를 적고
    뒤에서 앞부분만 줄여 부르면(제출 ID 등) 커밋처럼 보인다(2026-10-24 오탐: 791546cd)."""
    missing_paths, missing_commits = [], []
    for m in PATH_RE.finditer(conc):
        rel = m.group(1)
        if rel.startswith("@") or "/" not in rel:
            continue  # 패키지 이름·맨 파일명은 경로가 아니다
        if os.path.exists(os.path.join(root, rel)):
            continue
        # 노트가 이름을 댄 이웃 저장소의 파일일 수 있다 — 한 세션이 두 저장소를 오간 경우
        # (2026-11-30 Firmware_Example 실측: App_Example 의 scripts/state_banner.py 를 「이력에도 없다」로 오탐).
        if any(os.path.exists(os.path.join(a, rel)) for a in alt_roots):
            continue
        # 짧은 경로는 «끝이 일치하는» 파일을 찾는다. 하나라도 있으면 실재하는 것이다.
        if any(f.endswith("/" + rel) or f == rel for f in _repo_files(root)):
            continue
        if any(rel.startswith(e) or e in rel for e in EPHEMERAL):
            continue  # 사라지는 것이 정상인 자리(EPHEMERAL 주석 참조)
        missing_paths.append(rel)
    for m in COMMIT_RE.finditer(conc):
        h = m.group(1)
        if len(h) < 7 or not re.search(r"[a-f]", h):
            continue  # 숫자만인 것은 커밋이 아니다(날짜·수량)
        if h[:8] in uuid_heads:
            continue
        if not _commit_exists(root, h):
            missing_commits.append(h)
    return missing_paths, missing_commits


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    root = os.path.abspath(args[0]) if args else os.getcwd()
    verbose = "--verbose" in flags
    proj = project_name(root)

    notes = notes_for(proj)
    if not notes:
        print(f"ℹ {proj} 의 세션 노트가 없다 — 요청↔반영 대조는 **미검사**(통과 아님).")
        print("  `/session-note` 로 세션을 남기면 다음 회차부터 이 축이 열린다.")
        # exit 3 = SKIP(미검사). 0 을 내면 종료코드만 보는 호출부(훅·/pjt-check)에 완전한 통과로 읽힌다
        # (2026-09-17 ExampleApp 실측 — 개명으로 노트 0편인데 초록이 났다).
        return 3

    state = load_state(root)
    seen = set(state.get("notes_seen", []))
    last = state.get("last_at", "")
    # ★★ **이어 쓴 노트도 다시 본다**(2026-10-07 ExampleApp 실측). `/session-note` 는 한 세션 = 노트 하나에 **누적**한다 —
    #    이름만으로 「이미 봤다」고 건너뛰면 마지막 대조 뒤에 덧붙은 항목(그날 28건)이 영영 검사 밖이다.
    #    frontmatter `updated:` 가 마지막 대조 날짜보다 뒤면 본 노트라도 다시 훑는다(항목 단위 중복은 ✗ 만 보므로 해롭지 않다).
    def touched_after(f: str) -> bool:
        try:
            head = open(f, encoding="utf-8").read(600)
        except OSError:
            return False
        m = re.search(r"^updated:\s*(\d{4}-\d{2}-\d{2})", head, re.M)
        return bool(m and last and m.group(1) >= last[:10])
    target = notes if "--all" in flags else [f for f in notes if os.path.basename(f) not in seen or touched_after(f)]

    if "--mark" in flags:
        os.makedirs(os.path.dirname(os.path.join(root, STATE_REL)), exist_ok=True)
        json.dump(
            {"last_at": datetime.now().isoformat(timespec="seconds"),
             "notes_seen": sorted({os.path.basename(f) for f in notes}),
             "_doc": "「요청↔반영」 대조를 마친 세션 노트. /pjt-check Step 0 이 이 목록 «밖»의 "
                     "노트만 새로 훑는다. 다시 전수로 보려면 --all."},
            open(os.path.join(root, STATE_REL), "w", encoding="utf-8"),
            ensure_ascii=False, indent=2)
        print(f"✓ {len(notes)}개 노트를 대조 완료로 기록했다 ({STATE_REL})")
        return 0

    if not target:
        print(f"✓ 마지막 대조({last or '기록 없음'}) 이후 새 노트가 없다 — 훑을 요청이 없다.")
        print("  ⚠️ **이번 세션의 요청은 아직 노트에 없다**(노트는 세션 끝에 쓴다).")
        print("     `/pjt-check` Step 0-C 에서 사람이 직접 훑는다.")
        return 0

    print(f"── 요청↔반영 대조 · {proj} · 노트 {len(target)}개"
          f"{' (전수)' if '--all' in flags else f' (마지막 대조 {last or '기록 없음'} 이후)'} ──\n")
    n_broken = n_noart = n_total = 0
    for f in target:
        items = parse_note(f)
        if not items:
            print(f"  ⚠ {os.path.basename(f)} — 「## 질문·결론」 절을 찾지 못했다(형식 확인)")
            continue
        rows = []
        try:
            note_text = open(f, encoding="utf-8").read()
        except OSError:
            note_text = ""
        uuid_heads = frozenset(UUID_RE.findall(note_text))
        parent = os.path.dirname(root)
        alt_roots = tuple(os.path.join(parent, d) for d in sorted(os.listdir(parent))
                          if d != proj and d in note_text and os.path.isdir(os.path.join(parent, d)))
        for it in items:
            n_total += 1
            mp, mc = verify_artifacts(root, it["conc"], uuid_heads, alt_roots)
            if mp or mc:
                n_broken += 1
                # 「지워진 것」과 「애초에 없던 것」은 다른 이야기다 — 이력을 함께 본다.
                detail = []
                for x in mp:
                    r = subprocess.run(["git", "-C", root, "log", "--oneline", "--all",
                                        "--diff-filter=A", "--", f"*{os.path.basename(x)}"],
                                       capture_output=True, text=True)
                    detail.append(f"{x}({'한때 있었다 — 지워졌거나 옮겨졌다' if r.stdout.strip() else '이력에도 없다'})")
                detail += [f"커밋 {c}" for c in mc]
                rows.append(("✗", it["title"], "결론이 가리키는 것이 없다: " + ", ".join(detail)))
            elif not PATH_RE.search(it["conc"]) and not COMMIT_RE.search(it["conc"]):
                n_noart += 1
                # ⚠️ 기본으로 «세기만» 한다. 실측 2026-09-01: 184건이 쏟아져
                #    진짜 결함 8건이 그 속에 묻혔다 — 같은 날 eslint 5991건·
                #    trace_scan 20건과 **똑같은 구조**다. 목록은 --verbose 로만 본다.
                if verbose:
                    rows.append(("·", it["title"], "결론에 산출물이 없다 — 실물이 남았는지 확인"))
        if rows:
            print(f"  {os.path.basename(f)}")
            for mark, title, why in rows:
                print(f"      {mark} {title[:44]:46s} {why}")
    print(f"\n  요청 {n_total}건 · ✗ 거짓 산출물 **{n_broken}건** · 산출물 미기재 {n_noart}건")
    if n_broken:
        print("  ✗ = **거의 확실한 결함** — 노트가 적어 둔 파일·커밋이 저장소에 없다.")
    if n_noart:
        print(f"  산출물 미기재 {n_noart}건은 «세기만» 한다 — 질문·확인·보고 요청이 대부분이라")
        print("     전부 늘어놓으면 진짜가 묻힌다. 목록이 필요하면 `--verbose`.")
    print("  ⚠️ 이 도구는 「요청을 «잘못 이해하고» 만든 것」은 잡지 못한다 —")
    print("     그때는 문서·코드·계약이 전부 정합해 초록불이 난다. 노트의 «원문»을 사람이 읽는다.")
    return 1 if n_broken else 0


if __name__ == "__main__":
    sys.exit(main())
