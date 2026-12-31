#!/usr/bin/env python3
"""외부로 나가는 한국어 문서에서 'AI가 쓴 티'를 기계로 찾는다.

사용법
  python3 check_ai_tells.py [--profile external|internal] [--allow 낱말,낱말] [--json] 파일...
  python3 check_ai_tells.py --compare 원본 결과파일   # 다시 쓰기에서 숫자·인용·영문 이름이 빠졌나
  python3 check_ai_tells.py --selftest

읽는 형식
  .md .txt .html .htm  — 그대로 읽는다(HTML 은 태그·style·script 를 걷어낸다)
  .pdf                 — pdftotext 가 있어야 한다(없으면 '모름')
  .docx .pptx .xlsx    — zip 안의 XML 에서 글자만 뽑는다

종료코드 (규칙: 판정에는 '모름' 자리를 둔다)
  0  통과  — 모든 파일을 읽었고 위반이 없다
  1  위반  — 한 파일이라도 위반이 있다(읽지 못한 파일이 섞여 있어도 1)
  2  모름  — 위반은 없지만 읽지 못한 파일이 있다(통과가 아니다)

판정 등급
  S1  한 번만 나와도 위반 — 도구 내부 말·대화용 꼬리말·자리표시·이모지·한자 섞기 등
  S2  많이 나오면 위반   — 번역투·상투어·줄표·볼드 등. 글 길이에 비례한 한도를 넘으면 위반
  S3  참고               — 문장 길이가 너무 고르다 등. 종료코드에 반영하지 않는다

이 스크립트가 못 보는 것: 내용이 구체적인가, 독자에게 필요한 순서인가, 사실이 맞는가.
그건 R_Writing_Style.md 의 8절 점검 목록으로 사람이 본다.
"""
from __future__ import annotations

import argparse
import html as htmlmod
import json
import re
import shutil
import statistics
import subprocess
import sys
import zipfile
from pathlib import Path

# ---------------------------------------------------------------- 규칙
# (id, 설명, 정규식, 대체 제안)
S1_RULES = [
    ("chat-footer", "대화용 꼬리말이 문서에 들어감",
     r"\[(사용자질문|결론|남은문제|Claude질문)\]\s*:", "문서에서는 지운다. 결론은 첫 문단에 쓴다"),
    ("tool-terms", "AI 도구 내부 말 노출",
     r"(findings?\b|앵글|angle\b|라인별 스캔|크로스\s?파일|삭제된 동작|고도\s?[·/]\s?컨벤션|altitude|병렬 수집|재리뷰|레이스\s?-?\s?프리|race-free|\bmoot\b|서브에이전트|subagent|프롬프트|에이전트가 (검증|확인|수집))",
     "독자의 말로: 지적 사항 / 다시 검토 / 동시에 접근해도 안전 / 해당 없음 — 방법론 설명은 빼거나 한 문장으로"),
    ("ai-meta", "AI 자기언급·대화 상투구",
     r"(AI로서|AI 언어 모델|as an AI|도움이 되(셨|었)기를|궁금한 점이 있으시면|추가로 필요하시면|언제든지 (말씀|문의)|좋은 질문입니다|contentReference|oaicite|utm_source=chatgpt|제가 아는 (한|범위)|제 (지식|학습)(으로는|에 따르면)|(학습|마지막 업데이트) 시점 기준)",
     "지운다"),
    ("placeholder", "채우지 않은 자리표시",
     r"(\{\{[^}]{1,40}\}\}|\[(고객명|회사명|이름|날짜|TODO|TBD)\]|\bTODO\b|\bTBD\b|lorem ipsum|XXX)",
     "실제 값으로 채운다"),
    ("internal-id", "내부 규칙 번호·등급 코드 노출",
     r"(\bH1\.\d+(\.\d+)?\b|\bR_[A-Z][A-Za-z_]+\b|\bG\d{1,2}(-\d+)?\b(?=[\s·,)]|$)|\b[SL][0-4]\s?(등급|~[SL][0-4])|\bD\d+-G\d+(-F\d+)?\b)",
     "독자가 아는 말로: 통과 / 문제 있음 / 확인 못 함, 심각도는 '출고 전 수정' 같은 말로"),
    ("process-verb", "작성 과정 노출(보고서는 결론만 적는다)",
     r"(하나로 통일했다|통일했다|정리했다|묶었다|칸마다 표시했다|직접 그(림|렸다)|바탕으로 (작성|정리|그림)|말 하나를 정했다|새로 (추가|신설)했다)",
     "독자에게는 결과만: '용어: …로 통일했다' → '용어 정의', '…를 바탕으로 직접 그림' → '개념도'"),
    ("emoji", "이모지(제목·목록·상태 표시 포함)",
     r"[\U0001F300-\U0001FAFF☀-➿⭐⭕✅❌❗‼]️?",
     "지우고 글로 쓴다(예: '주의:')"),
]

