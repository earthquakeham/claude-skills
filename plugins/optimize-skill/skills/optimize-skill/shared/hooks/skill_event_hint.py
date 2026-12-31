#!/usr/bin/env python3
"""사건에 맞춰 스킬을 알린다 (PostToolUse · Bash|Edit|Write|MultiEdit · 비차단).

왜: 스킬 설명은 «사용자의 말»에만 반응한다. 아래 네 일은 말이 아니라 사건이라 설명만으로는 놓친다.
  - 출시 빌드 명령(bundleRelease·assembleRelease·xcodebuild archive) → /app-release (버전·출시 노트·이력 절차)
  - DB 마이그레이션 파일을 만들거나 고침 → /pjt-check (스키마 문서와 실물 어긋남)
  - 앱 권한을 새로 넣음(AndroidManifest uses-permission · Info.plist *UsageDescription) → /legal-kit (법 항목)
  - 검사 배선을 고침(커밋·푸시 훅 · CI 워크플로 · 배포 설정 · package.json 의 검사·빌드 스크립트) → /optimize-inspection (검사가 조용히 빠졌는가)
무엇: 해당하면 additionalContext 로 «/X 를 써라»를 붙인다. 같은 세션·같은 종류는 한 번만(state/skill_event_<sid>.json).
      /app-release 가 이미 이 세션에서 불렸으면 출시 알림은 내지 않는다(그 절차 안의 빌드다).
자체 시험: python3 skill_event_hint.py --selftest
"""
import json
import os
import re
import sys

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?.*?^\s*\1\s*$", re.S | re.M)
RELEASE = re.compile(r"(?:^|[;&|]\s*)\S*(?:gradlew\S*\s+[^;&|\n]*\b(?:bundle|assemble)\w*Release\b|xcodebuild\b[^;&|\n]*\barchive\b)", re.M)
MIGRATION = re.compile(r"(?:^|/)(?:supabase/)?migrations/[^/]+\.sql$")
PERMISSION = re.compile(r"<uses-permission\b|<key>NS\w+UsageDescription</key>")
# 검사가 «어디서 도는가»를 정하는 파일. .husky/_ 는 husky 껍데기라 뺀다
WIRING = re.compile(r"(?:^|/)(?:\.husky/[a-z-]+|\.github/workflows/[^/]+\.ya?ml|\.gitlab-ci\.yml|vercel\.(?:json|ts)|netlify\.toml|lefthook\.yml|\.pre-commit-config\.yaml)$")
CHECK_SCRIPT = re.compile(r'"(?:pre|post)?(?:build|lint|typecheck|test|check|guard|verify)[\w:.-]*"\s*:')

HINTS = {
    "release": "출시 빌드 명령이 돌았다. 출시라면 /app-release 절차(버전 올리기·출시 노트·이력·연혁)로 이어가라. 두 OS 앱이면 같은 커밋·같은 버전으로 함께 낸다.",
    "migration": "DB 마이그레이션 파일을 만들거나 고쳤다. 작업 덩어리가 끝나면 /pjt-check 로 스키마 문서(MANUAL 스키마 시트·SCHEMA.sql)와 실물이 맞는지 확인하라.",
    "inspection": "검사 배선(훅·CI·배포 설정·검사 스크립트)을 고쳤다. 작업 덩어리가 끝나면 /optimize-inspection 로 확인하라: 검사 장부(docs/reports/inspection-ledger.yaml)가 있으면 재점검, 없으면 `inspection.py find` 로 «부르는 곳 없는 검사»가 생기지 않았는지 본다. 프로젝트의 자동화 배치표도 같은 커밋에서 맞춘다.",
    "permission": "앱 권한(위치·카메라·연락처 등)을 새로 넣었다. /legal-kit 로 이 권한에 걸리는 법 항목(동의·고지·처리방침)이 장부에 있는지 확인하라.",
}


def kind_of(data: dict) -> str | None:
    tool, ti = data.get("tool_name"), data.get("tool_input") or {}
    if tool == "Bash":
        resp = data.get("tool_response") or {}
        if isinstance(resp, dict) and resp.get("exit_code") not in (None, 0):
            return None
        return "release" if RELEASE.search(HEREDOC.sub("", str(ti.get("command") or ""))) else None
    if tool in ("Edit", "Write", "MultiEdit"):
        path = str(ti.get("file_path") or "")
        if MIGRATION.search(path):
            return "migration"
        text = str(ti.get("content") or "") + str(ti.get("old_string") or "") + str(ti.get("new_string") or "") + "".join(
            str(e.get("old_string") or "") + str(e.get("new_string") or "") for e in ti.get("edits") or [])
        if WIRING.search(path) or (path.endswith("/package.json") and tool != "Write" and CHECK_SCRIPT.search(text)):
            return "inspection"
        if path.endswith(("AndroidManifest.xml", "Info.plist")):
            new = str(ti.get("content") or ti.get("new_string") or "") + "".join(
                str(e.get("new_string") or "") for e in ti.get("edits") or [])
            old = str(ti.get("old_string") or "") + "".join(str(e.get("old_string") or "") for e in ti.get("edits") or [])
            if len(PERMISSION.findall(new)) > len(PERMISSION.findall(old)):  # 새로 늘었을 때만
                return "permission"
    return None


