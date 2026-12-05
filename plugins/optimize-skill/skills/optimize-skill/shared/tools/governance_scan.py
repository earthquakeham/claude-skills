#!/usr/bin/env python3
"""거버넌스 결정적 스캐너 (LLM 없음) — 모니터링·횡전개 감시 통합판.

기능:
  A. 구조 건강   — 심볼릭 무결성·dotfiles 커버리지·깨진 링크·사본 고아·쌍둥이
  A-2. 배포 신선도 — 정본 워크플로가 Antigravity 배포본에 **내용까지** 도달했나 (2026-08-29 신설)
  B. 카탈로그    — 가드↔정책표(R_Management_Axes)·04_filemap 등재 대조 (자기기술)
  C. 변경 감지   — watchlist(JSON) 스냅샷 diff → 신규/수정/삭제 (전회 대비)
  D. 편입 판정   — 신규 자산이 유형별 기준(매뉴얼 등재·헤더·SKILL.md 등) 충족했나
  E. 횡전개 판정 — 변경된 자산을 언급하는 매뉴얼이 그 뒤 갱신됐나(미반영 의심)
  V. 벤더링 세대   — 원본 도구(templates/)가 프로젝트 사본보다 나중에 고쳐졌나 · 사본이 아예 없나
  F. 감시망 자가감사 — watchlist 밖 폴더/파일을 '후보'로 제안(목록 스스로 성장)
  H. 규칙 ID 대조 — 정본이 지정한 검사 주체가 그 규칙을 실제로 인용하나
  I. 연결부 정합 — ①워크플로 산출물 폴더가 정본 폴더 사전에 등재됐나 ②정본이 선언한
     목록(CANONICAL-LIST)을 소비 스킬이 다르게 열거하지 않나 (2026-08-21 신설)
  ※ 횡전개(E)는 governance_scan_ack.json 의 확인 기록으로 억제 가능(사유 필수)
  G. 미커밋 경고 — dotfiles에 저장 안 된 거버넌스 변경(정보성)
  J. 디자인 개정 제안 미처리 — 프로젝트 design_report.md 제안이 표준으로 갔나(2026-11-21 신설)

출력: ~/coding/docs/claude/governance_scan_report.md (최근 3회 누적) + exit 0/1.
의미 감사는 /audit-docs(LLM)가 담당 — 본 스캐너는 그 1차 방어.
watchlist: governance_watchlist.json (같은 폴더, 데이터로 분리 — 살아있는 목록).
"""
from __future__ import annotations
import os
import re
import json
import glob
import subprocess
from datetime import datetime

HOME = os.path.expanduser("~")
DOT = os.path.join(HOME, "dotfiles")
CODING = os.path.join(HOME, "coding")
REPORT = os.path.join(CODING, "docs/claude/governance_scan_report.md")
WATCHLIST = os.path.join(os.path.dirname(os.path.realpath(__file__)), "governance_watchlist.json")
ACKLIST = os.path.join(os.path.dirname(os.path.realpath(__file__)), "governance_scan_ack.json")
STATE = os.path.join(HOME, ".claude/governance_scan_state.json")  # 머신 로컬 런타임 상태

findings: list[tuple[str, str, str]] = []   # (심각도, 문제, 개선안)
stats: list[str] = []                        # 실측 스냅샷 줄
changes: list[str] = []                      # 변경 요약 줄 (신규/수정/삭제)


def add(sev: str, msg: str, fix: str) -> None:
    findings.append((sev, msg, fix))


def _rel(p: str) -> str:
    return p.replace(HOME, "~")


def _read(p: str) -> str:
    try:
        return open(p, encoding="utf-8").read()
    except OSError:
        return ""


def _manual(name: str) -> str:
    return _read(os.path.join(CODING, "docs/claude/manual", name))


# ════════════ A. 구조 건강 ════════════
ACTIVE = [
    "~/.claude/CLAUDE.md", "~/.claude/commands", "~/.claude/hooks", "~/.claude/settings.json",
    "~/.agents/governance", "~/.agents/tools", "~/.agents/workflows",
    "~/coding/.agents/governance", "~/coding/.agents/workflows",
    "~/coding/docs/claude", "~/coding/docs/antigravity",
]


def check_symlinks_and_coverage() -> None:
    for a in ACTIVE:
        p = os.path.expanduser(a)
        if not os.path.lexists(p):
            add("차단", f"활성 자산 없음: {a}", "이관 누락 — dotfiles 원본에서 심볼릭 재생성")
            continue
        if os.path.isdir(os.path.realpath(p)) and "/dotfiles/" not in os.path.realpath(p):
            # 링크 모음 폴더(~/.claude/commands·~/.agents/workflows — 2026-11-15 종류별 재배치): 항목마다 본다
            for e in sorted(os.listdir(p)):
                q = os.path.join(p, e)
                if not e.startswith(".") and not (os.path.islink(q) and "/dotfiles/" in os.path.realpath(q)):
                    add("긴급", f"미백업(링크 아님): {a}/{e}", "dotfiles/skills/<종류>/<이름>/ 로 옮기고 `python3 ~/dotfiles/dot.py link`")
            continue
        real = os.path.realpath(p)
        if not os.path.exists(real):
            add("차단", f"깨진 심볼릭: {a} → {os.readlink(p) if os.path.islink(p) else real}",
                "원본 경로 확인 후 링크 재생성(ln -s)")
        elif "/dotfiles/" not in real:
            add("긴급", f"미백업(원본이 dotfiles 아님): {a} → {real}",
                "dotfiles로 이관 후 심볼릭 링크로 교체(활성≠백업 원칙)")


LINK_SCAN_DIRS = [
    os.path.join(HOME, ".agents/governance"),
    os.path.join(CODING, "docs/claude"),
    os.path.join(CODING, "docs/antigravity"),
]
FILE_RE = re.compile(r"file://(/[^)\s\"'`]+\.(?:md|py|sh|json|yaml|yml))")
TILDE_RE = re.compile(r"(?<![\w])~/(?:\.claude|\.agents|coding)/[^\s)\"'`]+\.(?:md|py|sh|json)")


