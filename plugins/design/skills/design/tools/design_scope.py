#!/usr/bin/env python3
# /design check 6단계 — 디자인 수정이 기능을 건드렸는가(점검 11-17 · 스킬 목적 1 「기능에 영향을 주지 않는다」).
# 바뀐 파일을 세 층으로 가른다: 화면(부품·스타일·배치) · 로직(서버·API·DB·계산) · 중립(시험·문서).
# 화면 파일 안이라도 데이터·동작을 바꾸는 줄(fetch·supabase·await·상태 갱신)이 바뀌었으면 «검토»로 올린다.
# 사용: design_scope.py [<git 범위>] [--repo 경로] [--config 설정.json]
#   범위 기본값 HEAD~1..HEAD · --staged 이면 스테이징된 변경
#   설정(없으면 <repo>/docs/design/design_scope.json, 그것도 없으면 기본값): {"logic": [glob…], "ui": [glob…], "neutral": [glob…]}
# 종료 0 화면·중립만 · 1 로직 층 파일이 섞였다 · 3 판단 못 한 파일·줄이 있다(모름 — 통과가 아니다) · 자체 시험: --selftest
import fnmatch, json, os, re, subprocess, sys

DEFAULT = {
    "logic": ["backend/*", "server/*", "api/*", "functions/*", "supabase/*", "migrations/*", "prisma/*",
              "*.sql", "*.service.ts", "*.controller.ts", "*.module.ts", "*/api/*", "*/services/*",
              "*/hooks/*", "*/store/*", "*/lib/*", "*/utils/*", "*/auth/*", "android/*", "ios/*", "firmware/*"],
    "ui": ["*.css", "*.scss", "*/components/*", "*/pages/*", "*/screens/*", "*/styles/*", "*/design/*", "*/i18n/*", "*.svg",
           "tailwind.config.*", "*/assets/*"],
    "neutral": ["*.md", "docs/*", "*.spec.ts", "*.test.ts", "*.spec.tsx", "*.test.tsx", "*/e2e/*", "*/__tests__/*",
                "*.snap", "*baseline*.txt", "*.txt", "*playwright.config.*", "*vitest.config.*", "*.xlsx", "*.json.example",
                "*eslint*.config.*", "*eslint-plugin-*"],  # 가드 설정 — 화면도 로직도 아니다(Web_Example 2026-11-21 「모름」)
}
# 화면 파일 안에서 «동작이 바뀌었을 수 있는» 줄
LOGIC_LINE = re.compile(r"\b(fetch|apiFetch|axios|supabase\.|useQuery|useMutation|await |localStorage|sessionStorage|"
                        r"set[A-Z]\w*\(|dispatch\(|navigate\(|router\.|onSubmit|\.post\(|\.put\(|\.delete\()")


def match(path, globs):
    return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path, "*/" + g) for g in globs)


def layer(path, cfg):
    # 중립을 먼저 본다 — `frontend/e2e/x.spec.ts` 가 `*/pages/*` 같은 화면 규칙에 먼저 걸리지 않게
    for name in ("neutral", "logic", "ui"):
        if match(path, cfg[name]):
            return name
    return "unknown"


def logic_lines(diff_text):
    """diff 의 +/- 줄 중 동작을 바꿀 수 있는 줄. 같은 줄이 지워지고 그대로 다시 들어온 것(옮김)은 뺀다."""
    plus, minus = [], []
    for ln in diff_text.splitlines():
        if ln.startswith(("+++", "---")):
            continue
        if ln.startswith("+"):
            plus.append(ln[1:].strip())
        elif ln.startswith("-"):
            minus.append(ln[1:].strip())
    moved = set(plus) & set(minus)
    return [l for l in plus + minus if l not in moved and LOGIC_LINE.search(l)]


def judge(files, cfg, diff_of):
    out = {"ui": [], "logic": [], "neutral": [], "unknown": [], "review": []}
    for f in files:
        k = layer(f, cfg)
        out[k].append(f)
        if k == "ui":
            hits = logic_lines(diff_of(f))
            if hits:
                out["review"].append((f, hits[:3]))
    code = 1 if out["logic"] else (3 if out["unknown"] or out["review"] else 0)
    return out, code


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", *args], capture_output=True, text=True).stdout


def load_cfg(repo, path):
    cfg = {k: list(v) for k, v in DEFAULT.items()}
    path = path or os.path.join(repo, "docs/design/design_scope.json")
    if os.path.exists(path):
        user = json.load(open(path, encoding="utf-8"))
        for k in cfg:
            if k in user:
                cfg[k] = user[k] + ([] if user.get("replace") else cfg[k])
    return cfg


def selftest():
    cfg = DEFAULT
    assert layer("backend/src/modules/a.service.ts", cfg) == "logic"
    assert layer("frontend/src/components/ui/Input.tsx", cfg) == "ui"
    assert layer("frontend/e2e/inside.spec.ts", cfg) == "neutral"
    assert layer("frontend/src/index.css", cfg) == "ui"
    assert layer("Makefile", cfg) == "unknown"
    assert layer("frontend/playwright.config.ts", cfg) == "neutral"
    assert layer("frontend/eslint.design.config.js", cfg) == "neutral"
    assert layer("app/src/screens/Status.tsx", cfg) == "ui"
    assert layer("frontend/src/hooks/useAlertFeed.ts", cfg) == "logic"
    assert layer("docs/reports/한글 이름.md", cfg) == "neutral"
    moved = "-  <Banner />\n+  <Banner />\n"
    assert logic_lines(moved) == []
    changed = "+  const r = await apiFetch('/x');\n"
    assert logic_lines(changed)
    _, c = judge(["frontend/src/index.css"], cfg, lambda f: "+ .a{}\n")
    assert c == 0
    _, c = judge(["backend/x.service.ts", "frontend/src/index.css"], cfg, lambda f: "")
    assert c == 1
    _, c = judge(["frontend/src/pages/A.tsx"], cfg, lambda f: changed)
    assert c == 3
    print("selftest ok")
    return 0


def main(a):
    if "--selftest" in a:
        return selftest()
    repo = a[a.index("--repo") + 1] if "--repo" in a else os.getcwd()
    cfgp = a[a.index("--config") + 1] if "--config" in a else None
    repo = git(repo, "rev-parse", "--show-toplevel").strip() or repo
    cfg = load_cfg(repo, cfgp)
    if "--staged" in a:
        rng, base = ["--cached"], ["--cached"]
    else:
        pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--repo", "--config"))]
        rng = [pos[0] if pos else "HEAD~1..HEAD"]
        base = rng
    files = [f for f in git(repo, "diff", "--name-only", *rng).splitlines() if f]
    if not files:
        print("[design_scope] 바뀐 파일 없음 — 잴 것이 없다(모름)")
        return 3
    out, code = judge(files, cfg, lambda f: git(repo, "diff", "-U0", *base, "--", f))
    print(f"[design_scope] 화면 {len(out['ui'])} · 로직 {len(out['logic'])} · 중립 {len(out['neutral'])} · 모름 {len(out['unknown'])}")
    for f in out["logic"]:
        print(f"  ✗ 로직 층: {f} — 디자인 커밋과 나눠 커밋하고 사유를 적는다")
    for f in out["unknown"]:
        print(f"  ? 층을 모름: {f} — docs/design/design_scope.json 에 층을 적는다")
    for f, hits in out["review"]:
        print(f"  ? 동작이 바뀌었을 수 있는 줄: {f} — {' | '.join(h[:60] for h in hits)}")
    print({0: "  → 통과", 1: "  → 실패(로직 섞임)", 3: "  → 모름(사람이 확인)"}[code])
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