def seen(sid: str, kind: str, transcript: str) -> bool:
    """이번 세션에 이미 알렸는가(또는 출시라면 /app-release 가 이미 불렸는가). 아니면 기록하고 False."""
    if kind == "release" and transcript:
        try:
            # 스킬 목록 안내문에도 이름이 실리므로, «불렀다»는 자리만 본다
            if re.search(r'"skill":\s*"app-release"|<command-name>/app-release</command-name>',
                         open(transcript, encoding="utf8", errors="ignore").read()):
                return True
        except OSError:
            pass
    path = os.path.join(STATE, f"skill_event_{re.sub(r'[^A-Za-z0-9_-]', '', sid) or 'global'}.json")
    try:
        done = set(json.load(open(path)))
    except (OSError, ValueError):
        done = set()
    if kind in done:
        return True
    try:
        os.makedirs(STATE, exist_ok=True)
        json.dump(sorted(done | {kind}), open(path, "w"))
    except OSError:
        pass
    return False


def selftest() -> int:
    b = lambda c, rc=0: {"tool_name": "Bash", "tool_input": {"command": c}, "tool_response": {"exit_code": rc}}
    assert kind_of(b("cd android && ./gradlew :app:bundleRelease")) == "release"
    assert kind_of(b("xcodebuild -scheme App -configuration Release archive -archivePath x")) == "release"
    assert kind_of(b("./gradlew assembleDebug")) is None
    assert kind_of(b("./gradlew bundleRelease", rc=1)) is None
    assert kind_of(b("python3 - <<'X'\n./gradlew bundleRelease\nX")) is None
    assert kind_of(b("grep bundleRelease build.gradle")) is None
    w = lambda p, **k: {"tool_name": "Write", "tool_input": {"file_path": p, **k}}
    assert kind_of(w("/p/supabase/migrations/20261205_add_table.sql", content="create table x();")) == "migration"
    assert kind_of(w("/p/docs/migrations.md", content="x")) is None
    e = lambda p, o, n: {"tool_name": "Edit", "tool_input": {"file_path": p, "old_string": o, "new_string": n}}
    perm = '<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION"/>'
    assert kind_of(e("/p/app/src/main/AndroidManifest.xml", "<application>", perm + "\n<application>")) == "permission"
    assert kind_of(e("/p/app/src/main/AndroidManifest.xml", perm, perm.replace("FINE", "COARSE"))) is None
    assert kind_of(e("/p/ios/App/Info.plist", "<dict>", "<dict><key>NSCameraUsageDescription</key>")) == "permission"
    assert kind_of(w("/p/.husky/pre-push", content="pnpm lint")) == "inspection"
    assert kind_of(w("/p/.husky/_/pre-push", content="x")) is None
    assert kind_of(w("/p/.github/workflows/ci.yml", content="on: push")) == "inspection"
    assert kind_of(e("/p/vercel.json", "a", "b")) == "inspection"
    assert kind_of(e("/p/package.json", '"build": "next build"', '"build": "pnpm guard && next build"')) == "inspection"
    assert kind_of(e("/p/package.json", '"react": "19.0.0"', '"react": "19.1.0"')) is None
    assert kind_of(w("/p/package.json", content='{"scripts":{"build":"x"}}')) is None, "새 프로젝트의 첫 package.json 은 알리지 않는다"
    assert kind_of(w("/p/docs/vercel.json.md", content="x")) is None
    import tempfile
    global STATE
    STATE = tempfile.mkdtemp()
    assert not seen("s1", "migration", "") and seen("s1", "migration", "") and not seen("s2", "migration", "")
    t = os.path.join(STATE, "t.jsonl"); open(t, "w").write('{"skill":"app-release"}')
    assert seen("s3", "release", t)
    open(t, "w").write('{"text":"- app-release: 앱 배포 절차"}')
    assert not seen("s4", "release", t), "스킬 목록 안내문만 있으면 알려야 한다"
    print("selftest 통과")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    k = kind_of(data)
    if k and not seen(str(data.get("session_id") or ""), k, str(data.get("transcript_path") or "")):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": HINTS[k]}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
