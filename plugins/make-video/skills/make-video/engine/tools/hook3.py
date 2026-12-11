#!/usr/bin/env python3
"""첫 3초·썸네일 바닥선 — 모든 영상의 기본 규칙(rules/base-rules.json «첫 3초»·«썸네일»). 2026-12-03 사용자 «스포츠 뿐만 아니라 모든 영상에 기본 · 따로 관리».

완성 영상·썸네일 파일을 직접 재서 판정한다. 선(rules/hook3-criteria.json)은 잘 된 영상 표본을 같은 방법으로 잰 하위 25%.
선을 다시 내는 일(표본 받기·calibrate)은 표본을 가진 프로젝트가 한다(Contents production/tools/hook3.py) — 이 파일은 재기·판정만.

  hook3.py check <영상> [--thumb <그림>]   # 0 통과 · 1 위반 · 3 모름
  hook3.py img <그림>                      # 그림 게시(썸네일 값만)
  hook3.py measure <영상> · thumb <그림> · --selftest
"""
import json, os, subprocess, sys, statistics as st

CRIT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules", "hook3-criteria.json")
W, H, FPS = 72, 128, 10
# 항목 — 이름 · 무엇을 재나 · 큰 값이 좋은가
ITEMS = {
    "first_std":  ("첫 화면이 비어 있지 않음", "0초 화면 밝기의 흩어짐(검정·흰·단색 화면이면 작다)", True),
    "motion_1s":  ("첫 1초 안에 움직임", "0~1초 이웃 화면 사이 평균 변화량", True),
    "change_3s":  ("3초 안에 화면이 바뀜", "0초 화면과 3초 안 화면의 가장 큰 차이", True),
    "sound_at":   ("소리가 바로 시작", "소리(-35dB 넘음)가 처음 나오는 초", False),
    "t_std":      ("썸네일 대비", "썸네일 밝기의 흩어짐", True),
    "t_sat":      ("썸네일 색 세기", "썸네일 채도 평균", True),
}
FIRST3 = ["first_std", "motion_1s", "change_3s", "sound_at"]
THUMB = ["t_std", "t_sat"]