# 한도 = max(min_count, per_1k * 글자수/1000). 한도를 '넘으면' 위반.
S2_RULES = [
    ("can-do", "'~할 수 있다' 남발(단정 회피)",
     r"(ㄹ|을|를|할|될|볼|줄|쓸|갈|올|알|낼|줄일|높일|막을|찾을|만들) 수 있(습니다|다|어요|음|는|을)", 1.5, 3,
     "할 수 있으면 단정한다: '높일 수 있습니다' → '높입니다'"),
    ("hedge", "애매한 결론(것으로 본다·일 수 있다·듯하다)",
     r"(것으로 본다|것으로 보인다|일 수 있다|보일 수 있다|듯하다|추정된다|생각된다|보여진다|않을까 한다)", 0.5, 1,
     "근거가 있으면 단정하고, 없으면 '미확인'이라고 쓴다. 추론이면 [추정] 표시 뒤에 단정문으로"),
    ("translationese", "번역투 조사·동사",
     r"(에 대해(서)?|에 대한|을 통해|를 통해|에 있어(서)?|와 관련(하여|된)|과 관련(하여|된)|에 기반(하여|한)|을 가지고 있|를 가지고 있|되어지|에 의해(서)?)", 1.5, 3,
     "'~를 통해 측정' → '~로 측정', '~에 대해 논의' → '~를 논의', '되어진다' → '된다'"),
    ("cliche", "상투적 맺음·과장 어휘",
     # 과장 어휘(혁신적·획기적·완벽한·놀라운·압도적 등)도 여기서 센다 — 홍보 영상·카드 문구(make-video-2d)가 주로 걸린다
     r"(결론적으로|요약하자면|요약하면|종합하면|종합적으로|정리하자면|시사하는 바가 크|라고 할 수 있|중요한 역할을|핵심적인|혁신적(?:인|으로)|획기적(?:인|으로)|효과적으로|다양한|원활한|원활하게|극대화|최적화된|강력한|완벽(?:한|하게)|놀라운|놀랍(?:게|도록)|압도적(?:인|으로)|역대급|한눈에|살펴보겠습니다|알아보겠습니다|에 대해 알아보|마무리하며)", 1.0, 2,
     "빼거나 구체적인 숫자·사례로 바꾼다"),
    ("neg-parallel", "'A가 아니라 B' 대구 반복",
     r"(단순히[^.\n]{0,30}(아니라|넘어)|뿐만 아니라|그치지 않고|이 아니라[^.\n]{0,20}(입니다|이다))", 0.6, 2,
     "한 글에 한두 번까지. 나머지는 바로 B를 말한다"),
    ("em-dash", "줄표(—) 과다",
     r"—|(?<!\d)\s?–\s?(?!\d)| -- ", 1.0, 3,
     "쉼표·괄호·문장 나누기로 바꾼다. 한국어 문서에서 줄표는 드물다"),
    ("bold", "볼드 과다",
     r"\*\*[^*\n]{1,80}\*\*|<(b|strong)>", 1.0, 4,
     "한 절에 한두 곳만. 목록 머리마다 볼드 라벨을 달지 않는다"),
    ("corner-quote", "낫표·겹화살괄호(「」«») 과다",
     r"[「」«»『』]", 2.0, 6,
     "따옴표 하나로 통일한다(인용 \"\", 강조 '')"),
    ("circled-num", "원문자 번호(①②) 과다",
     r"[①-⑳⑴-⒇]", 1.0, 4,
     "본문 목록은 1. 2. 로, 문장 안에서는 번호 없이"),
    ("review-rounds", "작업 회차·과정 기록 노출",
     r"(\d+\s?차 (리뷰|조치|검토|재검증|감사)|회차별|재검증 →|→ 코드 직접 검증)", 0.3, 1,
     "회차 이력은 부록이나 변경 이력 표로. 본문은 현재 상태만"),
    ("mech-id", "기계적 문자+숫자 ID(F1·R1 등)",
     r"(?<![A-Za-z0-9_])[A-Z]\d{1,2}(?=[.:)\s·]|$)", 1.0, 3,
     "번호 체계는 하나(1, 2, 3…)로. 접두 글자를 섞지 않는다"),
    ("status-code", "PASS/FAIL 같은 판정 코드",
     r"\b(PASS|FAIL|SKIP|N/A)\b", 0.5, 2,
     "통과 / 문제 있음 / 확인 못 함 / 해당 없음"),
    ("anglicism", "불필요한 영어 단어 섞기",
     r"(?<![A-Za-z])(Correctness|Regression|Cleanup|Efficiency|trade-?off|baseline|scope|issue|fix|follow-?up|action item|insight|summary)(?![A-Za-z])", 1.0, 2,
     "우리말로: 정확성 / 퇴행 / 정리 / 효율 / 맞바꿈 / 기준 / 범위 / 문제 / 수정 / 후속 작업"),
    # 아래 다섯은 humanizer(blader/humanizer, MIT) 패턴 2·3·4·5·17 을 한국어 표현으로 옮긴 것(2026-12-05)
    ("closer", "한 줄 마무리(앞 내용을 되풀이해 무게만 싣는 문장)",
     r"(이것이 (바로 )?(핵심|전부|차이)(이다|입니다)|바로 (이것|이게|그게)(이다|입니다|다)\.|(이 점을|이걸|이것을) (꼭 )?(기억하|잊지 마)|곱씹어 (볼|보)|다시 (한 번 )?읽어 보(세요|라)|그게 (전부|다)(다|입니다)\.|이게 (진짜|바로) (핵심|차이|이유))", 0.3, 1,
     "지운다. 강조가 필요하면 새 사실(숫자·사례)을 더한 문장으로"),
    ("aphorism", "그럴듯한 격언(평범한 말을 숨은 진실처럼 포장)",
     r"(본질(은|적으로|이다)|진짜 (문제|질문|핵심|이유)(는|은)|결국 (중요한|남는) (것|건)은|핵심의 핵심|그 이면에는|의 언어(다|이다|입니다)\.)", 0.5, 1,
     "포장을 벗기고 구체적인 주장으로: '본질은 신뢰다' → '사용자는 화면이 예측대로 움직일 때 믿는다'"),
    ("run-up", "뜸 들이는 서두(요점 대신 요점을 예고)",
     r"((^|\n|[.!?] )자, (이제|그럼|그러면)|솔직히 (말하면|말해서)|솔직히\?|여기서 (중요한|핵심적인|주목할) (점|건|것)은|지금부터 (본격적으로|하나씩)|본격적으로 (들어가|시작해|살펴)|한번 (살펴|알아)보(자|죠)|그럼 (시작해|들어가) 보(겠습니다|죠|자))", 0.3, 1,
     "서두를 지우고 요점부터 쓴다"),
    ("strawman", "아무도 하지 않은 반박에 답하기",
     r"(오해하지 마(세요|십시오|라)|(라고|다고) 생각할 수(도)? 있(지만|겠지만)|물론 [^.\n]{0,25}(수도 있|도 중요하|도 필요하)(지만|겠지만)|라는 (말|뜻|얘기)(은|는) 아니(다|에요|입니다)|라고 말하려는 (것|게) 아니)", 0.3, 1,
     "방어 문장을 지운다. 그 안에 실제 주장이 있으면 그 주장만 쓴다"),
    ("authority", "출처 없는 권위 빌리기",
     r"(전문가들(은|이|에 따르면|의 의견)|업계에서는|업계 (관계자|전문가)들?(은|에 따르면)|일각에서는|입을 모은다|흔히들|널리 알려져 있)", 0.3, 1,
     "누가 어디서 말했는지 이름·출처를 쓰거나, 근거 없이는 지운다"),
]

