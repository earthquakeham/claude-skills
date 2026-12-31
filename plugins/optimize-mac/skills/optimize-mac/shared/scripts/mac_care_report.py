#!/usr/bin/env python3
"""mac_care_report.py — /optimize-mac 실행 전후를 macOS 「저장 공간」 화면처럼 분류별 막대로 견주는 HTML 을 만든다.

사용:
  mac_care_report.py --round <차수> --before scan_before.tsv --after scan_after.tsv \
      --storage-after storage_after.tsv [--storage-before storage_before.tsv] \
      [--manifest ~/.mac-care/trash/<차수>/manifest.tsv] --out <보고서.html>

- storage_before 가 없으면 「후 + manifest 역산」으로 전을 추정하고 그렇게 표시한다.
- 색은 dataviz 검증기를 통과한 순서(문서·음악·앱·보관소·사진·개발자) + 중립 회색(시스템 데이터·macOS). 2026-10-17 검증.
- 읽기 전용: 입력 파일만 읽고 --out 하나만 쓴다.
"""
import argparse, html, os, sys, datetime, re
MIN_ACT_KB = 5 * 1024 * 1024  # 5GB 미만 공간 할 일은 카드에 올리지 않는다(작은 것은 「자세히 보기」에)

ORDER = ["documents", "music", "apps", "care", "photos", "developer", "system", "macos"]
LABEL = {"documents": "문서", "music": "음악 생성", "apps": "응용 프로그램", "care": "optimize-mac 보관소",
         "photos": "사진", "developer": "개발자", "system": "시스템 데이터", "macos": "macOS"}
COLOR_L = {"documents": "#e34948", "music": "#1baf7a", "apps": "#eb6834", "care": "#2a78d6",
           "photos": "#eda100", "developer": "#008300", "system": "#8a8984", "macos": "#5f5e5a"}
COLOR_D = {"documents": "#e66767", "music": "#199e70", "apps": "#d95926", "care": "#3987e5",
           "photos": "#c98500", "developer": "#008300", "system": "#9a9994", "macos": "#6f6e69"}

