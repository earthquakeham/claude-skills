#!/usr/bin/env python3
"""운영 웹 배포와 스토어용 빌드 전에 SEO·AEO 검사를 강제한다 (PreToolUse · Bash · 차단).

왜: ASO 만 강제되고 웹 검색·AI 답변 준비는 ExampleB 에만 있었다 (2026-12-26 사용자 지시 「SEO·AEO 검사도 만들어서 강제」).
무엇: 저장소의 seo.json 마다 seo_check.py 를 돌려 0 이 아니면 막는다.
      웹 설정 파일이 있는데 seo.json 이 없어도 막는다(모름은 통과가 아니다). 웹이 없는 저장소는 지나간다.
운영 배포로 보는 것: 운영 갈래(seo.json 의 branches · 기본 main·master) 푸시 · gh pr merge · vercel --prod
      · firebase/wrangler/netlify 배포 · npm run deploy
못 보는 것: 사용자가 터미널·브라우저에서 직접 하는 배포, MCP 도구로 하는 배포, 커밋 안 된 고침(작업 폴더를 읽는다).
자체 시험: python3 seo_release_gate.py --selftest
"""
import json
import os
import re
import shlex
import subprocess
import sys

from aso_release_gate import HEREDOC, SKIP, START, last_dir, to_store

CHECK = os.path.expanduser("~/.claude/scripts/app-release/seo_check.py")
RUNNER = r"(?:(?:npx|bunx)\s+(?:-\S+\s+)*|pnpm\s+(?:dlx|exec)\s+)?"
PUSH = re.compile(START + r"git((?:\s+-[cC]\s+\S+)*)\s+push\b([^;&|\n]*)", re.M)
DEPLOY = re.compile(START + r"(?:" + RUNNER + r"(?:vercel\b[^;&|\n]*(?:--prod\b|\bpromote\b)"
                    r"|firebase(?:-tools)?(?:@\S+)?\s+deploy\b(?![^;&|\n]*--only\s+(?![^\s;&|]*hosting))"
                    r"|wrangler\s+(?:pages\s+)?deploy\b|netlify\s+deploy\b[^;&|\n]*--prod\b)"
                    r"|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?deploy(?::(?:hosting|prod|production|web))?(?![\w:-])"
                    r"|gh\s+pr\s+merge\b)", re.M)
# 실행하는 스크립트만 연다 — cat·grep 으로 읽는 파일까지 열면 헛경보가 난다.
SCRIPT = re.compile(START + r"(?:(?:bash|sh|zsh|python3?|node)\s+(?:-\S+\s+)*)?"
                    r"((?:[~.]{0,2}/|\w)[^\s;&|<>'\"]*\.(?:sh|py|mjs|js))\b", re.M)
WEB = re.compile(r"(?:^|/)(?:(?:next|nuxt|astro|vite|svelte|gatsby)[.-]config\.\w+|wrangler\.(?:toml|jsonc?)|vercel\.json)$")


def git(folder, *args):
    return subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True).stdout.strip()


def pushed(folder, rest):
    """이 푸시가 닿는 원격 갈래 이름들. '*' 은 전부."""
    try:
        args = shlex.split(re.sub(r"\d*>(?:&?\s*[^\s>]+)?", " ", rest))
    except ValueError:
        return {"*"}
    if {"--dry-run", "-n", "--delete", "-d"} & set(args):
        return set()
    if {"--all", "--mirror"} & set(args):
        return {"*"}
    names, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in ("-o", "--push-option"):
            skip = True
        elif not a.startswith("-"):
            names.append(a)
    if "--tags" in args and len(names) < 2:
        return set()
    here = git(folder, "symbolic-ref", "--short", "HEAD")
    if len(names) < 2:
        up = git(folder, "rev-parse", "--abbrev-ref", "@{push}")
        return {up.split("/", 1)[1] if "/" in up else here}
    to = {r.lstrip("+").split(":")[-1].removeprefix("refs/heads/") for r in names[1:]}
    return {here if t in ("HEAD", "@") else t for t in to}


def targets(cmd, cwd, deep=True):
    """[(폴더, 갈래들)] — 갈래가 None 이면 갈래와 상관없는 배포다."""
    text = re.sub(r"\\\n", " ", HEREDOC.sub("", cmd))
    out = []
    for m in PUSH.finditer(text):
        folder = last_dir(text[:m.start()] + "\n", cwd)
        for c in re.findall(r"-C\s+(\S+)", m[1]):
            folder = os.path.join(folder, os.path.expanduser(c.strip("'\"")))
        out.append((folder, pushed(folder, m[2])))
    out += [(last_dir(text[:m.start()] + "\n", cwd), None) for m in DEPLOY.finditer(text)]
    if to_store(cmd):
        out.append((last_dir(cmd, cwd), None))
    for m in SCRIPT.finditer(text) if deep else ():
        folder = last_dir(text[:m.start()] + "\n", cwd)
        path = os.path.join(folder, os.path.expanduser(m[1]))
        try:
            if os.path.getsize(path) < 300_000:
                out += targets(open(path, encoding="utf8", errors="ignore").read(), folder, False)
        except OSError:
            continue
    return out