# 같은 낱말로 시작하는 문장이 3개 이상 이어지면 S3(참고) — humanizer 패턴 7. 목록 줄은 빼고 센다
SAME_OPEN_RUN = 3

# --compare: 다시 쓴 글이 원본의 사실을 잃지 않았는가(R_Writing_Style 6절 감시자)
FACT_NUM = re.compile(r"(?<![0-9A-Za-z_.])\d[\d,]*(?:\.\d+)?")  # \w 는 한글·일본어도 낱말로 쳐서 "が5,000"의 5를 놓친다
FACT_QUOTE = re.compile(r"[\"“「『]([^\"”」』\n]{2,60})[\"”」』]")
FACT_LATIN = re.compile(r"https?://\S+|(?<![\w/])(?=[A-Za-z0-9_./-]*[A-Z0-9_./])[A-Za-z][A-Za-z0-9_./-]{1,}")
LIST_MARK = re.compile(r"^\s*(\d+[.)]|[-*•])\s+", re.M)

HAN = re.compile(r"[一-鿿]")
HANGUL = re.compile(r"[가-힣]")
HAN_RUN = re.compile(r"[一-鿿]+")
# 언어 선택지처럼 원래 글자로 써야 하는 이름
HAN_OK = {"日本語", "中文", "简体中文", "繁體中文", "简体", "繁體"}


