#!/usr/bin/env python3
# make-doc doc-spec.json 검사. 종료 0 통과 · 1 위반 · 3 모름(빈 칸·화면 확인 기록 없음)
# 사용: check_spec.py <doc-spec.json>  ·  check_spec.py --selftest
import json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS = json.load(open(os.path.join(HERE, "..", "presets.json"), encoding="utf-8"))
DOC_KEYS = ("audience", "knowledge", "medium", "consume", "length", "lang", "abstraction", "order", "tone")
VIS_KEYS = ("material", "structure", "look", "motion", "emphasis")   # 2026-11-21 사용자: 도구 → 소재, 인코딩은 데이터 그래프일 때만
FIT = PRESETS.get("material_fit") or {}
CRIT = PRESETS.get("criteria") or {}   # 객관식 칸은 정본 선택지 안에서만(2026-11-20 사용자)


def check(spec, base):
    bad, unk = [], []
    if spec.get("doc_type") not in PRESETS["doc_types"]:
        bad.append(f"문서 종류 '{spec.get('doc_type')}' 가 presets.json 에 없음")
    fm = spec.get("formats") or []
    if not fm: bad.append("결과 형식(formats) 없음")
    for f in fm:
        if f not in PRESETS["formats"]: bad.append(f"모르는 형식 '{f}'")
    tp = (PRESETS.get("templates") or {}).get(spec.get("template"))
    if not spec.get("template"): unk.append("양식(template) 빈칸")
    elif not tp: bad.append(f"모르는 양식 '{spec.get('template')}'")
    else:
        miss = [f for f in fm if f not in tp["formats"]]
        if miss: bad.append(f"양식 '{tp['name']}' 은 형식 {'/'.join(miss)} 를 받지 않음")
    # 여러 형식이면 모든 형식이 받는 동작만 고를 수 있다
    ok_motion = set.intersection(*[set(PRESETS["formats"][f]["motion"]) for f in fm if f in PRESETS["formats"]] or [set()])
    doc = spec.get("doc") or {}
    for k in DOC_KEYS:
        x = doc.get(k); L = x if isinstance(x, list) else [x] if str(x or "").strip() else []   # 언어는 여러 개(2026-11-20 사용자)
        if not L: unk.append(f"문서 공통 칸 '{k}' 빈칸")
        elif k in CRIT and any(y not in CRIT[k] for y in L): bad.append(f"문서 공통 '{k}' 값 {x} 이 presets 선택지 밖")
    vis = spec.get("visuals") or []
    pages = spec.get("pages")
    if isinstance(pages, int) and pages > 0 and len(vis) > max(1, math.ceil(pages / 2)):
        bad.append(f"시각물 {len(vis)}개가 {pages}쪽의 상한 {max(1, math.ceil(pages / 2))}개(2쪽에 1개)를 넘음")
    for i, v in enumerate(vis):
        n = v.get("id") or f"#{i+1}"
        msg = str(v.get("message") or "").strip()
        if not msg: bad.append(f"{n}: 핵심 문장 없음")
        elif len([s for s in re.split(r"[.!?。]\s+", msg) if s.strip()]) > 1: bad.append(f"{n}: 핵심 문장이 두 문장 이상 — 두 장으로 나눈다")
        if v.get("motion") and ok_motion and v["motion"] not in ok_motion:
            bad.append(f"{n}: 동작 '{v['motion']}' 은 형식 {'/'.join(fm)} 에 넣을 수 없음(가능: {'·'.join(sorted(ok_motion))})")
        if not str(v.get("alt") or "").strip(): bad.append(f"{n}: 대체 글(alt) 없음")
        src = v.get("source")
        if not src: bad.append(f"{n}: 원본 파일(source) 없음")
        elif not os.path.exists(src if os.path.isabs(src) else os.path.join(base, src)): bad.append(f"{n}: 원본 파일 '{src}' 이 없음")
        fit = FIT.get(v.get("material")) or {}
        for k in ("structure", "look"):
            if fit and v.get(k) and v[k] not in fit[k]: bad.append(f"{n}: 소재 '{v['material']}' 에 '{k}' 값 '{v[k]}' 은 맞지 않음(가능: {'·'.join(fit[k])})")
        if v.get("material") == "데이터 그래프":
            enc = v.get("encoding") or []
            if not enc: unk.append(f"{n}: 데이터 그래프인데 값을 보이는 방법(encoding) 빈칸")
            elif any(y not in CRIT["encoding"] for y in enc): bad.append(f"{n}: 'encoding' 값 {enc} 이 presets 선택지 밖")
        for k in VIS_KEYS:
            x = v.get(k)
            if not (x if isinstance(x, list) else str(x or "").strip()): unk.append(f"{n}: 칸 '{k}' 빈칸")
            elif k in CRIT and any(y not in CRIT[k] for y in (x if isinstance(x, list) else [x])): bad.append(f"{n}: '{k}' 값 {x} 이 presets 선택지 밖")
    std = ((PRESETS["doc_types"].get(spec.get("doc_type")) or {}).get("standard")) or {}
    if std:   # 종류별 표준 흐름(2026-11-21 사용자: 매체 조사로 정한 기본 흐름·양식을 따른다)
        if not spec.get("outline"): unk.append("쓴 목차(outline) 기록 없음 — 종류의 기본 흐름을 따랐는지 모름")
        got = spec.get("must") or {}
        miss = [m for m in std.get("must", []) if not str(got.get(m) or "").strip()]
        if miss: unk.append(f"꼭 들어갈 것 {'·'.join(miss)} 의 위치(must) 기록 없음")
    meta = spec.get("meta") or {}
    for k, name in (PRESETS.get("meta") or {}).get("fields", {}).items():
        if not str(meta.get(k) or "").strip(): unk.append(f"기본 정보 '{name}'({k}) 빈칸 — 문서 첫 장에 보여야 한다")
    if meta.get("date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(meta["date"])): bad.append(f"작성일 '{meta['date']}' 이 YYYY-MM-DD 꼴이 아님")
    # 흰 바탕(2026-11-21 사용자: 모든 문서는 출력을 고려해 흰 바탕) — 결과 html 에 어두운 화면 모드가 있으면 위반
    for o in spec.get("outputs") or []:
        fp = o if os.path.isabs(o) else os.path.join(base, o)
        if not os.path.exists(fp): bad.append(f"결과 파일 '{o}' 이 없음"); continue
        if fp.endswith(".html") and "prefers-color-scheme:dark" in open(fp, encoding="utf-8", errors="ignore").read().replace(" ", ""):
            bad.append(f"'{os.path.basename(o)}' 에 어두운 화면 모드 — 문서는 흰 바탕만")
    if not spec.get("outputs"): unk.append("결과 파일 목록(outputs) 없음 — 흰 바탕인지 모름")
    if not str((spec.get("checks") or {}).get("viewed") or "").strip():
        unk.append("결과물을 화면으로 연 기록(checks.viewed) 없음")
    return bad, unk


def run(path):
    spec = json.load(open(path, encoding="utf-8"))
    bad, unk = check(spec, os.path.dirname(os.path.abspath(path)))
    for x in bad: print("[위반]", x)
    for x in unk: print("[모름]", x)
    if not bad and not unk: print("통과")
    return 1 if bad else 3 if unk else 0


def selftest():
    import tempfile
    d = tempfile.mkdtemp(); open(os.path.join(d, "v1.svg"), "w").write("<svg/>"); open(os.path.join(d, "dark.html"), "w").write("@media (prefers-color-scheme: dark){}")
    good = {"doc_type": "설명서·매뉴얼", "formats": ["pdf"], "template": "standard", "pages": 4,
            "doc": dict(audience="일반인", knowledge="처음", medium="모니터", consume="정독", length="짧게", lang="한국어",
                        abstraction="직관(비유)", order="전체 → 부분", tone="친근·유쾌"),
            "visuals": [dict(id="v1", message="두 신호의 모양이 다르다", structure="비교", look="도식", motion="정적", material="데이터 그래프",
                             encoding=["위치·길이", "색"], emphasis="나머지 회색", alt="두 파형 비교", source="v1.svg")],
            "outline": ["표지", "시작하기 전에", "작업별 절차"], "must": {"적용 판": "표지", "준비물(사전 조건)": "2절", "번호 단계와 결과": "3절", "경고·주의 표시": "3절"},
            "meta": {"author": "작성자", "date": "2026-11-21", "version": "v1.0", "status": "초안"},
            "checks": {"viewed": "열어 봄"}, "outputs": ["v1.svg"]}
    cases = [
        ("통과", good, 0),
        ("pdf 에 값 바꿔 보기", {**good, "visuals": [{**good["visuals"][0], "motion": "값 바꿔 보기"}]}, 1),
        ("옛 동작 값 조작", {**good, "formats": ["html"], "template": "standard", "visuals": [{**good["visuals"][0], "motion": "조작"}]}, 1),
        ("핵심 문장 두 개", {**good, "visuals": [{**good["visuals"][0], "message": "A 가 크다. B 는 작다."}]}, 1),
        ("원본 없음", {**good, "visuals": [{**good["visuals"][0], "source": "없음.svg"}]}, 1),
        ("시각물 너무 많음", {**good, "pages": 2, "visuals": [good["visuals"][0]] * 2}, 1),
        ("화면 확인 안 함", {**good, "checks": {}}, 3),
        ("목차 기록 없음", {k: x for k, x in good.items() if k != "outline"}, 3),
        ("꼭 들어갈 것 빠짐", {**good, "must": {"적용 판": "표지"}}, 3),
        ("어두운 화면 모드", {**good, "outputs": ["dark.html"]}, 1),
        ("작성자 없음", {**good, "meta": {**good["meta"], "author": ""}}, 3),
        ("작성일 꼴 틀림", {**good, "meta": {**good["meta"], "date": "11월 21일"}}, 1),
        ("pptx 에 표준 문서 양식", {**good, "formats": ["pptx"]}, 1),
        ("없는 양식", {**good, "template": "nope"}, 1),
        ("옛 매체 값", {**good, "doc": {**good["doc"], "medium": "슬라이드"}}, 1),
        ("언어 여러 개", {**good, "doc": {**good["doc"], "lang": ["한국어", "일본어"]}}, 0),
        ("옛 여러 언어 값", {**good, "doc": {**good["doc"], "lang": ["여러 언어"]}}, 1),
        ("분량 빈칸", {**good, "doc": {**good["doc"], "length": ""}}, 3),
        ("선택지 밖 그림체", {**good, "visuals": [{**good["visuals"][0], "look": "없는그림체"}]}, 1),
        ("사진 소재에 라인 아트", {**good, "visuals": [{**good["visuals"][0], "material": "실제 사진", "look": "라인 아트"}]}, 1),
        ("그리기 소재엔 인코딩 없어도 됨", {**good, "visuals": [{**good["visuals"][0], "material": "그리기", "structure": "관계", "encoding": []}]}, 0),
        ("옛 도구 칸만 있음", {**good, "visuals": [{**{k: x for k, x in good["visuals"][0].items() if k != "material"}, "tool": "SVG 직접"}]}, 3),
        ("데이터 그래프 인코딩 빈 목록", {**good, "visuals": [{**good["visuals"][0], "encoding": []}]}, 3),
        ("html+pdf 는 정적만", {**good, "formats": ["html", "pdf"], "visuals": [{**good["visuals"][0], "motion": "움직임"}]}, 1),
    ]
    fail = 0
    for name, spec, want in cases:
        bad, unk = check(spec, d); got = 1 if bad else 3 if unk else 0
        print(("ok  " if got == want else "FAIL"), name, got, want); fail += got != want
    return 1 if fail else 0


if __name__ == "__main__":
    if len(sys.argv) != 2: print(__doc__ or "사용: check_spec.py <doc-spec.json> | --selftest"); sys.exit(3)
    sys.exit(selftest() if sys.argv[1] == "--selftest" else run(sys.argv[1]))