def _is_pattern(s: str) -> bool:
    # glob(*·?)·플레이스홀더(<>·{})·생략(...)·비ASCII(한글 예시)는 실제 경로 아님 → 제외(오탐 방지)
    return (not s.isascii()) or "..." in s or any(c in s for c in "*?<>{}")


def check_broken_links() -> None:
    seen: set[str] = set()
    for d in LINK_SCAN_DIRS:
        for md in glob.glob(os.path.join(d, "**/*.md"), recursive=True):
            if md.endswith("_report.md"):  # 보고서는 과거·예시 경로 포함 → 제외
                continue
            text = _read(md)
            for m in FILE_RE.findall(text):
                if m in seen or _is_pattern(m):
                    continue
                seen.add(m)
                if not os.path.exists(m):
                    add("보통", f"깨진 file:// 링크: {m} (in {_rel(md)})", "경로 정정 또는 자산 복원")
            for m in set(TILDE_RE.findall(text)):
                if _is_pattern(m) or ("T:" + m) in seen:
                    continue
                seen.add("T:" + m)
                if not os.path.exists(os.path.expanduser(m)):
                    add("보통", f"깨진 ~/ 링크: {m} (in {_rel(md)})", "경로 정정 또는 자산 복원")


ORPHAN_OK = {"design", "session-end", "session-note", "make-tester-guide",
              "cap-mob", "cap-pad", "cap-all",
              "seo-check", "session-link", "optimize-mac", "simulation",
              "course-correct", "session-analysis", "session-summary"}  # 환경 전용(Chrome·옵시디언 세션·로컬 PDF 변환·로컬 adb 기기) — Antigravity 사본 불필요
                            # make-manual·make-tester-guide: 로컬 PPT 템플릿·Playwright·adb·iPhone 미러링에 의존 — 2026-10-16 `manual`·`tester-guide` 에서 개명(키도 함께 바꿨다)
                            # course-correct: 대화 문맥에서 「예상 질문」을 뽑아 AskUserQuestion 으로 짐작을 가른다 — Claude 세션 전용(2026-10-07 사용자 확정 등재)
                            # seo-check:    2단계가 **로그인된 Chrome 세션**으로 서치 콘솔을 읽는다(2026-09-19 신설)
                            # session-link: 옵시디언 볼트의 세션 노트를 훑는다 — session-note·session-end 와 같은 이유(2026-09-19 등재)
                            # session-analysis: 옵시디언 세션 노트 전체를 읽어 성향 원장을 쌓는다 — session-link 와 같은 이유(2026-11-19 /audit-docs 승인 등재)
                            # session-summary: 옵시디언 세션 노트를 흡수·개명·삭제한다 — 같은 이유(2026-11-19 신설)
                            # optimize-mac:     macOS 로컬 시스템(fdesetup·csrutil·socketfilterfw)을 직접 읽는다(2026-09-29 신설)


def _norm(name: str) -> str:
    return name.replace("_", "-")


def _is_redirect(path: str) -> bool:
    """/optimize-skill 이 이름을 바꾸며 30일 남기는 «옛 이름 안내» 명령 — 사본·카탈로그 등재 대상이 아니다."""
    try:
        return "옛 이름 안내" in open(path, encoding="utf8").read(300)
    except OSError:
        return False


def check_copy_orphans() -> None:
    cmds = {_norm(os.path.basename(p)[:-3]) for p in glob.glob(os.path.join(HOME, ".claude/commands/*.md"))}
    # 스킬 폴더(SKILL.md)도 워크플로의 짝이다 — optimize-skill 처럼 commands 가 아닌 skills 로 배포되는 것(2026-12-05)
    skills = {_norm(os.path.basename(os.path.dirname(p))) for p in glob.glob(os.path.join(HOME, ".claude/skills/*/SKILL.md"))}
    wfs = {_norm(os.path.basename(p)[:-3]) for p in glob.glob(os.path.join(HOME, ".agents/workflows/*.md"))}
    for c in sorted(cmds - wfs):
        if c in ORPHAN_OK:
            continue
        if _is_redirect(os.path.join(HOME, ".claude/commands", c + ".md")):
            continue
        add("낮음", f"워크플로 사본 없는 커맨드: /{c}", "의도적이면 ORPHAN_OK에 등록, 아니면 사본 생성")
    for w in sorted(wfs - cmds - skills):
        add("낮음", f"커맨드 없는 워크플로 사본(유령 가능): {w}", "레거시면 제거, 아니면 커맨드 생성")


# ════════════ A-2. 배포본 신선도 (2026-08-29 신설) ════════════
def check_deploy_freshness() -> None:
    """정본 워크플로가 Antigravity 배포본에 도달했는가.

    배포본(`~/.gemini/antigravity-ide/global_workflows/`)은 **심볼릭이 아닌 실폴더**이고
    정본→배포본을 미는 **자동 장치가 없다**(2026-08-29 전수 조사: dotfiles 설치 스크립트·
    git 훅·launchd·심볼릭 어디에도 경로 없음). 수동 복사에만 의존해 **두 달치가 벌어졌다** —
    2026-08-18 정본 개정이 2026-08-29 에야 도달했다.

    ⚠️ **개수 대조로는 안 보인다.** `optimize_space`→`optimize-space` 개명 때 배포본에 구 이름
    파일이 남아, 2026-08-19 측정이 이를 「표기 차이」로만 적었다. 그 사이 배포본은 **v3.3 구판을
    계속 실행**했다. 그래서 이 검사는 **내용(md5)** 을 본다.

    배포본에만 있는 파일은 **보고만 한다** — 개명 잔재일 수 있고, 삭제 판단은 사람 몫이다.
    """
    import hashlib
    src_dir = os.path.join(HOME, ".agents/workflows")
    dst_dir = os.path.join(HOME, ".gemini/antigravity-ide/global_workflows")
    if not os.path.isdir(dst_dir):
        return                                  # 이 머신에 Antigravity 가 없다 — 검사 대상 아님

    def md5(path: str) -> str:
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()

    src = {os.path.basename(p): p for p in glob.glob(os.path.join(src_dir, "*.md"))}
    dst = {os.path.basename(p): p for p in glob.glob(os.path.join(dst_dir, "*.md"))}

    stale, missing = [], []
    for name, sp in sorted(src.items()):
        dp = dst.get(name)
        if dp is None:
            missing.append(name)
        elif md5(sp) != md5(dp):
            stale.append(name)

    if missing:
        add("보통", f"미배포 워크플로 {len(missing)}건: {', '.join(missing)}",
            f"정본 → 배포본 복사: cp ~/.agents/workflows/<파일> {dst_dir}/")
    if stale:
        add("보통", f"배포본 뒤처짐(내용 다름) {len(stale)}건: {', '.join(stale)}",
            "정본을 배포본에 복사한다. ⚠️ 자동 장치가 없어 수동 복사가 유일한 경로다")

    extra = sorted(set(dst) - set(src))
    if extra:
        add("낮음", f"배포본에만 있는 파일 {len(extra)}건: {', '.join(extra)}",
            "개명 잔재일 수 있다(구 이름이 남아 구판이 실행되는 사고 이력 있음). "
            "삭제하지 말고 내용을 확인해 정본으로 덮어쓸지 사람이 판단한다")

    stats.append(f"배포본 신선도: 정본 {len(src)} · 배포 {len(dst)} · "
                 f"뒤처짐 {len(stale)} · 미배포 {len(missing)} · 배포본 전용 {len(extra)}")


