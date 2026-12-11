#!/usr/bin/env python3
"""보유 스킬 현황과 기계로 볼 수 있는 문제를 뽑는다 (/optimize-skill 의 공용 도구).

출처 네 곳을 읽는다
  own       직접 만든 스킬·명령 폴더 — 환경 변수 OWN_SKILLS_DIR → ~/.config/claude-skills/optimize-skill.json 의 own
            → <설정 저장소>/skills(있으면). <분류>/<이름>/ 두 단이나 <이름>/ 한 단
            이 폴더가 없으면 ~/.claude/skills 의 링크 아닌 폴더를 local(직접 만든 것 또는 받은 것)로 적는다
  external  ~/.claude/skills/<이름>/ (링크 아님)    npx skills 등으로 받은 남의 스킬
  synced    ~/.claude/skills/synced/*/<이름>/       claude.ai 동기화(앱 관리)
  plugin    ~/.claude/plugins (설치 기록·동기화)     플러그인 묶음(앱 관리)
켜짐/꺼짐은 settings.json 의 skillOverrides·enabledPlugins 로 판정한다.

사용
  python3 inventory.py            # 문제만
  python3 inventory.py --list     # 전체 표(이름·출처·분류·켜짐·위치·설명)
  python3 inventory.py --json
  python3 inventory.py --selftest

종료코드: 0 문제 없음 · 1 문제 있음 · 2 모름(읽지 못한 출처가 있고 문제는 없음)
문제(P*)는 고칠 대상, 참고(I*)는 판단 재료다. 참고는 종료코드에 넣지 않는다.
  P1 켜진 플러그인 둘 이상이 같은 묶음(같은 판·같은 스킬 목록)
  P2 같은 이름의 스킬이 둘 이상 켜져 있음(호출 충돌 위험)
  P3 skillOverrides 에 없는 스킬 이름(낡은 설정)
  P4 설명(description) 없음
  P5 dotfiles 등록 어긋남(dot.py check 종료코드 1 — 그 도구가 있을 때만)
  P7 직접 만든 스킬의 머리말(---) 이 YAML 로 읽히지 않음(예: 설명 안의 «: »)
  P6 옛 이름 안내의 지울 날짜가 지남(decisions.md 의 '안내 지움: YYYY-MM-DD')
  P8 최근 대화에 직접 만든 스킬이 설명 없이 이름만 실림(목록 글자 한도 초과 — 덜 쓴 것부터 빠진다)
  I1 디스크에만 있는 중복 묶음(꺼져 있음) · I2 꺼 둔 직접 만든 스킬 · I3 설정을 고친 뒤 새 대화 기록이 없어 P8 을 못 봄
"""
from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict


def desc_of(path: str) -> str:
    try:
        t = open(path, encoding="utf8").read(6000)
    except OSError:
        return ""
    m = re.search(r"^description:\s*(.+?)(?=\n[A-Za-z_-]+:|\n---)", t, re.S | re.M)
    return re.sub(r"\s+", " ", m.group(1)).strip().strip("\"'|>").strip() if m else ""


def frontmatter_error(d: str) -> str | None:
    """직접 만든 스킬 폴더의 SKILL.md/command.md 머리말이 YAML 로 읽히는가 — 오류 문구, 정상·검사 불가면 None.
    Claude Code 는 너그럽게 읽어도 다른 도구(Antigravity·검사기)는 같은 줄에서 깨진다."""
    try:
        import yaml
    except ImportError:
        return None  # shortcut: PyYAML 이 없으면 검사하지 않는다(모름) — 필요하면 pip install pyyaml
    for n in ("SKILL.md", "command.md"):
        f = os.path.join(d, n)
        if not os.path.isfile(f):
            continue
        t = open(f, encoding="utf8").read()
        if not t.startswith("---"):
            return None
        try:
            yaml.safe_load(t.split("---", 2)[1])
        except yaml.YAMLError as e:
            return str(e).splitlines()[0]
        return None
    return None