# ---------------------------------------------------------------- 읽기
class Unreadable(Exception):
    pass


def strip_html(t: str) -> str:
    t = re.sub(r"<(style|script)\b.*?</\1>", " ", t, flags=re.S | re.I)
    # <b>/<strong> 는 볼드 규칙이 세도록 표식으로 남긴다
    t = re.sub(r"<(b|strong)\b[^>]*>", "<b>", t, flags=re.I)
    t = re.sub(r"<br\s*/?>|</(p|div|li|h\d|tr|td|th|section)>", "\n", t, flags=re.I)
    t = re.sub(r"<(?!b>)[^>]+>", " ", t)
    return htmlmod.unescape(t)


def strip_markdown_code(t: str) -> str:
    # 코드 블록·인라인 코드는 식별자라 검사하지 않는다(줄 수는 유지)
    t = re.sub(r"```.*?```", lambda m: "\n" * m.group(0).count("\n"), t, flags=re.S)
    t = re.sub(r"`[^`\n]+`", " ", t)
    return t


def zip_text(path: Path) -> str:
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise Unreadable(f"zip 아님: {e}")
    names = z.namelist()
    ext = path.suffix.lower()
    if ext == ".docx":
        parts = [n for n in names if re.match(r"word/(document|footnotes|endnotes|header\d*|footer\d*)\.xml$", n)]
    elif ext == ".pptx":
        parts = sorted([n for n in names if re.match(r"ppt/(slides/slide|notesSlides/notesSlide)\d+\.xml$", n)],
                       key=lambda s: int(re.findall(r"\d+", s)[-1]))
    else:  # xlsx
        parts = [n for n in names if n == "xl/sharedStrings.xml" or n.startswith("xl/comments")]
    out = []
    for n in parts:
        x = z.read(n).decode("utf-8", "replace")
        x = re.sub(r"</(w:p|a:p|si)>", "\n", x)
        # 볼드는 docx 본문만 센다(슬라이드·표의 굵은 제목·머리행은 양식이라 세지 않는다)
        if ext == ".docx":
            x = re.sub(r"<w:b/>", "<b>", x)
        x = re.sub(r"<(?!b>)[^>]+>", "", x)
        out.append(htmlmod.unescape(x))
    return "\n".join(out)