# ════════════ B. 카탈로그 (자기기술) ════════════
def check_asset_naming() -> None:
    """자산 이름 표기 — 커맨드·워크플로에 밑줄이 섞였는가 (R_Workflow_Header §3.5).

    ★ 왜 검사하는가 — **규칙이 없어서 두 번 갈라졌다.**
      · 2026-08 `optimize_space`→`optimize-space` 개명 때 배포본에 **구 이름 파일이 남아**
        개수 대조로는 안 보였고, 그 사이 배포본은 **v3.3 구판을 두 달간 실행**했다.
      · 2026-09-01 `design_check` — 커맨드 25 개 중 **이것 하나만** 밑줄이었다.
      이름이 갈리면 참조가 갈리고, 갈라진 참조는 **조용히 구판을 가리킨다.**

    ⚠️ **파이썬 도구·훅은 검사하지 않는다** — `governance_scan.py` 는 `import` 되어야 하고
       하이픈은 파이썬 문법 오류다. 밑줄이 «맞다». 여기서 보는 것은 «이름으로 불리는 것»뿐이다.
    """
    bad = []
    for label, pat in (
        ("커맨드", os.path.join(HOME, ".claude/commands/*.md")),
        ("워크플로", os.path.join(HOME, ".agents/workflows/*.md")),
        ("배포본", os.path.join(HOME, ".gemini/antigravity-ide/global_workflows/*.md")),
    ):
        for f in glob.glob(pat):
            b = os.path.basename(f)
            if "_" in b:
                bad.append(f"{label}:{b}")
    if bad:
        add("보통",
            f"자산 이름에 밑줄이 섞였다 {len(bad)}건: {', '.join(sorted(bad)[:6])}",
            "R_Workflow_Header §3.5 — 이름으로 «불리는» 것은 하이픈이다(파이썬 도구는 밑줄이 맞다). "
            "개명 시 ⑴정본·배포본을 함께 ⑵참조를 «단어 경계»로 ⑶ack.json 키까지 옮긴다")


def check_catalog() -> None:
    guards = glob.glob(os.path.join(HOME, ".agents/tools/templates/*_guard.config.md"))
    l2 = glob.glob(os.path.join(HOME, ".agents/governance/*.md"))
    cmds = glob.glob(os.path.join(HOME, ".claude/commands/*.md"))
    stats.append(f"L2 {len(l2)} · 커맨드 {len(cmds)} · 가드 {len(guards)} · 도구 py {len(glob.glob(os.path.join(HOME, '.agents/tools/*.py')))}")
    # 가드 집합을 정책 표(R_Management_Axes)와 대조 — 개수 하드코딩 없음
    axes = _read(os.path.join(HOME, ".agents/governance/R_Management_Axes.md"))
    expected = set(re.findall(r"([a-z]+_guard)", axes))
    actual = {os.path.basename(p)[:-len(".config.md")] for p in guards}
    for miss in sorted(expected - actual):
        add("보통", f"정책(R_Management_Axes) 명시 가드 파일 없음: {miss}", "templates/에 생성 or 정책 표에서 제거")
    for extra in sorted(actual - expected):
        add("보통", f"가드 파일이 정책 표에 미등재: {extra}", "R_Management_Axes 7축 표 등재(정상 추가면) or 정리")
    for md in glob.glob(os.path.join(CODING, "docs/claude/manual/*.md")):
        if "~/.claude.json" in _read(md):
            add("낮음", f"매뉴얼 stale 경로 `~/.claude.json`: {_rel(md)}", "L6 MCP 경로를 mcporter.json으로 정정")
    # frontmatter 존재(결정적) — 품질 판단은 /optimize-skill(LLM) 담당
    for p in cmds:
        if not re.search(r"^description:", _read(p), re.M):
            add("보통", f"커맨드 frontmatter description 없음: /{os.path.basename(p)[:-3]}", "frontmatter에 description 추가")
    for p in glob.glob(os.path.join(HOME, ".claude/skills/*/SKILL.md")):
        t = _read(p)
        if not re.search(r"^description:", t, re.M) or not re.search(r"^name:", t, re.M):
            add("보통", f"스킬 frontmatter name/description 누락: {_rel(p)}", "SKILL.md frontmatter 보정")


def check_catalog_registration() -> None:
    fm = _manual("04_filemap.md")
    if not fm:
        add("긴급", "자산 카탈로그 없음: 04_filemap.md", "매뉴얼 복원")
        return
    for p in glob.glob(os.path.join(HOME, ".agents/governance/*.md")):
        if os.path.basename(p) not in fm:
            add("보통", f"04_filemap 미등재 정책: {os.path.basename(p)}", "04_filemap L2 표에 등재")
    for p in glob.glob(os.path.join(HOME, ".claude/commands/*.md")):
        if os.path.basename(p)[:-3] not in fm and not _is_redirect(p):
            add("보통", f"04_filemap 미등재 커맨드: /{os.path.basename(p)[:-3]}", "04_filemap L4 표에 등재")


