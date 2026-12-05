#!/usr/bin/env python3
"""스킬 문서의 «선언–실행 간극» 검출 — 적혀 있는데 실행 경로에 없는 것.

── 왜 이 도구가 생겼나 (2026-09-01 실측) ──────────────────────────────
`/pjt-check` 가 엑셀 내부 정합 검사를 **한 회차 통째로 빠뜨렸다.** 문서에는 분명히
「`build_analysis.py verify()` — 호출해 재사용」이라 적혀 있었다. 그런데 그것이 적힌 곳은
**역할 분담 표**였고, 그 표의 나머지 줄은 전부 「다른 커맨드에 **넘긴다**」였다.
한 줄만 「내가 **부른다**」라는 다른 뜻인데 같은 표에 있어, 표 전체가 「소관 밖」으로 읽혔다.
**실행 절차(Step 0)에는 그 명령이 없었다** — 절차를 따르면 영영 호출하지 않는 구조였다.

같은 저장소가 같은 날 두 번 더 잡은 결함이다:
  · CLAUDE.md 배치표에 `test` 가 적혀 있었지만 CI 워크플로에는 없었다.
  · `colors.xml` 에 브랜드색이 적혀 있었지만 prebuild 가 매번 지웠다.
**적혀 있는 것과 도는 것은 다르다.** 그 간극은 조용하다 — 아무도 실패하지 않기 때문이다.

── 무엇을 보는가 ────────────────────────────────────────────────
문서를 두 층으로 나눈다:
  · **실행층** — ```bash / ```sh / ```shell 코드블록. 사람이 그대로 돌리는 것.
  · **선언층** — 그 밖 전부(산문·표·인용). 사람이 «읽는» 것.
선언층에만 등장하고 실행층에 한 번도 없는 **실행물**(스크립트 파일)을 후보로 낸다.

⚠️ **후보이지 판정이 아니다.** 「그 스킬이 그것을 부를 의무가 있는가」는 기계가 모른다 —
   남에게 넘기는 것일 수도, 배경 설명일 수도 있다. 사람이 가른다(/audit-docs 절차).
   그래서 심각도를 매기지 않고 목록만 낸다.

사용:
  python3 ${CLAUDE_SKILL_DIR}/shared/tools/skill_exec_gap.py                 # 사용자 커맨드·스킬 전수
  python3 ${CLAUDE_SKILL_DIR}/shared/tools/skill_exec_gap.py <경로…>          # 특정 파일만
  python3 ${CLAUDE_SKILL_DIR}/shared/tools/skill_exec_gap.py --json          # 기계 판독용
종료 코드: 후보가 있으면 1, 없으면 0.
"""
import json
import os
import re
import sys
from glob import glob

# 실행물로 보는 것 — **도구답게 생긴 이름만** 센다.
#   · 소문자로 시작하고 3자 이상 (`Next.js`·`Node.js` 같은 고유명사를 뺀다)
#   · 확장자는 py·mjs·sh 만. `.js`/`.ts` 는 소스 파일이 대부분이라 오탐이 압도한다
#     (`next-env.d.ts`·`tokens.generated.ts` 는 부르는 것이 아니라 만들어지는 것이다).
# 데이터 파일(.yaml·.md·.xlsx)과 슬래시 커맨드(/audit-docs)도 «부르는 것»이 아니다.
EXEC_RE = re.compile(r"\b([a-z][a-z0-9_-]{2,}(?:\.[a-z0-9_-]+)*\.(?:py|mjs|sh))\b")
FENCE_RE = re.compile(r"```(bash|sh|shell|console)\n(.*?)```", re.S)

# 인라인 백틱 안의 «셸에 그대로 붙여 돌릴 수 있는» 명령. 이것도 실행층으로 친다 —
# 코드블록만 실행층으로 보면, 산문에 완전한 명령을 적어 둔 문서가 통째로 거짓 경보가 된다.
INLINE_CMD_RE = re.compile(
    r"`\s*(?:python3?|node|pnpm|npm|npx|bash|sh)\s+[^`]+`"
    # `scripts/x.py check` 꼴. ⚠️ **괄호가 있으면 명령이 아니다** — `x.py verify()` 는
    # 파이썬 함수 표기라 셸에 붙일 수 없다. 이 예외가 없으면 정작 잡아야 할 것을 놓친다
    # (2026-09-01: 검사기 첫 판이 바로 그 이유로 /pjt-check 의 결함을 통과시켰다).
    r"|`\s*[\w./~-]+\.(?:py|mjs|sh)\s+[a-z][\w-]*[^`()]*`",
)