def plugin_skill_files(home: str, key: str, ip: str) -> list[str]:
    """플러그인이 실제로 내놓는 스킬. 마켓 항목의 skills 목록 > plugin.json 의 skills > skills/* 순.
    한 저장소에서 여러 플러그인이 나오면(anthropic-agent-skills) 폴더에는 전부 있어도 내놓는 것은 일부다."""
    name, _, mkt = key.partition("@")
    for mf in (f"{ip}/.claude-plugin/marketplace.json", f"{home}/.claude/plugins/marketplaces/{mkt}/.claude-plugin/marketplace.json"):
        try:
            entry = next((e for e in json.load(open(mf, encoding="utf8")).get("plugins", []) if e.get("name") == name), None)
        except (OSError, ValueError):
            continue
        if entry and isinstance(entry.get("skills"), list):
            return sorted(f for s in entry["skills"] if os.path.exists(f := os.path.normpath(f"{ip}/{s}/SKILL.md")))
        break
    try:
        sk = json.load(open(f"{ip}/.claude-plugin/plugin.json", encoding="utf8")).get("skills")
    except (OSError, ValueError):
        sk = None
    dirs = [sk] if isinstance(sk, str) else (sk if isinstance(sk, list) else ["./skills"])
    out = []
    for d in dirs:
        out += glob.glob(os.path.normpath(f"{ip}/{d}") + "/*/SKILL.md")
    return sorted(out)


def collect(home: str) -> tuple[list[dict], list[str], dict]:
    """(스킬 목록, 읽지 못한 출처, settings)"""
    rows, unread = [], []
    try:
        settings = json.load(open(f"{home}/.claude/settings.json", encoding="utf8"))
    except (OSError, ValueError):
        settings, _ = {}, unread.append("settings.json")
    off = {k for k, v in settings.get("skillOverrides", {}).items() if v == "off"}
    enabled_plugins = settings.get("enabledPlugins", {})

    own = own_root(home)
    for d in own_dirs(own):
        cat, name = d.rstrip("/").split("/")[-2:] if os.path.dirname(d.rstrip("/")) != own.rstrip("/") else ("-", os.path.basename(d.rstrip("/")))
        f = next((d + x for x in ("SKILL.md", "command.md", "workflow.md") if os.path.exists(d + x)), None)
        rows.append({"name": name, "source": "own", "group": cat,
                     "kind": "스킬" if os.path.exists(d + "SKILL.md") else "명령",
                     "on": name not in off, "path": d, "desc": desc_of(f) if f else ""})

    sk = f"{home}/.claude/skills"
    for d in sorted(glob.glob(f"{sk}/*/")):
        name = os.path.basename(d.rstrip("/"))
        if name in ("synced", ".trash") or os.path.islink(d.rstrip("/")):
            continue
        rows.append({"name": name, "source": "external" if own else "local", "group": "-", "kind": "스킬",
                     "on": name not in off, "path": d, "desc": desc_of(d + "SKILL.md")})
    for f in sorted(glob.glob(f"{sk}/synced/*/*/SKILL.md")):
        name = os.path.basename(os.path.dirname(f))
        rows.append({"name": name, "source": "synced", "group": "claude.ai", "kind": "스킬",
                     "on": name not in off, "path": os.path.dirname(f), "desc": desc_of(f)})

    try:
        inst = json.load(open(f"{home}/.claude/plugins/installed_plugins.json", encoding="utf8"))["plugins"]
    except (OSError, ValueError, KeyError):
        inst, _ = {}, unread.append("installed_plugins.json")
    for key, v in inst.items():
        v = v[0] if isinstance(v, list) else v
        ip = v.get("installPath", "")
        on = enabled_plugins.get(key, True)
        for f in plugin_skill_files(home, key, ip):
            name = os.path.basename(os.path.dirname(f))
            rows.append({"name": name, "source": "plugin", "group": key, "kind": "스킬",
                         "on": on and name not in off, "path": os.path.dirname(f), "desc": desc_of(f),
                         "version": v.get("version", "")})
    for pd in sorted(glob.glob(f"{home}/.claude/plugins/synced/*/*/")):
        pname = os.path.basename(pd.rstrip("/")).split("~")[0]  # 폴더는 'engineering~g2', 설정 키는 'engineering@synced'
        on = enabled_plugins.get(f"{pname}@synced", True)
        for f in sorted(glob.glob(f"{pd}skills/*/SKILL.md")):
            name = os.path.basename(os.path.dirname(f))
            rows.append({"name": name, "source": "plugin", "group": f"{pname}@synced", "kind": "스킬",
                         "on": on and name not in off, "path": os.path.dirname(f), "desc": desc_of(f)})
    return rows, unread, settings


def expired_redirects(ledger: str, today: str) -> list[tuple[str, str]]:
    """decisions.md 줄 중 '안내 지움: 날짜' 가 오늘보다 앞선 것 — (줄 머리, 날짜)."""
    try:
        text = open(ledger, encoding="utf8").read()
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        m = re.search(r"안내 지움:\s*(\d{4}-\d{2}-\d{2})", line)
        if m and m.group(1) < today:
            out.append((line.strip("| ")[:60], m.group(1)))
    return out