# ════════════ C. 변경 감지 (watchlist 스냅샷 diff) ════════════
def load_watchlist() -> dict:
    try:
        return json.load(open(WATCHLIST, encoding="utf-8"))
    except Exception as e:
        add("차단", f"watchlist 로드 실패: {e}", "governance_watchlist.json 복원(스캐너와 같은 폴더)")
        return {"entries": [], "probe": []}


def build_inventory(wl: dict) -> dict:
    inv: dict = {}
    for e in wl.get("entries", []):
        files: dict = {}
        for g in e.get("globs", []):
            for p in glob.glob(os.path.expanduser(g)):
                if os.path.isfile(p):
                    files[_rel(p)] = int(os.path.getmtime(p))
        inv[e["id"]] = files
    return inv


def diff_inventory(wl: dict, inv: dict) -> list:
    """전회 스냅샷과 비교해 변경을 changes에 기록, (onboard종류, 경로, 상태) 목록 반환."""
    prev = None
    if os.path.exists(STATE):
        try:
            prev = json.load(open(STATE, encoding="utf-8")).get("inventory")
        except Exception:
            prev = None
    if prev is None:
        changes.append("기준선 생성(첫 스캔) — 다음 스캔부터 신규/수정/삭제를 감지한다")
        return []
    onboard_of = {e["id"]: e.get("onboard") for e in wl.get("entries", [])}
    label_of = {e["id"]: e.get("label", e["id"]) for e in wl.get("entries", [])}
    out = []
    for eid, files in inv.items():
        old = prev.get(eid, {})
        new = sorted(set(files) - set(old))
        dele = sorted(set(old) - set(files))
        mod = sorted(k for k in set(files) & set(old) if files[k] != old[k])
        for p in new:
            changes.append(f"🆕 신규 [{label_of.get(eid, eid)}] {p}")
            out.append((onboard_of.get(eid), p, "new"))
        for p in mod:
            changes.append(f"✏️ 수정 [{label_of.get(eid, eid)}] {p}")
            out.append((onboard_of.get(eid), p, "mod"))
        for p in dele:
            changes.append(f"🗑 삭제 [{label_of.get(eid, eid)}] {p}")
            add("낮음", f"자산 삭제 감지: {p}", "카탈로그·매뉴얼의 언급 잔재 제거(/audit-docs 표적 교정)")
    return out


def save_state(inv: dict) -> None:
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump({"scanned_at": datetime.now().isoformat(timespec="seconds"), "inventory": inv},
              open(STATE, "w", encoding="utf-8"), ensure_ascii=False)


# ════════════ D. 신규 편입 판정 (유형별 기준) ════════════
def check_onboarding(changed: list) -> None:
    for kind, p, st in changed:
        if st != "new" or not kind:
            continue
        full = os.path.expanduser(p)
        b = os.path.basename(full)
        if kind == "governance":
            if "Context & Connectivity" not in _read(full):
                add("보통", f"신규 정책 헤더 없음: {b}", "R_Workflow_Header 표준 헤더 추가")
            if b not in _manual("05_rules.md"):
                add("보통", f"신규 정책 05_rules 미등재: {b}", "05_rules 일람에 목적·참조명령 등재")
        elif kind == "command":
            if b[:-3] not in _manual("07_workflow.md"):
                add("보통", f"신규 커맨드 07_workflow 미등재: /{b[:-3]}", "07_workflow 일람에 등재")
        elif kind == "skill":
            sk = os.path.basename(os.path.dirname(full))
            if sk not in _manual("06_skills.md"):
                add("보통", f"신규 스킬 06_skills 미등재: {sk}", "06_skills에 위치·목적 등재")
        elif kind == "hook":
            if b not in _manual("08_hooks.md"):
                add("보통", f"신규 훅 08_hooks 미등재: {b}", "08_hooks 표에 이벤트·목적 등재(+settings 등록 확인)")
        elif kind == "tool":
            if b not in _manual("04_filemap.md"):
                add("낮음", f"신규 도구 04_filemap 미등재: {b}", "04_filemap L4-도구 표에 등재")
        elif kind == "mcp":
            add("낮음", f"MCP 설정 신규: {b}", "R_MCP_Policy 부합 검토 + 매뉴얼 L6 갱신")


# ════════════ E. 횡전개 판정 (변경 → 매뉴얼 미반영 의심) ════════════
PROPAGATE_KINDS = {"governance", "command", "hook", "tool", "guard", "l1"}


def _load_ack() -> dict:
    """확인 원장 — '반영할 내용이 없음을 사람이 확인했다'는 기록.
    mtime 비교만으로는 *갱신할 것이 없는 매뉴얼*도 영구히 finding 으로 남아
    경보 피로를 만들고, 결국 no-op 터치로 스캐너를 속이는 유인이 된다."""
    try:
        return json.load(open(ACKLIST, encoding="utf-8"))
    except Exception:
        return {}