def _frames(video, secs=3.0):
    r = subprocess.run(["ffmpeg", "-v", "error", "-t", str(secs + 0.05), "-i", video, "-vf", f"fps={FPS},scale={W}:{H},format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    b = r.stdout; n = W * H
    return [b[i:i + n] for i in range(0, len(b) - n + 1, n)]


def _diff(a, b): return sum(abs(x - y) for x, y in zip(a, b)) / (len(a) * 255)


def _std(f): return st.pstdev(f)


def measure(video):
    fr = _frames(video)
    if len(fr) < 5: return None
    out = {"first_std": round(_std(fr[0]), 1),
           "motion_1s": round(sum(_diff(fr[i - 1], fr[i]) for i in range(1, min(FPS + 1, len(fr)))) / min(FPS, len(fr) - 1), 4),
           "change_3s": round(max(_diff(fr[0], f) for f in fr[1:3 * FPS + 1]), 4)}
    # 좌우를 하나로 합치지 않고 둘 다 센다 — 좌우 위상이 반대인 곡은 합치면 지워져 «소리 0.6초»로 잘못 읽었다(2026-12-08 EP05 한국어판)
    r = subprocess.run(["ffmpeg", "-v", "error", "-t", "3", "-i", video, "-ac", "2", "-ar", "8000", "-f", "s16le", "-"], capture_output=True)
    pcm = r.stdout; n = 1600   # 0.1초 = 좌우 800 샘플씩
    at = None
    for k in range(0, len(pcm) // 2, n):
        seg = pcm[k * 2:(k + n) * 2]
        if len(seg) < 4: break
        v = [int.from_bytes(seg[j:j + 2], "little", signed=True) for j in range(0, len(seg) - 1, 2)]
        rms = (sum(x * x for x in v) / len(v)) ** .5
        if rms > 32768 * 10 ** (-35 / 20): at = round(k / 16000, 1); break
    out["sound_at"] = at if at is not None else 3.0
    return out


def thumb(img):
    from PIL import Image
    im = Image.open(img).convert("RGB").resize((90, 160))
    l = list(im.convert("L").getdata()); s = [p[1] for p in im.convert("HSV").getdata()]
    return {"t_std": round(_std(l), 1), "t_sat": round(st.mean(s), 1)}


def _q(v, p):
    v = sorted(v); return v[max(0, min(len(v) - 1, int(round(p * (len(v) - 1)))))]


def judge(vals, crit):
    """→ [(항목, 값, 선, ok)] · 선이 없으면 ok None"""
    out = []
    for k, v in vals.items():
        c = crit.get(k)
        if not c or v is None: out.append((k, v, None, None)); continue
        ok = v >= c["line"] if c["good"] == "≥" else v <= c["line"]
        out.append((k, v, c["line"], ok))
    return out


def check(video, thumb_img=None):
    crit = (json.load(open(CRIT)).get("items") if os.path.exists(CRIT) else {}) or {}
    m = measure(video) if os.path.exists(video) else None
    if m is None: print("[모름] 영상을 못 읽음"); return 3
    vals = dict(m)
    if thumb_img:
        if not os.path.exists(thumb_img): print("[위반] 썸네일 없음"); return 1
        vals.update(thumb(thumb_img))
    bad = unk = 0
    for k, v, line, ok in judge(vals, crit):
        nm = ITEMS[k][0]
        if ok is None: unk += 1; print(f"[모름] {nm}: {v} — 기준선 없음(hook3.py sample → calibrate)")
        elif not ok: bad += 1; print(f"[위반] {nm}: {v} — 잘 된 영상 바닥선 {crit[k]['good']} {line}")
        else: print(f"[통과] {nm}: {v} ({crit[k]['good']} {line})")
    return 1 if bad else 3 if unk else 0


def check_img(img):
    crit = (json.load(open(CRIT)).get("items") if os.path.exists(CRIT) else {}) or {}
    bad = unk = 0
    for k, v, line, ok in judge(thumb(img), crit):
        if ok is None: unk += 1; print(f"[모름] {ITEMS[k][0]}: {v} — 기준선 없음")
        elif not ok: bad += 1; print(f"[위반] {ITEMS[k][0]}: {v} — 바닥선 {crit[k]['good']} {line}")
    return 1 if bad else 3 if unk else 0


def selftest():
    import tempfile
    d = tempfile.mkdtemp()
    still = os.path.join(d, "s.mp4"); mov = os.path.join(d, "m.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=180x320:d=3", "-f", "lavfi", "-i", "anullsrc", "-t", "3", "-shortest", still], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=180x320:d=3", "-f", "lavfi", "-i", "sine=f=440:d=3", "-t", "3", mov], check=True)
    a, b = measure(still), measure(mov)
    assert a["first_std"] < 1 and a["motion_1s"] < .001 and a["sound_at"] == 3.0, a
    assert b["first_std"] > 10 and b["motion_1s"] > a["motion_1s"] and b["sound_at"] == 0.0, b
    crit = {"motion_1s": {"line": .01, "good": "≥"}, "sound_at": {"line": .5, "good": "≤"}}
    assert [r[3] for r in judge({"motion_1s": a["motion_1s"], "sound_at": 3.0}, crit)] == [False, False]
    assert [r[3] for r in judge({"motion_1s": b["motion_1s"], "sound_at": 0.0}, crit)] == [True, True]
    assert os.path.exists(CRIT) and check(still) == 1   # 검은 화면·무음은 바닥선에 걸린다
    print("hook3(엔진) selftest 통과(6건)"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: sys.exit(selftest())
    if a[:1] == ["measure"]: print(json.dumps(measure(a[1]), ensure_ascii=False)); sys.exit(0)
    if a[:1] == ["thumb"]: print(json.dumps(thumb(a[1]), ensure_ascii=False)); sys.exit(0)
    if a[:1] == ["img"]: sys.exit(check_img(a[1]))
    if a[:1] == ["check"]: sys.exit(check(a[1], a[a.index("--thumb") + 1] if "--thumb" in a else None))
    print(__doc__); sys.exit(2)
