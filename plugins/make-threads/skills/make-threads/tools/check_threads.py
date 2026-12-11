#!/usr/bin/env python3
"""쓰레드 글 검사 — 올리기 전에 «쓰레드가 받아 주는가 · 브랜드 금지를 지켰는가»를 본다.

사용
  python3 check_threads.py <글.md> [--forbid "말1|말2"]   # 글 파일: 타래면 줄 하나에 '---' 로 글을 나눈다
  python3 check_threads.py --selftest
판정(종료코드): 0 통과 · 1 위반 · 3 모름(파일을 못 읽음)
보는 것
  - 글 하나 500자(Meta: 이모지는 UTF-8 바이트 수만큼 센다) · 빈 글 금지 · 타래 80개까지(Metricool)
  - 링크 5개까지(2025-12-22 부터 넘으면 실패) · 주제 태그 글당 1개 · 태그 1~50자, '.' '&' 금지
  - 막연한 참여 부탁(«댓글로 알려줘»·«피드백 줘» 류) — 브랜드 금지 · 마지막 글의 질문은 하나까지
    (Earthquakeham 2026-12-05: 글 내용에 대한 구체적인 고르는 질문 하나는 허용)
  - --forbid 로 받은 브랜드 금지 낱말
근거: developers.facebook.com/documentation/threads/posts · help.metricool.com «Schedule and post on Threads» (2026-12-05 읽음)
"""
from __future__ import annotations

import re
import sys
import unicodedata

LIMIT, MAX_POSTS, MAX_LINKS = 500, 80, 5
URL = re.compile(r"https?://\S+|\b[\w-]+\.(?:com|net|org|io|kr|co|app|dev|me|ai)(?:/\S*)?", re.I)
TAG = re.compile(r"(?<![\w&#])#([^\s.&@!?,;:#]+)")
CTA = re.compile(r"댓글(로|에)\s*(알려|남겨|달아|적어)|좋아요\s*(눌러|부탁)|팔로우\s*(해|부탁|하면)|공유\s*(해\s*줘|부탁)|저장\s*(해\s*둬|해\s*줘)|여러분(은|의)\s*생각은|(의견|피드백)\s*(좀\s*)?(줘|부탁|주세요)|어떻게\s*생각해")
QUESTION = re.compile(r"[^.!?\n]*\?")  # 마지막 글의 질문 문장 — 구체 질문 하나만 허용(브랜드 규칙 2026-12-05)


def is_emoji(ch: str) -> bool:
    o = ord(ch)
    return (unicodedata.category(ch) == "So" or 0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF
            or o in (0x200D, 0xFE0F) or 0x1F1E6 <= o <= 0x1F1FF)


def length(text: str) -> int:
    """쓰레드가 세는 길이: 이모지(와 잇는 문자)는 UTF-8 바이트 수, 나머지는 한 글자."""
    return sum(len(ch.encode()) if is_emoji(ch) else 1 for ch in text)


def split_posts(doc: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?m)^\s*---\s*$", doc)]


def check(doc: str, forbid: list[str]) -> list[str]:
    posts, bad = split_posts(doc), []
    if len(posts) > MAX_POSTS:
        bad.append(f"타래 {len(posts)}개 — {MAX_POSTS}개까지")
    for i, p in enumerate(posts, 1):
        n = length(p)
        if not p:
            bad.append(f"{i}번 글이 비었다")
        if n > LIMIT:
            bad.append(f"{i}번 글 {n}자 — {LIMIT}자까지(이모지는 바이트로 센다)")
        links = {u.rstrip(".,)") for u in URL.findall(p)}
        if len(links) > MAX_LINKS:
            bad.append(f"{i}번 글 링크 {len(links)}개 — {MAX_LINKS}개까지")
        tags = TAG.findall(p)
        if len(tags) > 1:
            bad.append(f"{i}번 글 주제 태그 {len(tags)}개({', '.join(tags)}) — 글당 1개")
        for t in tags:
            if len(t) > 50:
                bad.append(f"{i}번 글 태그 '{t[:20]}…' {len(t)}자 — 50자까지")
        if m := CTA.search(p):
            bad.append(f"{i}번 글 참여 유도 문장: «{m.group(0)}» — 브랜드 금지")
        for w in forbid:
            if w and w in p:
                bad.append(f"{i}번 글 금지 낱말: «{w}»")
    last_q = QUESTION.findall(posts[-1]) if posts else []
    if len(last_q) > 1:
        bad.append(f"마지막 글 질문 {len(last_q)}개 — 구체적인 고르는 질문 하나만")
    return bad


def selftest() -> int:
    assert length("가나다") == 3 and length("👍") == 4 and length("a👍b") == 6
    assert check("짧은 글", []) == []
    assert any("500자" in b for b in check("가" * 501, []))
    assert check("가" * 500, []) == []
    assert any("바이트" in b for b in check("가" * 497 + "👍", []))
    assert any("태그" in b for b in check("#하나 #둘", []))
    assert check("#하나만 써", []) == [] and check("C# 이야기 & #태그", []) == []
    assert any("링크" in b for b in check(" ".join(f"https://a{i}.com" for i in range(6)), []))
    assert any("참여 유도" in b for b in check("어땠어? 댓글로 알려줘", []))
    assert check("오늘 막힌 곳은 여기였어.", []) == []
    assert check("캡처한 화면, 남겨 둬, 바로 지워?", []) == []
    assert any("질문 2개" in b for b in check("이거 어때? 저건 어때?", []))
    assert any("참여 유도" in b for b in check("써 보고 피드백 줘", []))
    assert check("첫 글이 궁금하지?\n---\n너라면 A야, B야?", []) == []
    assert any("금지 낱말" in b for b in check("월 천만 원 벌었어", ["천만 원"]))
    assert len(split_posts("첫 글\n---\n둘째 글")) == 2
    assert any("비었다" in b for b in check("첫 글\n---\n", []))
    print("selftest 통과")
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    if not a:
        print(__doc__)
        return 3
    forbid = a[a.index("--forbid") + 1].split("|") if "--forbid" in a else []
    try:
        doc = open(a[0], encoding="utf8").read()
    except OSError as e:
        print(f"모름: {e}")
        return 3
    bad = check(doc, forbid)
    posts = split_posts(doc)
    print(f"글 {len(posts)}개 · 길이 {', '.join(str(length(p)) for p in posts)}자")
    for b in bad:
        print("✗", b)
    print("통과" if not bad else f"위반 {len(bad)}건")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