def bare_names(home: str) -> set[str] | None:
    """설정을 고친 뒤 가장 최근 대화의 스킬 목록에서 설명이 빠진 이름. 그런 대화가 없으면 None(모름)."""
    try:
        since = os.path.getmtime(f"{home}/.claude/settings.json")
    except OSError:
        return None
    best = None
    for f in glob.glob(f"{home}/.claude/projects/*/*.jsonl"):
        if os.path.getmtime(f) < since:
            continue
        for line in open(f, encoding="utf8", errors="ignore"):
            if '"skill_listing"' not in line:
                continue
            try:
                j = json.loads(line)
                at = datetime.datetime.fromisoformat(j["timestamp"].replace("Z", "+00:00")).timestamp()
                a = j["attachment"]
                if a["type"] != "skill_listing" or at < since or (best and at < best[0]):
                    continue
                best = (at, {x[2:].strip() for x in a["content"].splitlines() if x.startswith("- ") and ": " not in x})
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    return best[1] if best else None


def problems(rows: list[dict], settings: dict, dot_check: int | None, expired: list | None = None,
             bare: set | None = frozenset()) -> list[dict]:
    out = []
    # P8 목록 글자 한도를 넘겨 설명이 빠짐
    lost = sorted({r["name"] for r in rows if r["source"] == "own" and r["on"]} & set(bare or ()))
    if bare is None:
        out.append({"code": "I3", "what": "설정을 고친 뒤 시작한 대화가 없어 설명이 빠졌는지 모름", "fix": "새 대화를 하나 연 뒤 다시 돌린다"})
    elif lost:
        out.append({"code": "P8", "what": f"직접 만든 스킬 {len(lost)}개가 설명 없이 이름만 실림: {', '.join(lost)}",
                    "fix": "안 쓰는 플러그인을 끄거나 settings.json 의 skillListingBudgetFraction 을 올린다"})
    for head, day in expired or []:
        out.append({"code": "P6", "what": f"옛 이름 안내의 지울 날짜({day})가 지남: {head}",
                    "fix": "안내 명령 폴더를 지운다(승인 후) · 장부 줄에 '지움 완료'"})
    # P1/I1 같은 묶음 — 플러그인별 (판, 스킬 이름 집합)이 같으면 같은 묶음
    bundles = defaultdict(lambda: {"skills": set(), "on": False, "version": ""})
    for r in rows:
        if r["source"] == "plugin":
            b = bundles[r["group"]]
            b["skills"].add(r["name"]); b["version"] = r.get("version", ""); b["on"] |= r["on"]
    same = defaultdict(list)
    for g, b in bundles.items():
        if len(b["skills"]) > 1:
            same[(b["version"], frozenset(b["skills"]))].append(g)
    for groups in same.values():
        if len(groups) > 1:
            on = [g for g in groups if bundles[g]["on"]]
            code = "P1" if len(on) > 1 else "I1"
            out.append({"code": code, "what": f"같은 묶음이 {len(groups)}번 설치: {', '.join(sorted(groups))}"
                        + (f" (켜짐: {', '.join(on) or '없음'})"), "fix": "하나만 남기고 제거(/plugin 에서)"})
    # P2 같은 이름이 둘 이상 켜짐
    by = defaultdict(list)
    for r in rows:
        if r["on"]:
            by[r["name"]].append(f'{r["source"]}:{r["group"]}')
    for n, where in sorted(by.items()):
        if len(where) > 1:
            out.append({"code": "P2", "what": f"'{n}' 이 {len(where)}곳에서 켜짐: {', '.join(where)}",
                        "fix": "한 곳만 켜 둔다(나머지는 끄거나 제거)"})
    # P3 낡은 skillOverrides
    names = {r["name"] for r in rows}
    for k in sorted(settings.get("skillOverrides", {})):
        if k not in names:
            out.append({"code": "P3", "what": f"skillOverrides 의 '{k}' 에 해당하는 스킬이 없음",
                        "fix": "settings.json 에서 그 줄을 지운다"})
    # P4 설명 없음
    for r in rows:
        if r["on"] and not r["desc"]:
            out.append({"code": "P4", "what": f"'{r['name']}'({r['source']}) 설명 없음", "fix": "description 을 적는다"})
    # P7 머리말 YAML 오류(직접 만든 것만 — 남의 원본은 고치지 않는다)
    for r in rows:
        if r["source"] == "own" and (err := frontmatter_error(r["path"])):
            out.append({"code": "P7", "what": f"'{r['name']}' 머리말이 YAML 로 읽히지 않음: {err}",
                        "fix": "설명 안의 «: »를 다른 말로 바꾸거나 설명 전체를 따옴표로 감싼다"})
    # P5 dotfiles 등록
    if dot_check == 1:
        out.append({"code": "P5", "what": "dot.py check(있으면)가 어긋남을 보고", "fix": "python3 <설정 저장소>/dot.py check 의 안내대로"})
    # I2 꺼 둔 직접 만든 스킬
    for r in rows:
        if r["source"] == "own" and not r["on"]:
            out.append({"code": "I2", "what": f"직접 만든 '{r['name']}' 이 꺼져 있음", "fix": "쓰지 않으면 통합·삭제 후보"})
    return out