def read_tsv(p, ncol):
    rows = []
    if not p or not os.path.exists(p): return rows
    for line in open(p, encoding="utf-8", errors="ignore"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"): continue
        parts = line.split("\t")
        while len(parts) < ncol: parts.append("")
        rows.append(parts[:ncol])
    return rows

def storage(p):
    d = {}; detail = {}
    for k, kb, det in read_tsv(p, 3):
        try: d[k] = int(kb)
        except ValueError: d[k] = 0
        detail[k] = det
    return d, detail

def gb(kb): return kb * 1024 / 1e9  # macOS 는 십진 GB
def fgb(kb): return f"{gb(kb):.2f}GB"
def esc(s): return html.escape(str(s))
import re
def kb_words(t):
    """설명 칸의 날것 KB 숫자(4자리 이상)를 사람이 읽는 GB/MB 로 바꾼다."""
    def f(m):
        kb = int(m.group(2)); v = kb * 1024 / 1e9
        return m.group(1) + (f"{v:.1f}GB" if v >= 1 else f"{kb*1024/1e6:.0f}MB")
    return re.sub(r'(=|\s)(\d{4,})(?=KB|\b)', f, t).replace("GBKB", "GB").replace("MBKB", "MB")

def category_of(path, home):
    p = path
    if p.startswith(home + "/Library/Developer") or p.startswith(home + "/Library/Android"): return "developer"
    for d in (".android", ".gradle", ".npm", ".cache", ".cargo", ".rustup", ".pyenv", ".espressif", ".pub-cache", ".m2", ".cocoapods"):
        if p.startswith(home + "/" + d): return "developer"
    if p.startswith("/Applications") or p.startswith(home + "/Applications"): return "apps"
    if p.startswith(home + "/Pictures"): return "photos"
    if p.startswith(home + "/.mac-care"): return "care"
    if p.startswith(home + "/Library"): return "system"
    if p.startswith(home + "/"): return "documents"
    return "system"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", required=True); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True)
    ap.add_argument("--storage-after", required=True); ap.add_argument("--storage-before"); ap.add_argument("--manifest"); ap.add_argument("--drill", help="mac_care_drill.py 출력(TSV)"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    home = os.path.expanduser("~")

    st_after, det_after = storage(a.storage_after)
    manifest = read_tsv(a.manifest, 6) if a.manifest else []
    moved_total = sum(int(r[2] or 0) for r in manifest if not r[1].startswith("chmod:"))
    estimated = False
    if a.storage_before and os.path.exists(a.storage_before):
        st_before, _ = storage(a.storage_before)
    else:
        estimated = True
        st_before = dict(st_after)
        for orig, dest, kb, grade, idv, ts in manifest:
            if dest.startswith("chmod:") or dest == "simctl": continue
            c = category_of(orig, home); st_before[c] = st_before.get(c, 0) + int(kb or 0)
        st_before["care"] = max(0, st_after.get("care", 0) - moved_total)
        st_before["used"] = st_after.get("used", 0)  # 같은 디스크 안 이동이라 사용량은 같다
    total = st_after.get("total", 0) or 1

    scan_b = {r[2]: r for r in read_tsv(a.before, 6)}
    scan_a = {r[2]: r for r in read_tsv(a.after, 6)}
    def cnt(scan, s): return sum(1 for r in scan.values() if r[0] == s and "--quick" not in r[4])
    quick_skipped = sum(1 for r in scan_a.values() if r[0] == "UNKNOWN" and "--quick" in r[4])
    free_b = total - st_before.get("used", 0); free_a = total - st_after.get("used", 0)

    def bar(st, title):
        segs = []
        for k in ORDER:
            kb = st.get(k, 0)
            if kb <= 0: continue
            w = kb / total * 100
            segs.append(f'<div class="seg" data-k="{k}" style="width:{w:.3f}%" title="{esc(LABEL[k])} {fgb(kb)}"><span class="tip">{esc(LABEL[k])} · {fgb(kb)} ({kb/total*100:.1f}%)</span></div>')
        used = st.get("used", 0)
        return f'''<section class="disk"><div class="head"><span class="name">Macintosh HD <small>{esc(title)}</small></span><span class="used">{fgb(total)} 중 {fgb(used)} 사용됨</span></div>
<div class="bar" role="img" aria-label="{esc(title)} 저장 공간 분류">{''.join(segs)}</div></section>'''

    legend = "".join(f'<li><i style="background:var(--c-{k})"></i>{esc(LABEL[k])}</li>' for k in ORDER)

    rows = []
    for k in ORDER:
        b = st_before.get(k, 0); c = st_after.get(k, 0); d = c - b
        sign = "" if d == 0 else ("▼ " if d < 0 else "▲ ")
        cls = "down" if d < 0 else ("up" if d > 0 else "")
        rows.append(f'<tr><td><i class="dot" style="background:var(--c-{k})"></i>{esc(LABEL[k])}</td><td class="num">{fgb(b)}</td><td class="num">{fgb(c)}</td><td class="num {cls}">{sign}{fgb(abs(d))}</td><td class="muted">{esc(kb_words(det_after.get(k, "")))[:200]}</td></tr>')
    cat_table = f'<table><thead><tr><th>분류</th><th>전</th><th>후</th><th>차이</th><th>무엇이 들어 있나</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'

    GNAME = {"A": "A 자동", "B": "B 승인", "C": "C 안내", "R": "보고만", "X": "금지"}
    # 판정 설명 — 배지 툴팁과 「판정 읽는 법」 칸이 같은 문장을 쓴다(2026-10-18 사용자 지시: 판정 설명이 빠져 있다)
    GDESC = {
        "A": ("지워도 아무것도 깨지지 않고, 필요하면 맥이 저절로 다시 만드는 것(캐시·빌드 찌꺼기·로그).",
              "이 스킬이 목록을 한 번 보여 주고 묶음으로 동의받은 뒤 보관소로 옮긴다.",
              "되돌릴 수 있다 — 보관소에서 restore. 다음 실행 때 물어본 뒤에만 비운다."),
        "B": ("옮기면 다시 내려받거나 다시 만들어야 하는 것, 또는 남길지 말지 사람이 골라야 하는 것(에뮬레이터·시뮬레이터·모델·안 쓰는 앱).",
              "이 스킬이 항목 하나씩 물어보고, 「예」라고 한 것만 보관소로 옮긴다.",
              "되돌릴 수 있다 — 보관소에서 restore 하면 그대로 작동한다."),
        "C": ("이 스킬이 손댈 수 없거나 손대면 위험한 것(클라우드 동기화 폴더·관리자 암호가 필요한 설정·도구 버전).",
              "사용자가 직접 바꾼다. 이 스킬은 메뉴 경로와 바로가기만 알려 준다.",
              "설정을 되돌리면 원래대로 돌아온다. 폴더를 직접 지우면 클라우드에서도 지워지므로 하지 않는다."),
        "R": ("줄일 대상이 아닌 것(지금 쓰는 앱·사용 중인 도구 판·앱이 관리하는 데이터·이미 최적화된 것).",
              "아무도 손대지 않는다. 크기만 알려 준다.",
              "—"),
        "X": ("사용자가 금지한 자리(조사 관련 폴더·<작업 폴더> 프로젝트 폴더).",
              "어떤 경우에도 건드리지 않는다. 교정기가 종료코드 65 로 막는다.",
              "—"),
    }
    def gbadge(g):
        d = GDESC.get(g)
        tip = f"{d[0]} {d[1]}" if d else ""
        return f'<b class="g g{g}" title="{esc(tip)}">{GNAME.get(g, g)}</b>'
    legend_rows = "".join(f'<tr><td>{gbadge(g)}</td><td>{esc(d[0])}</td><td>{esc(d[1])}</td><td class="muted">{esc(d[2])}</td></tr>' for g, d in GDESC.items())
    grade_legend = f'<div class="card"><h2>판정 읽는 법</h2><table><thead><tr><th>판정</th><th>무엇인가</th><th>누가 · 어떻게</th><th>되돌릴 수 있나</th></tr></thead><tbody>{legend_rows}</tbody></table><p class="muted small">결론의 「이 스킬이 옮길 수 있는 양」= A + B, 「설정을 바꿔야 줄어드는 양」= C, 「대상 아님」= 보고만 + 금지. 배지에 마우스를 올려도 뜻이 보인다.</p></div>'
    by_id = {}
    for orig, dest, kb, grade, idv, ts in manifest:
        e = by_id.setdefault(idv, {"n": 0, "kb": 0, "grade": grade, "ex": []})
        e["n"] += 1; e["kb"] += int(kb or 0)
        if len(e["ex"]) < 3: e["ex"].append(orig.replace(home, "~"))
    mv_rows = "".join(f'<tr><td>{esc(i)}</td><td>{gbadge(e["grade"])}</td><td class="num">{e["n"]}</td><td class="num">{fgb(e["kb"])}</td><td class="muted">{esc("; ".join(e["ex"]))}</td></tr>' for i, e in sorted(by_id.items(), key=lambda x: -x[1]["kb"]))
    mv_table = f'<table><thead><tr><th>항목</th><th>등급</th><th>개수</th><th>용량</th><th>예</th></tr></thead><tbody>{mv_rows or "<tr><td colspan=5>이번 차수에 옮긴 것 없음</td></tr>"}</tbody></table>'

    order_s = {"FAIL": 0, "WARN": 1, "UNKNOWN": 2, "PASS": 3}
    ids = sorted(set(scan_b) | set(scan_a), key=lambda i: (order_s.get(scan_a.get(i, scan_b.get(i))[0], 9), i))
    sc_rows = []
    for i in ids:
        rb = scan_b.get(i); ra = scan_a.get(i)
        sb = rb[0] if rb else "-"; sa = ra[0] if ra else "-"
        if sb == "PASS" and sa == "PASS": continue
        if ra and "--quick" in ra[4]: sa = "생략"
        title = (ra or rb)[3]; det = (ra or rb)[4]
        sc_rows.append(f'<tr><td><b class="st {sa}">{sa}</b></td><td class="muted">{sb} →</td><td>{esc(title)}<br><span class="muted small">{esc(det)[:220]}</span></td></tr>')
    scan_table = f'<table class="scan"><thead><tr><th>후</th><th>전</th><th>항목</th></tr></thead><tbody>{"".join(sc_rows)}</tbody></table>'

    drill_html = ""
    if a.drill and os.path.exists(a.drill):
        drows = read_tsv(a.drill, 6)
        for c in [k for k in ORDER if any(r[0] == k for r in drows)]:
            rs = sorted([r for r in drows if r[0] == c], key=lambda r: -int(r[2] or 0))
            summ = next((r for r in drows if r[0] == "SUMMARY" and r[1] == c), None)
            mx = max([int(r[2] or 0) for r in rs] + [1])
            imp = sum(int(r[2]) for r in rs if r[3] in "ABC"); blk = sum(int(r[2]) for r in rs if r[3] in "RX")
            ab = sum(int(r[2]) for r in rs if r[3] in "AB"); cc = sum(int(r[2]) for r in rs if r[3] == "C")
            body = "".join(f'<tr><td>{esc(r[1])}</td><td class="num">{fgb(int(r[2]))}</td><td><div class="mini"><i style="width:{int(r[2])/mx*100:.1f}%;background:var(--c-{c})"></i></div></td><td>{gbadge(r[3])}</td><td class="muted small">{esc(r[5])}</td></tr>' for r in rs)
            verdict = (f"<b>추가 개선 가능 — 예</b> · 이 스킬이 승인 후 옮길 수 있는 양(A·B) <b>{fgb(ab)}</b> · 설정을 바꿔야 줄어드는 양(C) <b>{fgb(cc)}</b> · 개선 대상 아님(보고만·금지) {fgb(blk)}" if imp else f"<b>추가 개선 가능 — 아니오</b> · {fgb(blk)} 은 보고만·금지 대상")
            drill_html += f'<div class="card"><h2><i class="dot" style="background:var(--c-{c})"></i>상세 분석 — {esc(LABEL[c])}</h2><p class="verdict">{verdict}</p><table><thead><tr><th>하위 항목</th><th>용량</th><th></th><th>판정</th><th>근거·방법</th></tr></thead><tbody>{body}</tbody></table></div>'

    # ───── 할 일 카드 (2026-10-18 사용자 지시: 너무 복잡해 무엇을 어떻게 할지 판단이 어렵다) ─────
    SHORT_B = {"android_avd": "안 쓰는 안드로이드 에뮬레이터 정리", "android_sdk_img": "안 쓰는 안드로이드 시스템 이미지 정리",
               "simulators": "안 쓰는 iOS 시뮬레이터 정리", "gradle": "Gradle 공용 캐시 정리", "dot_cache": "~/.cache 모델·패키지 정리",
               "user_caches": "앱 캐시 정리", "xcode_arch": "옛 Xcode 아카이브 정리", "app_support": "지운 앱이 남긴 폴더 정리",
               "unused_apps": "안 쓰는 앱 정리", "ios_backup": "옛 iPhone 백업 정리", "dup_content": "중복 파일 정리",
               "downloads_old": "오래된 설치 파일 정리", "npm_cache": "npm 캐시 정리", "xcode_dd": "Xcode 빌드 찌꺼기 정리", "xcode_devsup": "옛 기기 지원 파일 정리"}
    SHORT_C = [("iCloud Drive", "iCloud Drive 「Mac 저장 공간 최적화」가 켜져 있는지 확인", "시스템 설정 > Apple 계정 > iCloud > Drive"),
               ("클라우드 맥 사본", "클라우드에서 내려온 사본 비우기", "Finder 에서 폴더 오른쪽 클릭 > 다운로드 항목 제거(업로드가 끝난 것만)"),
               ("클라우드 동기화: GoogleDrive", "구글 드라이브가 「스트리밍」인지 확인", "Google Drive 앱 > 설정 > Google Drive — 아니면 파일 스트리밍으로"),
               ("클라우드 동기화: OneDrive", "OneDrive 「파일 온디맨드」 켜기", "OneDrive 앱 > 설정"),
               ("Android SDK", "Android SDK 의 안 쓰는 판 정리", "Android Studio > Settings > SDK Manager"),
               (".espressif", "ESP-IDF 의 안 쓰는 툴체인 정리", "터미널: idf_tools.py uninstall"),
               ("원본 사진", "사진 앱 「Mac 저장 공간 최적화」 켜기", "사진 앱 > 설정 > iCloud"),
               ("~/Movies", "큰 영상을 외장 디스크로 옮기기", "Finder 에서 외장 디스크로 끌어 옮긴 뒤 원본 삭제")]
    WHO_C = {"큰 영상을 외장 디스크로 옮기기": "직접 — 파일 옮기기"}
    SHORT_F = {"tm_backup": ("타임머신 백업 디스크 연결", "백업", "외장 디스크 연결 > 시스템 설정 > 일반 > Time Machine"),
               "firewall": ("방화벽 켜기", "보안", "시스템 설정 > 네트워크 > 방화벽"),
               "os_update": ("OS 보안 업데이트 설치", "보안", "시스템 설정 > 일반 > 소프트웨어 업데이트"),
               "history": ("셸 기록에 남은 키 폐기 후 그 줄 삭제", "보안", "발급처에서 키 재발급 → 터미널에서 기록 줄 삭제"),
               "filevault": ("디스크 암호화(FileVault) 켜기", "보안", "시스템 설정 > 개인정보 보호 및 보안"),
               "sip": ("시스템 무결성 보호 켜기", "보안", "복구 모드 > csrutil enable"),
               "gatekeeper": ("앱 검증(Gatekeeper) 켜기", "보안", "시스템 설정 > 개인정보 보호 및 보안"),
               "env_files": (".env 파일을 git 추적에서 빼기", "보안", "git rm --cached + .gitignore"),
               "disk_smart": ("디스크 이상 — 즉시 백업 후 점검", "건강", "Apple 서비스")}
    acts = []  # (묶음순위, 정렬값, 할 일, 누가, 얻는 것, 어떻게)
    care_kb = st_after.get("care", 0)
    if care_kb >= MIN_ACT_KB:
        acts.append((0, -care_kb, "보관소 비우기(이번에 옮겨 둔 것)", "제가 합니다 — 「예」 한 번", f"바로 {fgb(care_kb)}", "지금 「보관소 비워 줘」라고 하시면 바로 합니다"))
    if a.drill and os.path.exists(a.drill):
        drows = [r for r in read_tsv(a.drill, 6) if r[0] != "SUMMARY"]
        byid = {}
        for r in drows:
            if r[3] in "AB":
                m = re.match(r"^\[(\w+)\]", r[5]); i = m.group(1) if m else r[1]
                e = byid.setdefault(i, {"kb": 0, "names": [], "g": r[3]}); e["kb"] += int(r[2] or 0); e["names"].append(r[1].split(": ")[-1])
        for i, e in byid.items():
            if e["kb"] < MIN_ACT_KB: continue
            who = "제가 합니다 — 묶음 동의 한 번" if e["g"] == "A" else "제가 합니다 — 하나씩 고르기만"
            acts.append((0, -e["kb"], SHORT_B.get(i, i) + f" ({', '.join(e['names'][:3])}{' 외' if len(e['names']) > 3 else ''})", who, f"최대 {fgb(e['kb'])}", "지금 말씀하시면 하나씩 여쭙고 정리합니다"))
        cgroups = {}
        for r in drows:
            if r[3] != "C": continue
            hit = None if r[1].startswith("코드 폴더 임시 저장물") else next((x for x in SHORT_C if r[1].startswith(x[0]) or x[0] in r[1]), None)
            key = hit[1] if hit else r[1]
            e = cgroups.setdefault(key, {"kb": 0, "how": hit[2] if hit else r[5].split(".")[0][:60]}); e["kb"] += int(r[2] or 0)
        for k, e in cgroups.items():
            if e["kb"] >= 5 * 1024 * 1024:
                acts.append((1, -e["kb"], k, "제가 합니다 — 그 폴더만 허락하시면" if k.startswith("코드 폴더 임시 저장물") else WHO_C.get(k, "직접 — 설정 한 곳"), f"최대 {fgb(e['kb'])}", e["how"]))
    order_f = list(SHORT_F)
    for i, r in scan_a.items():
        if r[0] == "FAIL" and i in SHORT_F:
            t, gain, how = SHORT_F[i]
            acts.append((2 if gain == "백업" else 3, order_f.index(i), t, "직접", gain, how))
    # 공간: 누가 하든 얻는 양 순으로 최대 4개 · 그다음 백업·보안 최대 3개(2026-10-18 — 「제가」 항목이 칸을 다 먹어 큰 할 일이 밀리던 문제)
    space = sorted([x for x in acts if x[0] in (0, 1)], key=lambda x: x[1])[:4]
    safety = sorted([x for x in acts if x[0] in (2, 3)], key=lambda x: (x[0], x[1]))[:3]
    acts = space + safety
    for n, x in enumerate(acts, 1):
        print(f"ACTION\t{n}\t{x[2]}\t{x[3]}\t{x[4]}\t{x[5]}")
    act_rows = "".join(f'<tr><td class="num big">{n}</td><td><b>{esc(x[2])}</b><br><span class="muted small">{esc(x[5])}</span></td><td><b class="who {"me" if x[3].startswith("제가") else "you"}">{esc(x[3])}</b></td><td class="num"><b>{esc(x[4])}</b></td></tr>' for n, x in enumerate(acts, 1))
    todo_card = f'<div class="card todo"><h2>지금 할 일</h2><table><thead><tr><th></th><th>할 일 · 어디서</th><th>누가</th><th>얻는 것</th></tr></thead><tbody>{act_rows or "<tr><td colspan=4>할 일 없음 — 더 줄일 것이 없습니다</td></tr>"}</tbody></table></div>'

    note_before = "전(추정 — 보관소로 옮긴 양을 역산)" if estimated else "전(실측)"
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    css_vars_l = "".join(f"--c-{k}:{v};" for k, v in COLOR_L.items())
    css_vars_d = "".join(f"--c-{k}:{v};" for k, v in COLOR_D.items())
    # ───── 분류별 세부 패널 (2026-10-18 사용자 지시: 그래프를 누르면 그 부분의 세부 내역·조치 방법이 체계적으로) ─────
    WHO = {"A": ("제가 합니다", "묶음으로 한 번 동의받고 보관소로 옮깁니다", "me"),
           "B": ("제가 합니다", "하나씩 물어보고 「예」인 것만 보관소로 옮깁니다", "me"),
           "C": ("직접", "", "you"),
           "R": ("손대지 않음", "", "keep"),
           "X": ("금지", "사용자가 정한 금지 자리 — 어떤 경우에도 건드리지 않습니다", "ban")}
    drows_all = read_tsv(a.drill, 6) if a.drill and os.path.exists(a.drill) else []
    def strip_id(t): return re.sub(r"^\[\w+\]\s*", "", t)
    panels = []
    for k in ORDER:
        kb_k = st_after.get(k, 0)
        if kb_k <= 0: continue
        rs = sorted([r for r in drows_all if r[0] == k], key=lambda r: -int(r[2] or 0))
        if k == "care":
            rs = [("care", f'{i} ({e["n"]}개)', str(e["kb"]), "B", "", "「보관소 비워 줘」라고 하시면 이 공간이 돌아옵니다. 그 전까지는 restore 로 되돌릴 수 있습니다") for i, e in sorted(by_id.items(), key=lambda x: -x[1]["kb"])]
        if k == "macos":
            rs = [("macos", "macOS 시스템 볼륨", str(kb_k), "R", "", "봉인된 운영체제 영역 — 줄일 수 없고 줄일 필요도 없습니다")]
        me = sum(int(r[2]) for r in rs if r[3] in "AB"); you = sum(int(r[2]) for r in rs if r[3] == "C")
        if not rs:
            verdict = '<p class="verdict muted">이 분류는 상세 분석을 하지 않았습니다 — /optimize-mac 실행 때 함께 잽니다.</p>'
        elif me or you:
            parts = []
            if me: parts.append(f'제가 줄일 수 있는 양 <b>{fgb(me)}</b>')
            if you: parts.append(f'설정을 바꾸면 줄어드는 양 <b>{fgb(you)}</b>')
            verdict = f'<p class="verdict"><b class="yes">더 줄일 수 있음</b> · ' + " · ".join(parts) + '</p>'
        else:
            verdict = '<p class="verdict"><b class="no">더 줄일 것 없음</b> · 쓰는 중이거나 이미 최적화된 것입니다</p>'
        mx = max([int(r[2] or 0) for r in rs] + [1])
        items = ""
        for r in rs:
            g = r[3]; who, how0, cls = WHO.get(g, ("", "", "keep")); note = strip_id(r[5])
            how = re.sub(r"\s*(\(P4\)|— P4|\bP4\b|\(빌드 설정이 요구하는 판은 남긴다 — P4\))", "", note).strip(" —") or how0
            items += (f'<li class="item"><div class="iname">{esc(r[1])}</div><div class="isize">{fgb(int(r[2] or 0))}</div>'
                      f'<div class="ibar"><i style="width:{int(r[2] or 0)/mx*100:.1f}%;background:var(--c-{k})"></i></div>'
                      f'<div class="iact"><b class="who {cls}">{who}</b> <span>{esc(how)}</span></div></li>')
        panels.append(f'<section class="panel card" id="p-{k}" hidden><h2><i class="dot" style="background:var(--c-{k})"></i>{esc(LABEL[k])} · {fgb(kb_k)}</h2>{verdict}<ul class="items">{items}</ul></section>')

    def bar2(st, title):
        segs = "".join(f'<button class="seg" data-k="{k}" style="width:{st.get(k,0)/total*100:.3f}%" aria-label="{esc(LABEL[k])} {fgb(st.get(k,0))}"><span class="tip">{esc(LABEL[k])} · {fgb(st.get(k,0))}</span></button>' for k in ORDER if st.get(k, 0) > 0)
        return f'<div class="disk"><div class="head"><span class="name">{esc(title)}</span><span class="used">{fgb(total)} 중 {fgb(st.get("used",0))} 사용됨</span></div><div class="bar">{segs}</div></div>'
    legend2 = "".join(f'<button class="lg" data-k="{k}"><i style="background:var(--c-{k})"></i>{esc(LABEL[k])} <span>{fgb(st_after.get(k,0))}</span></button>' for k in ORDER if st_after.get(k, 0) > 0)
    kpi = (f'<div class="kpi"><div><b>{fgb(free_b)} → {fgb(free_a)}</b><span>여유 공간</span></div>'
           f'<div><b>{fgb(moved_total)}</b><span>보관소에 옮긴 양 · 비우면 돌아옴</span></div>'
           f'<div><b>{cnt(scan_b,"FAIL")} → {cnt(scan_a,"FAIL")}</b><span>위험</span></div>'
           f'<div><b>{cnt(scan_b,"WARN")} → {cnt(scan_a,"WARN")}</b><span>주의</span></div></div>')
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    css_vars_l = "".join(f"--c-{k}:{v};" for k, v in COLOR_L.items())
    css_vars_d = "".join(f"--c-{k}:{v};" for k, v in COLOR_D.items())
    seg_css = "".join(f'.seg[data-k="{k}"]{{background:var(--c-{k})}}' for k in ORDER)
    doc = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>optimize-mac {esc(a.round)}</title>
<style>
:root{{--bg:#f4f4f2;--card:#fff;--ink:#0b0b0b;--ink2:#52514e;--line:#e4e3df;--good:#1f7a3a;--bad:#b3261e;--you:#2a78d6;{css_vars_l}}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#1a1a19;--card:#262625;--ink:#f0efec;--ink2:#c3c2b7;--line:#3a3a38;--good:#5fcf7e;--bad:#ff7b72;--you:#6aa8f0;{css_vars_d}}}}}
:root[data-theme="dark"]{{--bg:#1a1a19;--card:#262625;--ink:#f0efec;--ink2:#c3c2b7;--line:#3a3a38;--good:#5fcf7e;--bad:#ff7b72;--you:#6aa8f0;{css_vars_d}}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,"Apple SD Gothic Neo",sans-serif;padding:24px 16px 48px}}
main{{max-width:980px;margin:0 auto}} h1{{font-size:20px;margin:0 0 16px}} h1 small{{color:var(--ink2);font-weight:400;font-size:14px;margin-left:8px}} h2{{font-size:16px;margin:0 0 10px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:0 0 16px}}
.disk+.disk{{margin-top:18px}} .disk .head{{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:8px;font-weight:600}}
.bar{{display:flex;height:34px;border-radius:7px;overflow:hidden;background:var(--line);gap:2px}}
.seg{{position:relative;height:100%;min-width:3px;border:0;padding:0;cursor:pointer}} {seg_css}
.seg:hover,.seg.on{{filter:brightness(1.15);outline:2px solid var(--ink);outline-offset:-2px}}
.seg .tip{{display:none;position:absolute;top:40px;left:0;background:var(--ink);color:var(--bg);padding:4px 8px;border-radius:6px;white-space:nowrap;font-size:12px;z-index:3}} .seg:hover .tip{{display:block}}
.legend{{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px}} .lg{{background:transparent;border:1px solid var(--line);color:var(--ink);border-radius:999px;padding:4px 12px;font:inherit;font-size:13px;cursor:pointer}}
.lg i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}} .lg span{{color:var(--ink2);margin-left:4px}} .lg:hover,.lg.on{{border-color:var(--ink)}}
.hint{{color:var(--ink2);font-size:13px;margin:10px 0 0}}
.kpi{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-top:16px}} .kpi div{{border:1px solid var(--line);border-radius:10px;padding:10px 12px}} .kpi b{{display:block;font-size:19px}} .kpi span{{color:var(--ink2);font-size:13px}}
.panel h2 .dot,.dot{{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px}}
.verdict{{margin:0 0 12px}} .yes{{color:var(--good)}} .no{{color:var(--ink2)}}
.items{{list-style:none;margin:0;padding:0}} .item{{display:grid;grid-template-columns:minmax(0,1fr) 90px 120px;gap:4px 12px;padding:10px 0;border-top:1px solid var(--line);align-items:center}}
.iname{{font-weight:600;overflow-wrap:anywhere}} .isize{{text-align:right;font-variant-numeric:tabular-nums}} .ibar{{height:8px;background:var(--line);border-radius:4px;overflow:hidden}} .ibar i{{display:block;height:100%}}
.iact{{grid-column:1/-1;font-size:13px;color:var(--ink2)}} .who{{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;margin-right:6px;border:1px solid currentColor}}
.who.me{{color:var(--good)}} .who.you{{color:var(--you)}} .who.keep{{color:var(--ink2)}} .who.ban{{color:var(--bad)}}
table{{width:100%;border-collapse:collapse;font-size:14px}} th{{text-align:left;color:var(--ink2);font-weight:500;border-bottom:1px solid var(--line);padding:6px 8px;white-space:nowrap}} td{{padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}}
.num{{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}} .muted{{color:var(--ink2)}} .small{{font-size:12px}}
.todo td{{vertical-align:middle}} .big{{font-size:19px;font-weight:700;width:34px;text-align:center}} .todo .who{{white-space:nowrap}}
.st{{padding:2px 6px;border-radius:5px;font-size:12px}} .st.FAIL{{background:var(--bad);color:#fff}} .st.WARN{{background:var(--c-photos);color:#111}} .st.UNKNOWN,.st.생략{{background:var(--line)}} .st.PASS{{background:var(--good);color:#fff}}
.g{{font-size:12px}} details>summary{{cursor:pointer;padding:12px 4px;color:var(--ink2)}} code{{font-size:13px;background:var(--line);padding:1px 5px;border-radius:4px}}
footer{{color:var(--ink2);font-size:12px;margin-top:24px}}
@media (max-width:600px){{.item{{grid-template-columns:minmax(0,1fr) 80px}} .ibar{{display:none}} td,th{{padding:6px 4px}}}}
</style></head><body><main>
<h1>Macintosh HD<small>{esc(a.round)} · {now}</small></h1>
<div class="card">{bar2(st_before, "전")}{bar2(st_after, "후")}<div class="legend">{legend2}</div><p class="hint">막대나 색 이름을 누르면 그 분류의 세부 내역과 조치 방법이 아래에 열립니다.</p>{kpi}</div>
<div id="panels">{"".join(panels)}</div>
{todo_card}
<details><summary>자세히 보기 — 옮긴 목록 · 판정 변화</summary>
<div class="card"><h2>보관소로 옮긴 것 — {fgb(moved_total)}</h2>{mv_table}<p class="muted small">되돌리기: <code>~/.claude/scripts/mac_care_fix.sh restore {esc(a.round)}</code></p></div>
<div class="card"><h2>판정 변화</h2>{scan_table}</div>
</details>
<footer>분류는 macOS 「저장 공간」 화면을 흉내 낸 근사치입니다. 「사용됨」은 비울 수 있는 공간을 포함해 macOS 화면보다 크게 나옵니다.{" 「전」 막대는 옮긴 양으로 거꾸로 계산한 추정치입니다." if estimated else ""}</footer>
</main>
<script>
(function(){{
  var cur=null;
  function show(k){{
    document.querySelectorAll('.panel').forEach(function(p){{p.hidden=true}});
    document.querySelectorAll('.seg,.lg').forEach(function(b){{b.classList.remove('on')}});
    if(cur===k){{cur=null;return}}
    var p=document.getElementById('p-'+k); if(!p)return;
    p.hidden=false; cur=k;
    document.querySelectorAll('[data-k="'+k+'"]').forEach(function(b){{b.classList.add('on')}});
    p.scrollIntoView({{behavior:'smooth',block:'nearest'}});
  }}
  document.querySelectorAll('.seg,.lg').forEach(function(b){{b.addEventListener('click',function(){{show(b.dataset.k)}})}});
  var m=location.hash.match(/^#(\\w+)$/); if(m) show(m[1]);  // 주소 끝에 #developer 처럼 붙이면 그 패널이 열린 채로 뜬다(공유·확인용)
}})();
</script></body></html>"""
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(doc)
    print(f"REPORT={a.out}")
    print(f"ESTIMATED_BEFORE={'1' if estimated else '0'}")

if __name__ == "__main__":
    main()
