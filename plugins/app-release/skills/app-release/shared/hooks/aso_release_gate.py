#!/usr/bin/env python3
"""스토어용 빌드·업로드·심사 제출 전에 ASO 검사를 강제한다 (PreToolUse · Bash · 차단).

왜: 검사(aso_check.py)는 있었지만 안 돌려도 아무것도 막지 않아 ExampleB 가 검사 없이 여러 판 나갔다
    (2026-12-26 사용자 지시 「완벽하게 적용되고 강제되어야 한다」 · 막는 지점 = 스토어용 빌드부터).
무엇: 명령이 스토어로 가는 것이면 그 저장소의 aso.json 으로 aso_check.py 를 돌려 0 이 아니면 막는다.
      aso.json 이 없거나 저장소를 못 찾아도 막는다(모름은 통과가 아니다).
못 보는 것: 브라우저에서 손으로 누르는 콘솔 제출 — /app-release 4·6단계가 맡는다.
자체 시험: python3 aso_release_gate.py --selftest
"""
import json
import os
import re
import shlex
import subprocess
import sys

CHECK = os.path.expanduser("~/.claude/scripts/app-release/aso_check.py")
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?.*?^\s*\1\s*$", re.S | re.M)
START = r"(?:^|[;&|({]\s*|\b(?:then|do|else)\s+)(?:\w+=\S*\s+|(?:sudo|nohup|time|exec|env|caffeinate)\s+)*"
STORE = re.compile(START + r"(?:\S*gradlew\S*\s[^;&|\n]*\bbundle\w*Release\b"
                   r"|xcodebuild\b[^;&|\n]*(?:\barchive\b|-exportArchive\b)"
                   r"|xcrun\s+altool\b[^;&|\n]*--upload"
                   r"|(?:bundle\s+exec\s+)?fastlane\b[^;&|\n]*\b(?:deliver|supply|pilot|upload_to_\w+)\b"
                   r"|flutter\s+build\s+(?:appbundle|ipa)\b)", re.M)
SUBMIT = re.compile(r"reviewSubmission\w*")  # App Store Connect API 로 심사 제출
WRITE = re.compile(r"\b(?:POST|PATCH)\b")
SCRIPT = re.compile(r"(?:^|[;&|]\s*|\s)(?:(?:bash|sh|zsh|python3?|node)\s+)?((?:[~.]?/|\w)[^\s;&|<>'\"]*\.(?:sh|py|mjs|js))\b")
SKIP = {"node_modules", ".git", "Pods", "build", ".next", ".venv", "temporary"}


def to_store(text):
    plain = re.sub(r"\\\n", " ", HEREDOC.sub("", text))
    return bool(STORE.search(plain) or (SUBMIT.search(text) and WRITE.search(text)))


def last_dir(cmd, cwd):
    for m in re.finditer(r"(?:^|[;&|(]\s*)cd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|)]+)", HEREDOC.sub("", cmd), re.M):
        try:
            to = os.path.expandvars(os.path.expanduser(shlex.split(m[1])[0]))
        except (ValueError, IndexError):
            continue
        new = os.path.normpath(os.path.join(cwd, to))
        cwd = new if os.path.isdir(new) else cwd
    return cwd


def find(cmd, cwd):
    """스토어로 가는 명령이면 그 폴더, 아니면 None. 스크립트 파일은 한 겹 열어 본다."""
    here = last_dir(cmd, cwd)
    if to_store(cmd):
        return here
    for m in SCRIPT.finditer(HEREDOC.sub("", cmd)):
        for base in (here, cwd):
            path = os.path.join(base, os.path.expanduser(m[1]))
            try:
                if os.path.getsize(path) < 300_000 and to_store(open(path, encoding="utf8", errors="ignore").read()):
                    return here
            except OSError:
                continue
    return None


def profile(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        if d[len(root):].count(os.sep) >= 4:
            dirs[:] = []
        if "aso.json" in files:
            return os.path.join(d, "aso.json")
    return None


def problem(folder):
    r = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    root = r.stdout.strip()
    if not root:
        return f"어느 앱인지 모르겠다({folder} 는 저장소가 아니다). 앱 폴더로 cd 한 뒤 다시 실행한다."
    path = profile(root)
    if not path:
        return f"{os.path.basename(root)} 에 aso.json(앱 프로필)이 없다. aso.md «앱 프로필»대로 만든다."
    c = subprocess.run([sys.executable, CHECK, path], capture_output=True, text=True)
    if c.returncode == 0:
        return None
    return f"{os.path.basename(root)} · 종료코드 {c.returncode}\n{(c.stdout + c.stderr).strip()[-1800:]}\n다시 재기: python3 {CHECK} {path}"


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        d = os.path.realpath(d)
        open(os.path.join(d, "up.sh"), "w").write("cd android\n./gradlew bundleRelease\n")
        open(os.path.join(d, "ok.sh"), "w").write("echo bundleRelease\n")
        hit = ["./gradlew bundleRelease assembleRelease", "cd android && ./gradlew :app:bundleRelease > log 2>&1",
               "JAVA_HOME=x ./gradlew bundleProdRelease", "xcodebuild archive -scheme A", "xcodebuild \\\n -scheme A \\\n archive",
               "xcodebuild -exportArchive -archivePath x", "xcrun altool --upload-app -f x", "fastlane supply",
               "flutter build appbundle", "bash up.sh", "./up.sh", "if true; then ./gradlew bundleRelease; fi",
               "python3 - <<'E'\nr('POST','reviewSubmissions',{})\nE"]
        miss = ["./gradlew assembleDebug", "./gradlew assembleRelease", "grep bundleRelease build.gradle", "bash ok.sh",
                "git commit -F - <<'E'\n./gradlew bundleRelease\nE", "xcodebuild -scheme A build", "ls x.xcarchive",
                "python3 - <<'E'\nr('GET','reviewSubmissions')\nE"]
        for c in hit:
            assert find(c, d), f"놓쳤다: {c}"
        for c in miss:
            assert not find(c, d), f"헛경보: {c}"
        assert "저장소가 아니다" in problem(d)
        subprocess.run(["git", "init", "-q", d], check=True)
        assert "없다" in problem(d)
        open(os.path.join(d, "aso.json"), "w").write("{}")
        assert "종료코드 3" in problem(d)
    print("자체 시험 통과")


def main():
    if "--selftest" in sys.argv:
        return selftest()
    try:
        data = json.load(sys.stdin)
        folder = find(str((data.get("tool_input") or {}).get("command") or ""), data.get("cwd") or os.getcwd())
    except ValueError:
        return 0
    why = problem(folder) if folder else None
    if why:
        print("BLOCK: 스토어 등록정보(ASO) 검사를 통과하지 못해 스토어용 빌드·제출을 막는다.\n" + why +
              "\n/app-release 2단계 «스토어 등록정보(ASO)»를 끝낸 뒤 같은 명령을 다시 실행한다. 다른 방법으로 돌아가지 않는다.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