def profiles(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [] if d[len(root):].count(os.sep) >= 4 else [x for x in dirs if x not in SKIP]
        if "seo.json" in files:
            yield os.path.join(d, "seo.json")


def problem(folder, branches):
    root = git(folder, "rev-parse", "--show-toplevel")
    if not root:
        return None
    name, found = os.path.basename(root), list(profiles(root))

    def hits(live):
        return branches is None or "*" in branches or bool(branches & set(live))

    if not found:
        if hits(("main", "master")) and any(WEB.search(f) for f in git(root, "ls-files").splitlines()):
            return (f"{name} 는 웹이 있는데 seo.json(웹 프로필)이 없다. seo.md «웹 프로필»대로 만든다. "
                    '검색에 올리지 않는 웹이면 {"internal": "까닭"} 만 적는다.')
        return None
    for path in found:
        try:
            live = json.load(open(path, encoding="utf8")).get("branches", ["main", "master"])
        except (ValueError, AttributeError):
            live = ["main", "master"]
        if not hits(live):
            continue
        c = subprocess.run([sys.executable, CHECK, path], capture_output=True, text=True)
        if c.returncode:
            return f"{name} · 종료코드 {c.returncode}\n{(c.stdout + c.stderr).strip()[-1800:]}\n다시 재기: python3 {CHECK} {path}"
    return None


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        d = os.path.realpath(d)

        def run(*a):
            subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)

        def block(cmd):
            return next((w for t in targets(cmd, d) if (w := problem(*t))), None)

        def profile(text):
            with open(os.path.join(d, "seo.json"), "w", encoding="utf8") as f:
                f.write(text)

        run("init", "-q", "-b", "main")
        with open(os.path.join(d, "up.sh"), "w") as f:
            f.write("npm run build\nvercel deploy --prod\n")
        assert block("git push") is None, "웹이 없는 저장소를 막았다"
        open(os.path.join(d, "next.config.ts"), "w").close()
        run("add", "-A")
        hit = ["git push", "git push origin main", "git push > log 2>&1; echo $?", "git push origin 2>&1 | tail -3",
               "git add . && git push origin HEAD", f"cd / && git -C {d} push", f"cd {d} && git push; cd /", "git push origin vps:main",
               "git push origin +refs/heads/main", "git push --all", "git push -u origin main", "vercel --prod",
               "npx vercel deploy --prod", "npm run deploy", "pnpm deploy:hosting", "firebase deploy",
               "npx --yes firebase-tools deploy --only hosting", "bash up.sh", "./up.sh", "gh pr merge 3",
               "wrangler pages deploy out", "./gradlew bundleRelease"]
        miss = ["git push origin vps", "git push --dry-run", "git push origin --delete main", "git push --tags", "git status",
                "vercel deploy", "npm run deploy:rules", "firebase deploy --only firestore,storage", "cat up.sh",
                "grep -n 'git push' up.sh", "vercel ls", "git commit -F - <<'E'\ngit push origin main\nE", "./gradlew assembleDebug"]
        for c in hit:
            assert "seo.json" in (block(c) or ""), f"놓쳤다: {c}"
        for c in miss:
            assert block(c) is None, f"헛경보: {c}"
        profile('{"branches": ["vps"]}')
        assert block("git push origin main") is None and "종료코드 3" in block("git push origin vps")
        profile('{"branches": []}')
        assert block("git push origin main") is None and "종료코드 3" in block("npm run deploy")
        profile('{"internal": "사내용"}')
        assert block("git push origin main") is None
        profile("{")
        assert "종료코드 3" in block("git push")
    print("자체 시험 통과")


def main():
    if "--selftest" in sys.argv:
        return selftest()
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    for folder, branches in targets(cmd, data.get("cwd") or os.getcwd()):
        why = problem(folder, branches)
        if why:
            print("BLOCK: 웹 검색(SEO)·AI 답변(AEO) 검사를 통과하지 못해 운영 배포를 막는다.\n" + why +
                  "\n고친 뒤 같은 명령을 다시 실행한다. 일부러 어기는 항목은 seo.json 의 allow 에 까닭을 적는다. "
                  "다른 방법으로 돌아가지 않는다.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