def check_propagation(changed: list) -> None:
    acks = _load_ack()
    manuals = {}
    for d in (os.path.join(CODING, "docs/claude/manual"), os.path.join(CODING, "docs/antigravity/manual")):
        for m in glob.glob(os.path.join(d, "*.md")):
            manuals[m] = (int(os.path.getmtime(m)), _read(m))
    for kind, p, st in changed:
        if kind not in PROPAGATE_KINDS:
            continue
        full = os.path.expanduser(p)
        if not os.path.exists(full):
            continue
        b = os.path.basename(full)
        # ★ **ack 원장 자신은 횡전개 대상이 아니다**(2026-08-22 · /audit-docs 실측).
        #   ack 를 기록하는 행위가 이 파일의 mtime 을 올리므로 `at < mtime` 이 **항상** 성립한다 —
        #   즉 **ack 로는 자기 자신을 억제할 수 없어** 매 스캔마다 같은 finding 이 뜬다.
        #   실제로 2026-08-22 감사에서 4건을 1건으로 줄였는데 남은 1건이 이것이었다.
        #   ⚠️ 이 파일은 「무엇을 확인했나」의 원장이지 규칙 자산이 아니다 — 매뉴얼이 서술할 내용이 없다.
        if b == os.path.basename(ACKLIST):
            continue
        src_m = int(os.path.getmtime(full))
        stale = sorted(f"{os.path.basename(os.path.dirname(os.path.dirname(m)))}/{os.path.basename(m)}"
                       for m, (mt, txt) in manuals.items() if b in txt and mt < src_m)
        if stale:
            a = acks.get(b) or {}
            if float(a.get("at", 0)) >= src_m and a.get("why"):
                stats.append(f"ack 적용: {b} (확인 {a.get('by', '?')} — {a['why'][:40]}…)")
                continue
            add("보통", f"횡전개 미반영 의심: {b} 변경 후 언급 매뉴얼 미갱신 → {', '.join(stale[:5])}",
                "/audit-docs 표적 교정 or 반영 불필요면 governance_scan_ack.json 에 사유와 함께 확인 기록")
        if kind == "mcp" and st == "mod":
            add("낮음", f"MCP 설정 변경: {b}", "R_MCP_Policy 부합 검토 + 매뉴얼 L6 갱신")
    # L1 쌍둥이: CLAUDE.md가 바뀌었는데 GEMINI.md가 더 오래됐으면 동기화 검토
    cl, ge = os.path.join(HOME, ".claude/CLAUDE.md"), os.path.join(HOME, ".gemini/GEMINI.md")
    if any(p.endswith("CLAUDE.md") for _, p, _ in changed) and os.path.exists(ge) \
            and os.path.getmtime(ge) < os.path.getmtime(os.path.realpath(cl)):
        add("낮음", "L1 쌍둥이 동기화 검토: CLAUDE.md 변경 후 GEMINI.md 미갱신", "공통 규칙 변경이면 GEMINI.md 반영(환경 전용이면 무시)")


# ════════════ V. 벤더링 세대 (원본 도구 ↔ 프로젝트 복사본) ════════════
# R_Implementation_Build 「벤더링 도구의 유지 의무」의 기계 강제.
#
# ⚠️ **E축과 축이 다르다.** E는 「자산 → 그것을 언급한 *매뉴얼*」(문서)을 본다.
#    여기는 「원본 도구 → 그 *복사본*」(실물)을 본다. 그래서 E가 아무리 초록이어도
#    사본은 얼마든지 갈라질 수 있었고, 실제로 갈라져 있었다.
#
# 실측 2026-09-14 (Web_Example /pjt-check): 엑셀 검사 도구를 가진 10개 프로젝트가
#   **전부 다른 세대**(템플릿과 5~119줄 차이) · 2곳은 도구 부재로 검사가 통째로 빠진 채
#   매 회차 「문제 없음」 · 3곳은 구버전이라 「점검만」 하는 호출이 MANUAL.xlsx 를 저장했다.
#   그동안 이 스캐너는 한 번도 경고하지 않았다 — **감시망에 이 축이 없었기 때문이다.**
PROJECTS = os.path.join(CODING, "projects")
TEMPLATES = os.path.join(HOME, ".agents/tools/templates")

# 사본이 놓이는 자리: 템플릿 파일명 → 프로젝트 안 상대 경로.
# ⚠️ 여기 없는 템플릿은 **검사되지 않는다**(통과가 아니라 미검사) — 새 벤더링 도구를 만들면 등재한다.
VENDORED = {
    "build_analysis.py": "scripts/build_analysis.py",
    "exec_plan.py":      "scripts/exec_plan.py",
    "unconsumed_guard.py": "scripts/unconsumed_guard.py",
}
# 사본이 «있어야 하는» 프로젝트를 가리는 표시. 이게 없으면 그 도구가 필요 없는 프로젝트다.
REQUIRED_IF = {
    "build_analysis.py": "docs/pjt-start/MANUAL.xlsx",
    "exec_plan.py":      "docs/pjt-start/MANUAL.xlsx",
    "unconsumed_guard.py": "docs/pjt-start/TRACE.yaml",
}


def check_vendored_generation() -> None:
    if not os.path.isdir(PROJECTS):
        return
    acks = _load_ack()
    projects = sorted(d for d in glob.glob(os.path.join(PROJECTS, "*")) if os.path.isdir(d))
    missing: list[str] = []
    stale: list[str] = []
    checked = 0
    for tname, relpath in VENDORED.items():
        tpl = os.path.join(TEMPLATES, tname)
        if not os.path.exists(tpl):
            add("보통", f"벤더링 원본 없음: templates/{tname}",
                "VENDORED 목록에서 빼거나 템플릿을 복구 — 원본이 없으면 사본을 검사할 수 없다")
            continue
        tpl_m = int(os.path.getmtime(tpl))
        for d in projects:
            gate = REQUIRED_IF.get(tname)
            if gate and not os.path.exists(os.path.join(d, gate)):
                continue          # 그 도구가 필요 없는 프로젝트 — 검사 대상 아님
            name = os.path.basename(d)
            cp = os.path.join(d, relpath)
            checked += 1
            if not os.path.exists(cp):
                missing.append(f"{name}/{relpath}")
                continue
            if int(os.path.getmtime(cp)) < tpl_m:
                stale.append(f"{name}/{os.path.basename(relpath)}")
    stats.append(f"벤더링 사본 대조: {checked}건 (뒤처짐 {len(stale)} · 부재 {len(missing)})")

    # ⚠️ 「부재」가 「뒤처짐」보다 무겁다 — 뒤처진 사본은 낡은 검사라도 «돌지만»,
    #    없는 사본은 검사가 통째로 «없으면서» 보고서에는 아무 말도 남기지 않는다.
    if missing:
        a = acks.get("vendored:missing") or {}
        if not a.get("why"):
            add("높음", f"벤더링 누락 {len(missing)}건 — 그 검사는 한 번도 돌지 않는다: {', '.join(missing[:5])}"
                        + (" …" if len(missing) > 5 else ""),
                "해당 프로젝트에 templates/ 에서 복사 + vendored-from 머리줄 기재 "
                "(R_Implementation_Build 「벤더링 도구의 유지 의무」 3)")
    if stale:
        a = acks.get("vendored:stale") or {}
        if float(a.get("at", 0)) >= max(int(os.path.getmtime(os.path.join(TEMPLATES, t)))
                                        for t in VENDORED if os.path.exists(os.path.join(TEMPLATES, t))) \
                and a.get("why"):
            stats.append(f"ack 적용: 벤더링 뒤처짐 {len(stale)}건 (확인 {a.get('by', '?')} — {a['why'][:40]}…)")
        else:
            add("보통", f"벤더링 사본 뒤처짐 {len(stale)}건 — 원본이 나중에 고쳐졌다: {', '.join(stale[:5])}"
                        + (" …" if len(stale) > 5 else ""),
                "변경분을 사본에 이식(특화 보정이 있으면 통째 덮지 말 것) or "
                "governance_scan_ack.json 의 `vendored:stale` 에 사유 기록")