def read_text(path: Path) -> str:
    if not path.is_file():
        raise Unreadable("파일 없음")
    ext = path.suffix.lower()
    if ext in (".md", ".markdown", ".txt"):
        return strip_markdown_code(path.read_text("utf-8", errors="replace"))
    if ext in (".html", ".htm"):
        return strip_html(path.read_text("utf-8", errors="replace"))
    if ext == ".pdf":
        exe = shutil.which("pdftotext")
        if not exe:
            raise Unreadable("pdftotext 없음")
        r = subprocess.run([exe, "-enc", "UTF-8", str(path), "-"], capture_output=True, timeout=120)
        if r.returncode != 0:
            raise Unreadable(f"pdftotext 실패({r.returncode})")
        return r.stdout.decode("utf-8", "replace")
    if ext in (".docx", ".pptx", ".xlsx"):
        return zip_text(path)
    raise Unreadable(f"지원하지 않는 형식 {ext}")


# ---------------------------------------------------------------- 검사
def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def check(text: str, profile: str, allow: set[str], skip: set[str] = frozenset()) -> dict:
    findings = []
    chars = len(re.sub(r"\s", "", text))
    if chars < 50:
        raise Unreadable(f"글자가 {chars}자뿐 — 스캔 PDF·빈 파일일 수 있다")

    hangul_all = len(HANGUL.findall(text))
    letters = len(re.findall(r"[A-Za-z\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7A3]", text))
    if letters and hangul_all / letters < 0.3:
        raise Unreadable("한국어 문서가 아님(한글 비율 %.0f%%) — 이 검사기는 한국어 전용" % (100 * hangul_all / letters))

    def allowed(s: str) -> bool:
        return s.strip().lower() in allow

    s1 = S1_RULES if profile == "external" else [r for r in S1_RULES if r[0] in ("chat-footer", "placeholder", "ai-meta")]
    s1 = [r for r in s1 if r[0] not in skip]
    for rid, desc, pat, fix in s1:
        for m in re.finditer(pat, text, flags=re.I if rid in ("tool-terms", "ai-meta") else 0):
            if allowed(m.group(0)):
                continue
            findings.append({"sev": "S1", "rule": rid, "desc": desc, "line": line_of(text, m.start()),
                             "match": m.group(0), "fix": fix})

    # 한자 섞기 — 한글이 주인 글에서만(일·중 문서는 건너뜀)
    hangul, han = len(HANGUL.findall(text)), len(HAN.findall(text))
    if profile == "external" and "hanja" not in skip and hangul > 0 and hangul >= 5 * max(han, 1):
        for m in HAN_RUN.finditer(text):
            if m.group(0) not in HAN_OK and not allowed(m.group(0)):
                findings.append({"sev": "S1", "rule": "hanja", "desc": "한자 섞기(예: 死코드)",
                                 "line": line_of(text, m.start()), "match": m.group(0),
                                 "fix": "한글로: 死코드 → 쓰이지 않는 코드"})

    counts = {}
    # internal 은 대화 꼬리말·자리표시·AI 상투구만 본다(내부 기록의 문체는 자유)
    s2 = [] if profile == "internal" else [r for r in S2_RULES if r[0] not in skip]
    for rid, desc, pat, per_1k, min_count, fix in s2:
        hits = [m for m in re.finditer(pat, text) if not allowed(m.group(0))]
        limit = max(min_count, round(per_1k * chars / 1000))
        counts[rid] = {"count": len(hits), "limit": limit}
        if len(hits) > limit:
            sample = sorted({h.group(0) for h in hits})[:6]
            findings.append({"sev": "S2", "rule": rid, "desc": desc,
                             "line": line_of(text, hits[0].start()),
                             "match": f"{len(hits)}회(한도 {limit}) 예: {', '.join(sample)}", "fix": fix})

    # S3 — 문장 길이 균일성(참고)
    sents = [s for s in re.split(r"(?<=[.!?。])\s+|(?<=다\.)|\n+", text) if len(s.strip()) >= 8]
    note = None
    if profile == "external" and len(sents) >= 15:
        lens = [len(s.strip()) for s in sents]
        cv = statistics.pstdev(lens) / max(statistics.mean(lens), 1)
        note = round(cv, 2)
        if cv < 0.35:
            findings.append({"sev": "S3", "rule": "rhythm", "desc": "문장 길이가 너무 고르다(참고)",
                             "line": 1, "match": f"변동계수 {cv:.2f}",
                             "fix": "짧은 문장과 긴 문장을 섞는다"})

    # S3 — 같은 낱말로 시작하는 문장이 이어진다(참고)
    if profile == "external" and "same-open" not in skip:
        prose = "\n".join(l for l in text.splitlines() if not LIST_MARK.match(l) and not l.lstrip().startswith(("#", "|")))
        # 첫 낱말이 한글이고 '…다.'·'…요.'로 끝나는 진짜 문장만 센다(인용 >·가운뎃점·머리표·숫자·표 줄 제외)
        firsts = [s.split()[0] for s in (x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", prose))
                  if re.match(r"[가-힣]+\s", s) and re.search(r"[다요]\.$", s) and len(s.split()) >= 3]
        run, prev = 1, None
        for w in firsts:
            run = run + 1 if w == prev else 1
            prev = w
            if run == SAME_OPEN_RUN:
                findings.append({"sev": "S3", "rule": "same-open", "desc": "같은 낱말로 시작하는 문장이 이어진다(참고)",
                                 "line": line_of(text, text.find(w)), "match": f"'{w}' {SAME_OPEN_RUN}번 연속",
                                 "fix": "시작을 바꾸거나 문장을 합친다"})
    return {"chars": chars, "findings": findings, "counts": counts, "sentence_cv": note}


def facts(text: str) -> set[str]:
    """다시 쓰기에서 잃으면 안 되는 것: 숫자·인용·영문 고유명(대문자·숫자·경로가 든 것)·주소."""
    body = LIST_MARK.sub("", text)
    out = {m.group(0).replace(",", "").rstrip(".") for m in FACT_NUM.finditer(body)}
    out |= {"“" + m.group(1).strip() for m in FACT_QUOTE.finditer(body)}
    for m in FACT_LATIN.finditer(body):
        t = m.group(0).rstrip(".,/-")
        if t.startswith("http") or re.search(r"[A-Z0-9_]|\w[./]\w", t):
            out.add(t)
    return {f for f in out if f}


def compare(orig: str, new: str, allow: set[str]) -> list[dict]:
    """원본에 있던 사실이 다시 쓴 글에 남았는지. 표현을 바꾸는 것은 괜찮고, 사실이 빠지면 S1."""
    flat = new.replace(",", "")
    lost = []
    for f in sorted(facts(orig)):
        if f.lstrip("“").lower() in allow:
            continue
        if f.startswith("“"):
            ok = f[1:] in new
        elif re.fullmatch(r"\d+(\.\d+)?", f):
            ok = re.search(rf"(?<![\d.]){re.escape(f)}(?![\d])", flat) is not None
        else:
            ok = f in new
        if not ok:
            lost.append(f.lstrip("“"))
    if not lost:
        return []
    return [{"sev": "S1", "rule": "fact-lost", "desc": "원본의 숫자·인용·이름이 다시 쓴 글에서 사라짐",
             "line": 1, "match": ", ".join(lost[:12]) + (f" 외 {len(lost) - 12}개" if len(lost) > 12 else ""),
             "fix": "빠진 사실을 되살린다. 일부러 뺀 것이면 --allow 로 밝힌다"}]


def selftest() -> int:
    def rules(t: str) -> set[str]:
        return {x["rule"] for x in check(t * 3, "external", set())["findings"]}
    pad = "사용자는 버튼을 눌러 기록을 저장한다. 저장한 기록은 목록 화면에서 다시 연다. "
    assert "closer" in rules(pad + "이것이 바로 핵심입니다. "), "closer"
    assert "aphorism" in rules(pad + "진짜 문제는 신뢰다. "), "aphorism"
    assert "run-up" in rules(pad + "자, 이제 시작한다. "), "run-up"
    assert "strawman" in rules(pad + "오해하지 마세요. "), "strawman"
    assert "authority" in rules(pad + "전문가들은 이 방식을 권한다. "), "authority"
    assert not ({"closer", "aphorism", "run-up", "strawman", "authority"} & rules(pad)), "깨끗한 글은 통과"
    assert "same-open" in rules("앱은 빠르게 켜진다. 앱은 기록을 남긴다. 앱은 알림을 보낸다. "), "same-open"
    assert compare("累計が5,000円", "累計が5000円", set()) == [], "한글·일본어 바로 뒤 숫자"
    o = "SRAY v0.7.3 에서 1,200건 중 13건이 실패했다. 설정은 \"재시도 3회\"다. 자세한 것은 https://x.io/a 참고."
    assert compare(o, "SRAY v0.7.3: 1200건 가운데 13건 실패. 설정은 '재시도 3회'. https://x.io/a 참고.", set()) == [], "같은 사실"
    lost = compare(o, "SRAY 에서 일부가 실패했다.", set())[0]["match"]
    assert all(k in lost for k in ("v0.7.3", "1200", "13", "재시도 3회", "https://x.io/a")), lost
    assert compare(o, "일부가 실패했다.", {"sray", "v0.7.3", "1200", "13", "3", "재시도 3회", "https://x.io/a"}) == [], "allow"
    print("selftest 통과")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--profile", choices=["external", "internal"], default="external",
                    help="external(기본): 고객·독자에게 가는 문서 / internal: 내부 기록 — 꼬리말·자리표시·AI 상투구만 S1")
    ap.add_argument("--allow", default="", help="허용할 낱말(쉼표로 구분). 예: 'PASS,FAIL' — 그 분야 표준 용어일 때만")
    ap.add_argument("--skip", default="", help="끌 규칙 id(쉼표 구분). 예: 버튼 이름을 굵게 쓰는 안내서는 'bold'")
    ap.add_argument("--compare", metavar="원본",
                    help="다시 쓰기 전 원본. 숫자·인용·영문 이름·주소가 결과 파일에서 사라지면 위반(파일 하나만)")
    ap.add_argument("--selftest", action="store_true", help="규칙·비교 기능 자체 시험")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.files:
        ap.error("파일을 하나 이상 준다")
    if a.compare and len(a.files) != 1:
        ap.error("--compare 는 결과 파일 하나와 쓴다")
    allow = {w.strip().lower() for w in a.allow.split(",") if w.strip()}
    skip = {w.strip() for w in a.skip.split(",") if w.strip()}

    results, any_violation, any_unknown = [], False, False
    for f in a.files:
        p = Path(f)
        try:
            text = read_text(p)
            r = check(text, a.profile, allow, skip)
            if a.compare:
                r["findings"] += compare(read_text(Path(a.compare)), text, allow)
            viol = any(x["sev"] in ("S1", "S2") for x in r["findings"])
            r.update(file=str(p), status="위반" if viol else "통과")
            any_violation |= viol
        except Unreadable as e:
            r = {"file": str(p), "status": "모름", "reason": str(e), "findings": []}
            any_unknown = True
        results.append(r)

    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for r in results:
            if r["status"] == "모름":
                print(f"[모름] {r['file']} — {r['reason']}")
                continue
            s1 = sum(x["sev"] == "S1" for x in r["findings"])
            s2 = sum(x["sev"] == "S2" for x in r["findings"])
            print(f"[{r['status']}] {r['file']} — {r['chars']}자 · S1 {s1}건 · S2 {s2}종")
            for x in r["findings"]:
                print(f"  {x['sev']} {r['file']}:{x['line']} {x['desc']}: '{x['match']}'")
                print(f"       → {x['fix']}")
    return 1 if any_violation else (2 if any_unknown else 0)


if __name__ == "__main__":
    sys.exit(main())