def own_root(home: str) -> str | None:
    """직접 만든 스킬 폴더 — 환경 변수 → 설정 파일 → <설정 저장소>/skills(있으면) → 없음."""
    env = os.environ.get("OWN_SKILLS_DIR")
    if env:
        return os.path.expanduser(env)
    try:
        return os.path.expanduser(json.load(open(f"{home}/.config/claude-skills/optimize-skill.json", encoding="utf8"))["own"])
    except (OSError, ValueError, KeyError):
        pass
    d = f"{home}/dotfiles/skills"
    return d if os.path.isdir(d) else None


def own_dirs(root: str | None) -> list[str]:
    """스킬 폴더 목록 — 한 단(<이름>/SKILL.md)과 두 단(<분류>/<이름>/) 둘 다."""
    if not root or not os.path.isdir(root):
        return []
    out = []
    for d in sorted(glob.glob(os.path.join(root, "*/"))):
        if any(os.path.exists(d + x) for x in ("SKILL.md", "command.md")):
            out.append(d)
        else:
            out += sorted(glob.glob(d + "*/"))
    return out


def run_dot_check(home: str) -> int | None:
    p = f"{home}/dotfiles/dot.py"
    if not os.path.exists(p):
        return None
    return subprocess.run([sys.executable, p, "check"], capture_output=True).returncode