# ════════════ F. 감시망 자가 감사 (watchlist 스스로 성장) ════════════
def check_probe(wl: dict) -> None:
    for pr in wl.get("probe", []):
        root = os.path.expanduser(pr["root"])
        if not os.path.isdir(root):
            continue
        # `skip` — 하네스가 관리하는 하위 폴더(예: ~/.claude/skills/synced/ · claude.ai 동기화 스킬 버킷).
        #   SKILL.md 가 한 단계 더 아래에 있어 「스킬 폴더인데 SKILL.md 없음」 오탐이 났다(2026-09-17).
        skip = set(pr.get("skip", []))
        items = [d for d in os.listdir(root) if not d.startswith(".") and d not in skip]
        if pr.get("expect") == "skill_md":
            for d in items:
                sub = os.path.join(root, d)
                if os.path.isdir(sub) and not os.path.exists(os.path.join(sub, "SKILL.md")):
                    add("보통", f"스킬 폴더인데 SKILL.md 없음: {_rel(sub)}", "SKILL.md 작성 or 폴더 정리")
        known = pr.get("known")
        if known:
            for d in items:
                if d not in known:
                    add("낮음", f"watchlist 미등재 후보: {_rel(os.path.join(root, d))}",
                        "새 자산 유형이면 governance_watchlist.json entries/known에 등재, 아니면 정리")


# ════════════ H. 규칙 ID ↔ 검사 주체 대조 (정본 자기지정) ════════════
# 정본이 <!-- RULE-CONSUMERS ... --> 로 "이 규칙은 누가 검사하는가"를 선언하면,
# 그 문서에 해당 ID가 실제로 있는지 대조한다. 정본 개정 시 점검 스킬이 뒤처지는 것을
# 사람의 기억이 아니라 기계가 잡는다 (2026-08-19: optimize-space가 4항목 뒤처진 채
# 통과를 내주던 것을 손으로 grep 해서야 발견 — 그 대조를 여기로 옮긴다).
CONSUMER_RE = re.compile(r"<!--\s*RULE-CONSUMERS\s*(.*?)-->", re.S)


def _expand_ids(spec: str) -> list:
    """'H1.4.1-H1.4.10' → [H1.4.1 … H1.4.10]. 범위가 아니면 그대로 1개."""
    spec = spec.strip()
    if "-" not in spec:
        return [spec]
    lo, hi = (x.strip() for x in spec.split("-", 1))
    m1, m2 = re.match(r"^(.*?)(\d+)$", lo), re.match(r"^(.*?)(\d+)$", hi)
    if not (m1 and m2 and m1.group(1) == m2.group(1)):
        return [lo, hi]
    return [f"{m1.group(1)}{i}" for i in range(int(m1.group(2)), int(m2.group(2)) + 1)]


def _cites(txt: str, rid: str) -> bool:
    return re.search(re.escape(rid) + r"(?!\d)", txt) is not None


def check_rule_consumers() -> None:
    for src in sorted(glob.glob(os.path.join(HOME, ".agents/governance/*.md"))):
        txt = _read(src)
        blocks = CONSUMER_RE.findall(txt)   # 선언이 여러 개일 수 있다(규칙군마다 1개)
        if not blocks:
            continue
        sb = os.path.basename(src)
        for line in "\n".join(blocks).splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "::" not in line:
                continue
            spec, targets = line.split("::", 1)
            ids = [i for i in _expand_ids(spec) if _cites(txt, i)]   # 정본에 실재하는 ID만
            if not ids:
                add("낮음", f"RULE-CONSUMERS 선언이 가리키는 ID가 정본에 없음: {sb} :: {spec.strip()}",
                    "선언의 ID 범위를 정본 실제와 맞춘다")
                continue
            for t in (x.strip() for x in targets.split(",") if x.strip()):
                tp = os.path.expanduser(t)
                ttxt = _read(tp)
                if not ttxt:
                    add("보통", f"검사 주체 문서 없음: {t} ({sb} 선언)", "경로 수정 또는 선언 갱신")
                    continue
                missing = [i for i in ids if not _cites(ttxt, i)]
                if missing:
                    add("보통",
                        f"규칙 미검사: {sb} 의 {', '.join(missing)} 가 {_rel(tp)} 에 없음",
                        "검사 주체에 해당 규칙의 판정 방법·위반 시 조치를 추가 (R_Project_Structure §5 소비 스킬 동시 갱신 의무)")


# ════════════ I. 연결부 정합 (2026-08-21 신설) ════════════
# 계기: /app-clone 이 상류 스킬(pjt-start·optimize-space)에서 읽기만 하고 되쓰지 않아
# 6곳이 갈라져 있었다. 그중 둘은 기계로 판정 가능해 여기서 막는다.
# 나머지 넷(읽기/쓰기 짝·책임 경계 이행·결정 중복·경고 인계)은 의미 판정이라 /audit-docs 소관.

SKILL_GLOBS = (".claude/commands/*.md", ".agents/workflows/*.md")
ARTIFACT_RE = re.compile(r"`?(docs/[a-z][a-z0-9_-]*)/")
# 정본 사전에 없어도 되는 것: pjt-start 계열 산출물과 이미 H1.6 에 있는 이름은 아래서 인용 확인으로 걸러진다
ARTIFACT_SKIP = {"docs/pjt-start", "docs/design"}   # pjt-start 고유(정본 §1.5·S4 가 따로 규정)