# ⚠️ **함수 호출 표기**는 실행형이 아니다 — 셸에 붙여 넣을 수 없다.
#    2026-09-01 실측: `/pjt-check` 역할 분담 표의 「`build_analysis.py verify()` — 호출해
#    재사용」이 정확히 이 꼴이었고, 그 회차에서 검사가 통째로 빠졌다.
#    「부르라」고 적혀 있으나 **부르는 법이 적혀 있지 않은** 상태다.
FUNC_CALL_RE = re.compile(r"`\s*([\w./~-]+\.(?:py|mjs))\s+(\w+)\(\)\s*`")

# 실행층에 없어도 «간극이 아닌» 것 — 도구가 아니라 산출물·설정이다.
NOT_A_TOOL = {
    "eslint.config.mjs", "next.config.mjs", "next.config.js",
    "vitest.config.mjs", "jest.config.mjs",   # 설정 파일 — 부르는 것이 아니다
}

# ── 확인해서 «간극이 아니다»로 판정한 것 (2026-09-01 전수 감사) ──────────────
# ⚠️ **사유 없이 넣지 않는다.** 사유가 없으면 다음 사람이 「왜 빠져 있지」를 다시 조사하거나,
#    더 나쁘게는 진짜 결함을 여기 밀어 넣어 조용히 지운다.
#    판정이 바뀌면(예: 훅이 사라지면) 이 줄을 지우는 것이 완료 조건이다.
EXEMPT: dict[tuple[str, str], str] = {
    # optimize-sns(2026-11-13 audit-docs): 부르는 도구가 아니라 훅 언급·감시자 표기다
    ("SKILL.md", "optimize_sns_gate.py"): "optimize-sns — Contents 프로젝트 Stop 훅이 자동으로 돈다. 사람이 부르지 않는다",
    ("SKILL.md", "metricool_sync.py"): "optimize-sns — X 제외 감시자 〔〕 표기. 실행 명령은 <sns>/flow.md 7단계에 있다",
    ("audit-docs.md", "audit_docs_detector.py"): "훅이 편집 순간 자동으로 돈다 — 사람이 부르는 것이 아니다",
    ("audit-docs.md", "audit_docs_stop_gate.py"): "Stop 훅. 해제 명령(rm)은 Step 5 코드블록에 있다",
    ("audit-docs.md", "audit_full_reminder.sh"): "분기 리마인더 훅. 이력 남기는 touch 는 문서에 있다",
    ("PROCEDURE.md", "render.mjs"):  # make-doc kinds/blog — 키는 basename 이라 절차 이름이 안 들어간다
        "실행층에 이미 명령줄이 있다(`PW_ROOT=… node ~/.claude/skills/make-doc/kinds/blog/assets/figure/render.mjs <src> <out>`) — 자리표시자 때문에 선언층으로 읽혔다",
    ("PROCEDURE.md", "build_pptx.py"): "make-doc kinds/manual — 이 절차가 «만드는» 산출물의 예시 — 부르는 도구가 아니다",
    ("optimize-space.md", "idf.py"): "ESP-IDF 실측 사례 인용(다른 프로젝트 이야기)",
    ("optimize-space.md", "ingest.py"): "「재생성 함정」 설명의 예시",
    ("pjt-check.md", "state_banner.py"): "세션 시작 배너 — 자동으로 뜬다. 부르는 것이 아니다",
    ("pjt-check.md", "unconsumed_guard.py"): "Step 0 에 명령이 있다(이 언급은 훅 설명)",
    # ⚠️ 이 둘은 **항목 12 의 계기 설명**이다 — 2026-09-01 결함을 «사례로 인용»한 것이지
    #    audit-docs 가 그 도구를 부르라는 지시가 아니다. (이 도구가 제 문서를 물었다.)
    ("audit-docs.md", "build_analysis.py"): "항목 12 의 계기 설명 — 과거 결함 사례 인용",
    ("audit-docs.md", "build_analysis.py verify()"): "항목 12 의 계기 설명 — 과거 결함 사례 인용",
    # 2026-09-17 /audit-docs — 아래 셋은 «부르라»는 지시가 아니다.
    ("pjt-start.md", "variant_guard.py"): "프로젝트에 «심는» 가드 — 그 프로젝트의 pre-commit 훅이 돈다. 스킬이 부르는 것이 아니다",
    ("pjt-start.md", "raw_value_guard.py"): "위와 같다(구현 규율 4 「디자인은 자리를 고친다」의 감시자)",
    # 2026-09-28 /audit-docs — 둘 다 «부르라»는 지시가 아니다(항목 12 사람 판정).
    ("optimize-space.md", "artifact_placement_gate.py"):
        "PreToolUse 훅이 자동으로 돈다 — 작업 디렉터리 경고의 «근거»로 이름을 든 것이지 부르는 도구가 아니다",
    ("optimize-space.md", "build_design_refs.py"):
        "④-4 의 2026-09-28 실측 «사례» 인용(프로젝트 스크립트가 스킬에 불려 살아남은 예) — 이 스킬이 부르는 도구가 아니다",
    # 2026-11-14 /audit-docs — login-kit 대조 모드의 감시자 표기(항목 12 사람 판정)
    ("SKILL.md", "entry_flow_gate.py"):
        "login-kit — 전역 PostToolUse·Stop 훅이 자동으로 돈다(대조 모드를 부르는 쪽). 스킬이 부르는 도구가 아니다",
    # 2026-11-12 /audit-docs — 신규 스킬 3개(항목 12 사람 판정)
    ("SKILL.md", "check_insta.py"):
        "optimize-sns/SKILL.md 는 갈래 표다 — 실행 명령은 instagram/flow.md 코드블록(`python3 …/check_insta.py done <계정>` 등)에 있다",
    ("SKILL.md", "check_metricool.py"):
        "optimize-sns/SKILL.md 갈래 표 — 실행 명령은 metricool/flow.md 1단계 표에 있다",
    ("SKILL.md", "timeline.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
    ("SKILL.md", "sfx_gen.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
    ("SKILL.md", "sfx.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
    ("SKILL.md", "music.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
    ("SKILL.md", "instruments.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
    ("SKILL.md", "dsp.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
    ("SKILL.md", "mix.py"):
        "외부 배포 스킬 cartoon-3d-short 8단계의 소리 도구 목록 — 도구는 templates/audio/ 에 있고 작업 폴더로 복사해 쓴다(2026-11-12 경로 교정)",
}


def split_layers(text: str) -> tuple[str, str]:
    """(실행층, 선언층) — 「그대로 돌릴 수 있는 것」과 「읽는 것」."""
    runs = "\n".join(m.group(2) for m in FENCE_RE.finditer(text))
    decl = FENCE_RE.sub("\n", text)
    runs += "\n" + "\n".join(m.group(0) for m in INLINE_CMD_RE.finditer(decl))
    return runs, decl


def scan_file(path: str) -> dict[str, list[str]]:
    """{'gap': [...], 'funcform': [...]} — 뒤엣것이 더 나쁘다(부르라면서 부르는 법이 없다)."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return {}
    runs, decl = split_layers(text)
    in_run = {m.group(1) for m in EXEC_RE.finditer(runs)}
    in_decl = {m.group(1) for m in EXEC_RE.finditer(decl)}
    base = os.path.basename(path)
    gap = sorted(
        g for g in (in_decl - in_run - NOT_A_TOOL)
        if not g.startswith("__") and (base, g) not in EXEMPT
    )
    func = sorted({f"{m.group(1)} {m.group(2)}()" for m in FUNC_CALL_RE.finditer(decl)
                   if m.group(1) not in in_run
                   and (base, f"{m.group(1)} {m.group(2)}()") not in EXEMPT})
    out = {}
    if gap:
        out["gap"] = gap
    if func:
        out["funcform"] = func
    return out


def targets(argv: list[str]) -> list[str]:
    if argv:
        return argv
    home = os.path.expanduser("~")
    out = sorted(glob(f"{home}/.claude/commands/*.md"))
    out += sorted(glob(f"{home}/.claude/skills/*/SKILL.md"))
    out += sorted(glob(f"{home}/.claude/skills/*/kinds/*/PROCEDURE.md"))  # 2026-11-20 make-doc 이 옛 스킬 셋을 종류 절차로 품음
    return out


def main() -> int:
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv[1:]
    found: dict[str, dict] = {}
    for f in targets(argv):
        r = scan_file(f)
        if r:
            found[f] = r

    if as_json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 1 if found else 0

    if EXEMPT and not argv:
        print(f"ℹ 면제 {len(EXEMPT)}건(사유 등재분)은 세지 않았다 — 목록은 이 파일의 EXEMPT.\n")

    if not found:
        print("✓ 선언–실행 간극 없음 — 문서가 부른다고 적은 것은 모두 실행 블록에도 있다")
        return 0

    n = sum(len(v.get("gap", [])) + len(v.get("funcform", [])) for v in found.values())
    print(f"⚠ 선언–실행 간극 후보 {n}건 / 문서 {len(found)}개\n")
    home = os.path.expanduser("~")
    for f, r in found.items():
        print(f"  {f.replace(home, '~')}")
        for g in r.get("funcform", []):
            print(f"      ✗ {g}  ← **부르라면서 부르는 법이 없다**(함수 표기는 셸에 못 붙인다)")
        for g in r.get("gap", []):
            print(f"      · {g}")
    print("\n  ✗ 표시는 **거의 확실한 결함**이다 — 문서가 「호출하라」고 지시하면서")
    print("     그대로 돌릴 수 있는 명령을 주지 않은 것이다(2026-09-01 /pjt-check 실측).")
    print("  · 표시는 **후보이지 판정이 아니다** — 남에게 넘기는 것인지, 배경 설명인지,")
    print("     내가 불러야 하는데 빠진 것인지는 사람이 가른다.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