def selftest() -> int:
    with tempfile.TemporaryDirectory() as h:
        w0 = lambda p, t: (os.makedirs(os.path.dirname(p), exist_ok=True), open(p, "w").write(t))
        w0(f"{h}/my/one/SKILL.md", "---\nname: one\ndescription: 하나\n---\n")
        w0(f"{h}/.config/claude-skills/optimize-skill.json", json.dumps({"own": f"{h}/my"}))
        assert [r["name"] for r in collect(h)[0] if r["source"] == "own"] == ["one"]
        os.remove(f"{h}/.config/claude-skills/optimize-skill.json")
        def w(path, text):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w", encoding="utf8").write(text)
        w(f"{h}/dotfiles/skills/meta/a/SKILL.md", "---\nname: a\ndescription: 가\n---\n")
        w(f"{h}/dotfiles/skills/meta/b/command.md", "---\ndescription: 나\n---\n")
        for p in ("x", "y", "z"):
            for s in ("docx", "pdf"):
                w(f"{h}/cache/{p}/skills/{s}/SKILL.md", f"---\nname: {s}\ndescription: {s}\n---\n")
        w(f"{h}/.claude/plugins/synced/u/eng~g2/skills/std/SKILL.md", "---\nname: std\ndescription: s\n---\n")
        w(f"{h}/.claude/skills/synced/u/docx/SKILL.md", "---\nname: docx\ndescription: d\n---\n")
        w(f"{h}/.claude/plugins/installed_plugins.json", json.dumps({"plugins": {
            p: [{"installPath": f"{h}/cache/{p}", "version": "1"}] for p in ("x", "y", "z")}}))
        w(f"{h}/.claude/settings.json", json.dumps({"skillOverrides": {"b": "off", "gone": "off"},
                                                     "enabledPlugins": {"x": True, "y": False, "z": False, "eng@synced": False}}))
        w(f"{h}/cache/m1/.claude-plugin/marketplace.json", json.dumps({"plugins": [
            {"name": "d", "skills": ["./skills/docx"]}, {"name": "e", "skills": ["./skills/art"]}]}))
        for s in ("docx", "art"):
            w(f"{h}/cache/m1/skills/{s}/SKILL.md", f"---\nname: {s}\ndescription: {s}\n---\n")
        assert [os.path.basename(os.path.dirname(f)) for f in plugin_skill_files(h, "d@m", f"{h}/cache/m1")] == ["docx"]
        assert [os.path.basename(os.path.dirname(f)) for f in plugin_skill_files(h, "e@m", f"{h}/cache/m1")] == ["art"]
        rows, unread, st = collect(h)
        codes = [p["code"] for p in problems(rows, st, None)]
        assert not unread, unread
        assert not next(r for r in rows if r["name"] == "std")["on"], "동기화 플러그인 꺼짐(~g2 접미사)"
        assert "I1" in codes and "P1" not in codes, codes            # 켜진 것이 하나뿐이면 참고
        assert any(p["code"] == "P2" and "'docx'" in p["what"] for p in problems(rows, st, None)), codes
        assert any(p["code"] == "P3" and "'gone'" in p["what"] for p in problems(rows, st, None)), codes
        assert "I2" in codes, codes                                    # b 는 꺼져 있다
        assert bare_names(h) is None, "대화 기록이 없으면 모름"
        item = lambda t, c: json.dumps({"timestamp": t, "attachment": {"type": "skill_listing", "content": c}})
        w(f"{h}/.claude/projects/p/s.jsonl", item("2001-01-01T00:00:00Z", "- a") + "\n")
        assert bare_names(h) is None, "설정보다 앞선 목록은 세지 않는다"
        w(f"{h}/.claude/projects/p/s.jsonl", item("2999-01-01T00:00:00Z", "- a\n- docx: 문서") + "\n")
        assert bare_names(h) == {"a"}
        assert "P8" in [p["code"] for p in problems(rows, st, None, None, {"a"})]
        assert "P8" not in [p["code"] for p in problems(rows, st, None, None, {"docx"})], "남의 스킬은 문제로 치지 않는다"
        st["enabledPlugins"]["y"] = True
        rows, _, _ = collect(h)
        rows = [dict(r, on=True) if r["group"] == "y" else r for r in rows]
        assert "P1" in [p["code"] for p in problems(rows, st, None)], "둘 켜지면 문제"
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf8") as t:
        t.write("| 2026-12-05 | optimize-mac | 이름 변경 · 안내 지움: 2027-01-04 |\n| x | y | 안내 지움: 2026-01-01 |\n")
    exp = expired_redirects(t.name, "2026-12-05")
    os.unlink(t.name)
    assert [d for _, d in exp] == ["2026-01-01"], exp
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "command.md"), "w").write("---\ndescription: 기능(예: 이것) 아님\n---\n")
        try:
            import yaml  # noqa: F401
            assert frontmatter_error(d), "콜론 오류를 못 잡음"
        except ImportError:
            pass
        open(os.path.join(d, "command.md"), "w").write("---\ndescription: 기능(예 이것) 아님\n---\n")
        assert frontmatter_error(d) is None
    print("selftest 통과")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    home = os.path.expanduser("~")
    rows, unread, settings = collect(home)
    dot = run_dot_check(home)  # 없으면 P5 는 해당 없음(«모름»으로 치지 않는다)
    ledger = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "decisions.md")
    probs = problems(rows, settings, dot, expired_redirects(ledger, datetime.date.today().isoformat()), bare_names(home))
    bad = any(p["code"].startswith("P") for p in probs)
    if a.json:
        print(json.dumps({"skills": rows, "problems": probs, "unread": unread}, ensure_ascii=False, indent=1))
    else:
        if a.list:
            print("| 이름 | 출처 | 분류 | 종류 | 켜짐 | 설명 | 위치 |\n|---|---|---|---|---|---|---|")
            for r in sorted(rows, key=lambda r: (r["source"], r["group"], r["name"])):
                print(f'| {r["name"]} | {r["source"]} | {r["group"]} | {r["kind"]} | {"켜짐" if r["on"] else "꺼짐"} '
                      f'| {r["desc"][:80]} | `{r["path"].replace(home, "~")}` |')
            print()
        cnt = defaultdict(lambda: [0, 0])
        for r in rows:
            cnt[r["source"]][0 if r["on"] else 1] += 1
        print("현황: " + " · ".join(f"{s} {c[0]}개 켜짐/{c[1]}개 꺼짐" for s, c in sorted(cnt.items())))
        for p in probs:
            print(f'[{p["code"]}] {p["what"]}\n      → {p["fix"]}')
        for u in unread:
            print(f"[모름] {u} 를 읽지 못함")
        if not probs:
            print("문제 없음")
    return 1 if bad else (2 if unread else 0)


if __name__ == "__main__":
    sys.exit(main())