def _artifact_section(txt: str) -> str:
    """'## 산출물' 절만 뽑는다 — 본문 전체를 훑으면 남의 폴더 언급까지 걸린다."""
    m = re.search(r"^#{1,3}\s*산출물\s*$(.*?)(?=^#{1,3}\s|\Z)", txt, re.M | re.S)
    return m.group(1) if m else ""


def check_artifact_registration() -> None:
    """워크플로가 자기 산출물 폴더를 선언했는데 정본 폴더 사전(H1.6)에 없으면 지목.

    없으면 정리 스킬이 그 폴더를 고아·잔재로 보고 지운다 — 2026-08-21 실측:
    /app-clone 의 docs/app-clone/ 이 미등재라 parity/*.png 가 고아 스캔에,
    PARITY.md 가 잔재 판정에 노출돼 있었다."""
    canon = _read(os.path.join(HOME, ".agents/governance/R_Project_Structure.md"))
    if not canon:
        return
    seen: dict[str, str] = {}
    for g in SKILL_GLOBS:
        for f in sorted(glob.glob(os.path.join(HOME, g))):
            sec = _artifact_section(_read(f))
            for d in ARTIFACT_RE.findall(sec):
                if d not in ARTIFACT_SKIP:
                    seen.setdefault(d, _rel(f))
    for d, src in sorted(seen.items()):
        if d + "/" not in canon:
            add("보통",
                f"산출물 폴더 미등재: {src} 가 선언한 {d}/ 가 R_Project_Structure 폴더 사전(H1.6)에 없음",
                f"H1.6 에 {d}/ 를 신설하고 /optimize-space 의 고아(④)·잔재(⑫)·보존(K3) 목록에 함께 넣는다")


CANON_LIST_RE = re.compile(r"<!--\s*CANONICAL-LIST\s+([\w./-]+)\s*:\s*(.*?)\s*-->", re.S)


def _norm_items(raw: str) -> tuple:
    return tuple(sorted(x.strip().strip("`") for x in raw.split(",") if x.strip()))


def check_canonical_lists() -> None:
    """정본이 CANONICAL-LIST 로 선언한 목록을, 소비 스킬이 `<name>{a, b, c}` 로 다르게
    열거하고 있으면 지목.

    2026-08-21 실측: 정본 H1.4.9 의 shared/ 는 5칸인데 /app-clone 은 rules/ 를 포함한
    6칸을 「정본을 따른다」며 인용하고 있었다. 열거가 갈리면 생성 쪽이 안 만든 폴더를
    소비 쪽이 기준으로 삼는다."""
    for src in sorted(glob.glob(os.path.join(HOME, ".agents/governance/*.md"))):
        ctxt = _read(src)
        for name, raw in CANON_LIST_RE.findall(ctxt):
            want = _norm_items(raw)
            if not want:
                continue
            pat = re.compile(re.escape(name) + r"\{([^}]*)\}")
            for g in SKILL_GLOBS + ("../.agents/governance/*.md",):
                for f in sorted(glob.glob(os.path.join(HOME, g))):
                    if os.path.realpath(f) == os.path.realpath(src):
                        continue
                    for m in pat.findall(_read(f)):
                        got = _norm_items(m)
                        if got and got != want:
                            add("보통",
                                f"정본 목록 불일치: {_rel(f)} 의 {name}{{…}} 가 "
                                f"{os.path.basename(src)} 선언과 다름 "
                                f"(빠짐 {sorted(set(want)-set(got)) or '없음'} · "
                                f"추가 {sorted(set(got)-set(want)) or '없음'})",
                                "정본을 먼저 고치고 소비 스킬 전부에 같은 목록을 내린다 "
                                "(R_Project_Structure §5 소비 스킬 동시 갱신 의무)")


# ════════════ G. 미커밋 경고 (정보성) ════════════
def check_uncommitted() -> None:
    try:
        out = subprocess.run(["git", "-C", DOT, "status", "--porcelain"],
                             capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return
    changed = [ln for ln in out.splitlines() if ln.strip()]
    if changed:
        names = ", ".join(sorted({ln[3:].split("/")[-1] for ln in changed})[:6])
        stats.append(f"⚠미커밋 {len(changed)}건({names}…) — 커밋 권장")



# ════════════ J. 디자인 개정 제안 미처리 (2026-11-21 · design 스킬 목적 8 «스킬 자체를 발전») ════════════
# /design check 8단계가 프로젝트 design_report.md 「표준 개정 제안」에 제안을 쌓는다. 그런데 표준으로 가는
# 길을 지키는 것이 없어 «기록»에서 멈춘 채 남았다(Web_Example 2026-11-21 · 2건). 처리 칸에 끝맺음 말이 없는 행을 센다.
DESIGN_DONE = ("반영", "등재", "기각", "보류", "해소", "폐기")
# 끝맺음 말이 들어 있어도 아직 안 끝난 칸 — 「반영 승인 대기」·「등재 재요청」·「반영 제안」(Web_Example 2026-11-21: 2건이 처리로 셌다).
# 「(원래: …)」 뒤는 옛 문구라 판정에서 뺀다.
DESIGN_PENDING = re.compile(r"대기|재요청|(?:반영|등재)\s*제안")


def _design_done(cell: str) -> bool:
    core = cell.split("(원래")[0]
    return not DESIGN_PENDING.search(core) and any(w in core for w in DESIGN_DONE)


def check_design_proposals() -> None:
    reports = sorted(glob.glob(os.path.join(CODING, "projects/*/docs/design/design_report.md")))
    if not reports:
        stats.append("디자인 개정 제안: 보고서 0개 — 미검사")
        return
    pending_total = 0
    for rp in reports:
        proj = rp.split("/projects/")[1].split("/")[0]
        on, col, rows = False, None, []
        for line in _read(rp).splitlines():
            if re.match(r"^#+ .*표준 개정 제안", line):
                on, col = True, None
                continue
            if on and re.match(r"^#+ ", line):
                on = False
            if not (on and line.startswith("|")):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if col is None:
                col = next((i for i, c in enumerate(cells) if c.strip("* ") == "처리"), None)
                continue
            if col is None or set("".join(cells)) <= set("-: "):
                continue
            if col < len(cells) and not _design_done(cells[col]):
                rows.append(cells[1][:30] if len(cells) > 1 else cells[0][:30])
        if rows:
            pending_total += len(rows)
            add("보통", f"디자인 개정 제안 미처리 {len(rows)}건: {proj} ({', '.join(rows[:3])}…)",
                "표준(~/.agents/governance 디자인 3종)에 등재하거나 처리 칸에 기각·보류 사유를 적는다 — /design check 8단계")
    stats.append(f"디자인 개정 제안: 보고서 {len(reports)}개 · 미처리 {pending_total}건")

# ════════════ 머리말 판 = 이력 최신 판 (2026-11-09 · design check 환류 #24) ════════════
# 규칙(#22)으로 두 번 적었는데 두 번 다 재발했다 — 기계로 옮긴다.
# 이력 줄을 못 찾는 문서는 «미검사»로 센다(통과 아님).
def _ver(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def check_status_history() -> None:
    unread = []
    for p in sorted(glob.glob(os.path.join(HOME, ".agents/governance/*.md"))):
        t = _read(p)
        m = re.search(r"\*\*Status\*\*:[^\n]*?\(v(\d+\.\d+)", t)
        hist = re.findall(r"^(?:\*v|\| v)(\d+\.\d+)\b", t, flags=re.M)
        if not m or not hist:
            unread.append(os.path.basename(p))
            continue
        head, last = m.group(1), max(hist, key=_ver)
        if head != last:
            add("보통", f"머리말 판 v{head} ≠ 이력 최신 판 v{last}: {_rel(p)}",
                "머리말 Status 와 이력 꼬리를 같은 판으로 맞춘다(빠진 쪽을 채운다)")
    if unread:
        stats.append(f"판 대조 미검사 {len(unread)}건(머리말 판 또는 이력 줄 없음: {', '.join(unread[:5])}{'…' if len(unread) > 5 else ''})")


# ════════════ 쌍둥이 존재·대칭 ════════════
def check_twin() -> None:
    if not os.path.exists(os.path.join(HOME, ".gemini/GEMINI.md")):
        add("긴급", "Antigravity 쌍둥이 글로벌 룰 없음: ~/.gemini/GEMINI.md", "GEMINI.md 복원")
        return
    c_man = {os.path.basename(p) for p in glob.glob(os.path.join(CODING, "docs/claude/manual/0*.md"))}
    a_man = {os.path.basename(p) for p in glob.glob(os.path.join(CODING, "docs/antigravity/manual/0*.md"))}
    for miss in sorted(c_man - a_man):
        add("낮음", f"Antigravity 매뉴얼 누락(대칭 깨짐): {miss}", "docs/antigravity/manual에 대응 문서 작성")
    for cfg in glob.glob(os.path.join(HOME, ".gemini/**/mcp*.json"), recursive=True):
        t = _read(cfg)
        if "GITHUB_PERSONAL_ACCESS_TOKEN" in t and "GITHUB_TOKEN" not in t:
            add("낮음", f"MCP env키 불일치: {_rel(cfg)}", "Claude측(GITHUB_TOKEN)과 키 이름 통일 검토")


# ════════════ 보고서 (최근 3회 누적) ════════════
def write_report(now: str) -> None:
    sev_order = {"차단": 0, "긴급": 1, "보통": 2, "낮음": 3}
    findings.sort(key=lambda f: sev_order.get(f[0], 9))
    lines = [f"# 거버넌스 스캔 보고 — {now}", ""]
    lines.append(f"- 측정: `governance_scan.py` · 스냅샷: {' · '.join(stats) if stats else '—'}")
    if changes:
        lines += ["", "## 전회 대비 변경", ""] + [f"- {c}" for c in changes[:30]]
        if len(changes) > 30:
            lines.append(f"- … 외 {len(changes) - 30}건")
    if not findings:
        lines += ["", "✅ **문제 없음** — 구조·카탈로그·편입·횡전개·감시망 전부 정상.", ""]
    else:
        lines += ["", f"⚠️ **{len(findings)}건 발견** (심각도순)", "",
                  "| 심각도 | 문제 | 개선안 |", "| :--- | :--- | :--- |"]
        for sev, msg, fix in findings:
            lines.append(f"| {sev} | {msg} | {fix} |")
        lines.append("")
    block = "\n".join(lines)
    prev = _read(REPORT)
    parts = [block] + [p for p in re.split(r"(?=^# 거버넌스 스캔 보고 — )", prev, flags=re.M) if p.strip()]
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(parts[:3]).rstrip() + "\n")


def main() -> int:
    # portable: guarded — 이 도구는 공용 규칙 폴더(~/.agents/governance)가 있는 환경을 검사한다. 없으면 «모름»으로 멈춘다
    if not os.path.isdir(os.path.join(HOME, ".agents/governance")):
        print("[governance_scan] 모름 — 공용 규칙 폴더(~/.agents/governance)가 없는 환경이라 검사하지 않는다")
        return 3
    wl = load_watchlist()
    inv = build_inventory(wl)
    changed = diff_inventory(wl, inv)      # C
    check_onboarding(changed)              # D
    check_propagation(changed)             # E
    check_vendored_generation()            # V 벤더링 세대(원본 도구 ↔ 사본)
    check_probe(wl)                        # F
    check_symlinks_and_coverage()          # A
    check_broken_links()
    check_copy_orphans()
    check_deploy_freshness()       # A-2 배포본 신선도
    check_asset_naming()           # A-3 이름 표기(R_Workflow_Header §3.5)
    check_catalog()                        # B
    check_catalog_registration()
    check_rule_consumers()                 # H
    check_artifact_registration()          # I-1
    check_canonical_lists()                # I-2
    check_status_history()                 # I-3 머리말 판 = 이력 판
    check_design_proposals()               # J 디자인 개정 제안 미처리
    check_uncommitted()                    # G
    check_twin()
    save_state(inv)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    write_report(now)
    if findings:
        print(f"[governance_scan] {now} — {len(findings)}건 발견 → {_rel(REPORT)}")
        for sev, msg, _ in findings:
            print(f"  [{sev}] {msg}")
        return 1
    print(f"[governance_scan] {now} — 문제 없음 ✓ (변경 {len(changes)}건 기록)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
