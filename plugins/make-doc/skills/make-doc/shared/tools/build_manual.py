#!/usr/bin/env python3
"""매뉴얼 PPTX 빌더 — JSON 스펙 + PPT 템플릿 → 언어별 슬라이드 매뉴얼.

`/manual` 커맨드가 호출한다. 사람이 직접 실행할 일은 없다.

    python3 ${CLAUDE_SKILL_DIR}/shared/tools/build_manual.py <spec.json>

**산출은 PPTX 하나뿐이다.** 스크린샷은 슬라이드에 내장되므로 원본 이미지를 지워도
문서는 온전하다 — 이 성질이 "사용한 사진의 흔적을 남기지 않는다"는 요구를 성립시킨다.

## 템플릿 사정 (2026-08-09 실측 — `<작업 폴더>/assets/reference_manual.pptx`)

레이아웃에 **플레이스홀더가 하나도 없다.** 전부 배경 그림·장식선·`Confidential`
표식 같은 도형뿐이라, 텍스트는 빈 자리에 직접 얹어야 한다. 그래서 좌표를 상수로
고정했다 — 템플릿을 바꾸면 이 값들을 다시 재야 한다.

    슬라이드      10.00 x 5.625 in (16:9)
    본문 레이아웃  [4] 标题和内容 — 좌상단 세로 강조선(0.43,0.29) ·
                  하단 가로줄(y 5.29) · 우하단 로고(8.75~9.99) · 좌하단 `Confidential`
    안전 영역     x 0.62~9.38 · y 0.22~5.10

## 디자인 규칙 (2026-08-09 개정 — 첫 판이 조악해서 다시 잡았다)

- **표는 기본 스타일을 쓰지 않는다.** python-pptx 가 그대로 두면 Office 기본
  파란 줄무늬 표가 나온다. 스타일을 무지(無地)로 바꾸고 머리행만 짙게, 본문은
  가로 실선 하나로만 나눈다. 세로줄은 긋지 않는다.
- **열 너비를 내용에 맞춘다.** 균등 분할하면 「위치」 열이 「주요 변경 내용」과
  같은 폭을 차지해 표가 무너진다.
- **색 막대를 쓰지 않는다.** 제목 밑줄·좌측 강조 스트라이프는 자동 생성 티가 가장
  많이 나는 장식이다. 구분이 필요하면 배경 색조로만 한다.
- **글자 크기 대비를 준다.** 제목 24pt · 본문 13pt · 표 11pt · 캡션 10pt.
- **간격은 한 가지만 쓴다.** 블록 사이 0.18in 고정.
- **그림이 있는 절은 2단**(왼쪽 그림 · 오른쪽 글)으로 놓는다. 세로로만 쌓으면
  화면 절반이 비고 글이 아래로 밀린다.

## 문서 구조 (사용자 확정 2026-08-09)

    1p  표지               프로젝트 제목 · 매뉴얼 버전 · 작성 날짜 · 작성자
    2p~ Revision History   매뉴얼 버전 기준 각 구성요소 버전 + 변경 요약 + **페이지 번호**
    그 뒤 종류별 표준 목차 순서대로

한 항목이 한 장에 안 들어가면 자동으로 쪼개고 제목에 `(1/3)` 을 붙인다.
PPT는 넘친 글이 다음 장으로 흘러가지 않으므로 **미리 재서** 나눈다.

스펙 스키마는 README 대신 여기를 본다:

    {
      "project": "MyCompany", "manual_version": "v1.2",
      "author": "MyCompany", "date": "2026-08-09",
      "template": "<선택 — 기본 <작업 폴더>/assets/reference_manual.pptx>",
      "out_dir": "<abs>", "shots_dir": "<abs>",        # <shots_dir>/<lang>/<file>
      "components": [{"name": "웹", "repo": "Web_Example", "version": "v0.8.0"}],
      "revisions": [{"manual": "v1.2", "versions": {"웹": "v0.8.0"},
                     "summary": "…", "refs": ["login"]}],   # refs = 절 id → 페이지
      # langs[<lang>].labels 로 고정 문구를 갈아끼운다(생략하면 DEFAULT_LABELS).
      #   {"note": "注意点", "rev_title": "改訂履歴", "rev_manual": "マニュアル",
      #    "rev_summary": "主な変更内容", "rev_location": "掲載"}
      "docs": [{"kind": "user-guide", "langs": {"ko": {"title": "사용자 매뉴얼",
        "chapters": [{"id": "…", "heading": "…", "body": "…",
                      "sections": [{"id": "login", "heading": "로그인", "body": "…",
                                    "shots": [{"file": "01.png", "caption": "…"}],
                                    "note": "…", "sources": ["src/**"]}]}]}}}]
    }

본문 문법은 문단 · `- 목록` · `1. 번호` · `| 표 |` 뿐이다.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.oxml.ns import qn
    from pptx.util import Emu, Inches, Pt
except ImportError:
    sys.exit("python-pptx 가 필요하다: python3 -m pip install python-pptx")

# ───────────────────────────────────────────────── 템플릿·서체·색 (실측 고정값)

DEFAULT_TEMPLATE = Path.home() / "coding/assets/reference_manual.pptx"
LAYOUT_COVER, LAYOUT_BODY = 0, 4

INK = RGBColor(0x01, 0x09, 0x1A)          # 표지 제목에서 딴 기준색
MUTED = RGBColor(0x6B, 0x6F, 0x76)
HAIR = RGBColor(0xDF, 0xE2, 0xE6)         # 표 가로 실선
TINT = RGBColor(0xF4, 0xF6, 0xF8)         # 주의 블록 배경
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_TITLE, FONT_BODY, FONT_EA = "Orbitron Black", "Overpass", "Apple SD Gothic Neo"

BODY_L, BODY_T = 0.62, 1.16               # 본문 시작 (inch)
BODY_W, BODY_H = 8.76, 3.94
KICKER_T, KICKER_H = 0.22, 0.20         # 상위 항목(회색 작은 글씨)
TITLE_T = KICKER_T + KICKER_H + 0.02    # 제목 — 상자가 겹치면 뷰어가 글자를 밀어낸다

GAP = 0.18                                # 블록 사이 간격 — 한 값만 쓴다
LINE_SPACING = 1.2                        # 줄간격 (렌더 실측으로 맞춘 값)
PT_TITLE, PT_BODY, PT_TABLE, PT_CAP, PT_KICKER = 24, 11, 10, 9, 10.5
"""글자 크기는 **네 단계로 벌려 둔다** — 제목 24 · 본문 11 · 표 10 · 캡션 9.

본문을 11 로 내리면 표(옛 11)와 같아져 위계가 사라지므로 표도 함께 내렸다.
작게 잡는 대신 **설명을 길게 쓴다** — 슬라이드가 반쯤 빈 채로 넘어가는 것이
글자가 작은 것보다 훨씬 허전하다."""

PT_PAGENO = 14                            # 쪽번호 — 본문보다 크게 잡아 멀리서도 읽힌다
PAGE_RULE_Y = 5.29                        # 하단 장식줄. 쪽번호는 이 줄 **아래**
PAGENO_W = 1.60                           # 쪽번호 상자 폭. 슬라이드 가로 **가운데**에 놓는다

GUTTER = 0.34                             # 그림 열과 글 열 사이
IMG_SLOT_WIDE = 4.20                      # 가로 화면(웹 캡처) — 그림 열 폭
IMG_SLOT_TALL = 2.40                      # 세로 화면(앱 캡처) — 그림 열 폭
IMG_MAX_H = 3.80                          # 두 틀 공통 높이 상한
COL_TXT_W = BODY_W - IMG_SLOT_WIDE - GUTTER   # 기본(가로) 글 열
"""**그림 크기는 절마다 달라지지 않는다.**

앞선 판은 「한 장에 우겨넣기」 위해 그림 폭을 3.55→3.10→2.70→2.30 으로 줄였다.
그 결과 장을 넘길 때마다 그림이 커졌다 작아졌다 해서 문서가 들쭉날쭉해 보였다.
지금은 **자산의 방향으로만** 틀이 갈리고, 같은 방향이면 언제나 같은 크기다.

    가로(비율<1)  그림 열 4.20 · 글 열 4.22   ← 웹 캡처 1512x804
    세로(비율≥1)  그림 열 2.40 · 글 열 6.02   ← 앱 캡처 891x2000

세로를 4.20 슬롯에 넣지 않는 이유는 **높이가 먼저 걸리기** 때문이다. 비율 2.24
에서는 폭 1.70 만 돼도 높이가 3.80 을 채운다 — 슬롯만 넓히면 그림은 그대로인 채
좌우로 2.5in 가 빌 뿐이다. 안 들어가면 그림을 줄이지 말고 **장을 나눈다.**
"""

NO_STYLE = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"   # No Style, No Grid

DEFAULT_LABELS = {
    "note": "알아두기",            # 강조 상자 머리말
    "rev_manual": "매뉴얼",         # Revision History 표 머리 — 매뉴얼 버전 열
    "rev_summary": "주요 변경 내용",
    "rev_location": "위치",
}
"""화면에 찍히는 고정 문구. **언어별로 갈아끼울 수 있어야 한다.**

빌더가 한국어를 박아 두면 일본어판에도 그대로 나온다 — 본문은 번역돼 있는데
강조 상자 머리말만 「알아두기」인 상태가 된다. 그래서 `doc.langs[<lang>].labels`
로 덮어쓸 수 있게 열어 두고, 안 주면 위 기본값을 쓴다(종전과 같은 결과).
"""

KINDS = {
    "user-guide": "사용자 매뉴얼",
    "admin-guide": "관리자·운영 매뉴얼",
    "tester-guide": "테스터 가이드",
    "deploy-guide": "설치·배포 문서",
}


# ──────────────────────────────────────────────────────────── 치수 계산 도우미

def char_w(pt: float) -> float:
    """한글 한 글자 폭(inch). 전각이라 글자 크기와 거의 같다."""
    return pt / 72 * 0.98


def chars_per(width_in: float, pt: float) -> int:
    return max(6, int(width_in / char_w(pt)))


def line_h(pt: float) -> float:
    """한 줄 높이(inch).

    **파워포인트 기준으로 재야 한다.** 줄간격 1.2 는 *글자 크기의 1.2배*가 아니라
    「한 줄(≈글자 크기×1.2)」의 1.2배다. 이걸 글자 크기×1.2 로 잡았다가 5장에서
    글이 하단 장식선을 넘어 슬라이드 밖으로 흘러넘쳤다(2026-08-09 렌더 확인).
    """
    return pt / 72 * LINE_SPACING * 1.2


def wrapped(text: str, width_in: float, pt: float) -> int:
    return max(1, -(-len(text) // chars_per(width_in, pt)))


# ────────────────────────────────────────────────────────────── 저수준 도우미

def set_font(run, *, size=PT_BODY, bold=False, color=INK, latin=FONT_BODY) -> None:
    """한글이 깨지지 않도록 **동아시아 서체를 따로** 지정한다.

    python-pptx 의 `font.name` 은 latin 만 건드린다. 한글은 `ea` 속성이라
    이걸 안 넣으면 뷰어가 제멋대로 폰트를 골라 자간이 무너진다.
    """
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = latin
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    for tag in ("ea", "cs"):
        rPr.append(rPr.makeelement(qn(f"a:{tag}"), {"typeface": FONT_EA}))


def textbox(slide, l, t, w, h, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    return tf


def bullet(paragraph, marker: str | None) -> None:
    """진짜 글머리표를 넣는다.

    본문에 `•` 를 글자로 박으면 **줄이 넘어갈 때 둘째 줄이 왼쪽 끝까지 밀린다.**
    내어쓰기(`marL`+음수 `indent`)를 줘야 둘째 줄이 글자 아래로 정렬된다.
    """
    pPr = paragraph._p.get_or_add_pPr()
    hang = int(Inches(0.24))
    pPr.set("marL", str(hang))
    pPr.set("indent", str(-hang))
    if marker is None:
        pPr.append(pPr.makeelement(qn("a:buNone"), {}))
        return
    pPr.append(pPr.makeelement(qn("a:buFont"), {"typeface": "Arial"}))
    if marker == "•":
        pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "•"}))
    else:
        pPr.append(pPr.makeelement(qn("a:buAutoNum"), {"type": "arabicPeriod"}))


def drop_all_slides(prs) -> None:
    """템플릿에 딸려온 예시 슬라이드를 전부 걷어낸다."""
    lst = prs.slides._sldIdLst
    for sld in list(lst):
        rId = sld.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        prs.part.drop_rel(rId)
        lst.remove(sld)


def prune_layouts(prs, keep: set[int]) -> None:
    """쓰지 않는 슬라이드 레이아웃을 떼어낸다.

    **파일 크기의 대부분이 여기서 온다.** 레이아웃마다 전면 배경 사진이 붙어 있어,
    두 개만 쓰는데도 여섯 개분(18MB)이 통째로 따라온다. 관계를 끊으면 저장할 때
    그 파트와 이미지가 함께 빠진다(실측 17MB → 3MB).

    **슬라이드를 다 만든 뒤에 부른다** — 먼저 부르면 레이아웃 번호가 밀려
    `LAYOUT_BODY` 가 엉뚱한 것을 가리킨다.
    """
    for master in prs.slide_masters:
        lst = master._element.sldLayoutIdLst
        for i, el in reversed(list(enumerate(lst))):
            if i in keep:
                continue
            master.part.drop_rel(el.get(qn("r:id")))
            lst.remove(el)


def strip_table_style(table) -> None:
    """Office 기본 표 스타일(파란 줄무늬)을 끈다."""
    tblPr = table._tbl.tblPr
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")
    for el in tblPr.findall(qn("a:tableStyleId")):
        tblPr.remove(el)
    sid = tblPr.makeelement(qn("a:tableStyleId"), {})
    sid.text = NO_STYLE
    tblPr.append(sid)


def cell_bottom_line(cell, color=HAIR, pt=0.75) -> None:
    """아래쪽 실선 하나만. 세로줄은 긋지 않는다 — 표가 답답해진다."""
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("a:lnB")):
        tcPr.remove(old)
    ln = tcPr.makeelement(qn("a:lnB"),
                          {"w": str(int(Pt(pt))), "cap": "flat", "cmpd": "sng", "algn": "ctr"})
    fill = ln.makeelement(qn("a:solidFill"), {})
    fill.append(fill.makeelement(qn("a:srgbClr"), {"val": f"{color}"}))
    ln.append(fill)
    tcPr.insert(0, ln)          # 선은 채우기보다 앞에 와야 스키마가 통과한다


# ─────────────────────────────────────────────────────── 본문 → 블록 → 페이지

def parse_blocks(text: str) -> list[dict]:
    blocks: list[dict] = []
    if not text:
        return blocks
    buf, items, rows = [], [], []

    def flush() -> None:
        if buf:
            blocks.append({"kind": "p", "text": " ".join(buf)}); buf.clear()
        if items:
            blocks.append({"kind": "list", "items": list(items)}); items.clear()
        if rows:
            blocks.append({"kind": "table", "rows": list(rows)}); rows.clear()

    for raw in text.strip("\n").split("\n"):
        line = raw.strip()
        if not line:
            flush(); continue
        if m := re.match(r"^[-*]\s+(.*)", line):
            if buf or rows: flush()
            items.append(("•", m.group(1)))
        elif m := re.match(r"^\d+[.)]\s+(.*)", line):
            if buf or rows: flush()
            items.append(("#", m.group(1)))
        elif line.startswith("|"):
            if buf or items: flush()
            if not re.fullmatch(r"[\s:\-|]+", line):
                rows.append([c.strip() for c in line.strip("|").split("|")])
        else:
            if items or rows: flush()
            buf.append(line)
    flush()
    return blocks


def col_widths(rows: list[list[str]], total: float) -> list[float]:
    """열 너비를 내용에 맞춘다.

    균등 분할은 표를 망가뜨리고(「위치」가 「주요 변경 내용」과 같은 폭을 먹는다),
    **짧은 표를 화면 폭까지 늘리는 것도 똑같이 흉하다.** 그래서 필요한 만큼만
    쓰고, 넘칠 때만 비례 축소한다.
    """
    cols = max(len(r) for r in rows)
    ideal = []
    for c in range(cols):
        longest = max((len(r[c]) if c < len(r) else 0) for r in rows)
        chars = max(3, min(longest, 30))
        ideal.append(chars * char_w(PT_TABLE) + 0.24)
    natural = sum(ideal)
    if natural <= total:
        return ideal                      # 필요한 만큼만
    k = total / natural                   # 넘치면 비례 축소
    return [max(0.62, w * k) for w in ideal]


def table_height(rows: list[list[str]], total: float) -> tuple[float, list[float], list[float]]:
    widths = col_widths(rows, total)
    heights = []
    for r in rows:
        lines = max((wrapped(r[c], widths[c] - 0.20, PT_TABLE) if c < len(r) else 1)
                    for c in range(len(widths)))
        heights.append(max(0.32, lines * line_h(PT_TABLE) + 0.16))
    return sum(heights), widths, heights


def caption_h(b: dict) -> float:
    """캡션 높이. **그림이 아니라 열(슬롯) 폭에 맞춰 잰다.**

    세로 캡처는 그림 자체가 1.7in 로 좁아, 그림 폭으로 재면 캡션이 서너 줄이 된다.
    캡션은 열 전체를 쓰고 가운데로 놓으므로 슬롯이 기준이다. 0.22in 로 고정해
    두었을 때는 두 줄짜리 캡션이 상자를 넘겼다(2026-08-10 실측 30·32·34·36장).
    """
    if not b.get("caption"):
        return 0.0
    return 0.06 + wrapped(b["caption"], b.get("slot", b["w"]), PT_CAP) * line_h(PT_CAP)


def block_height(b: dict, width: float) -> float:
    if b["kind"] == "p":
        return wrapped(b["text"], width, PT_BODY) * line_h(PT_BODY)
    if b["kind"] == "list":
        return sum(wrapped(t, width - 0.24, PT_BODY) * line_h(PT_BODY) + 0.04
                   for _, t in b["items"])
    if b["kind"] == "table":
        return table_height(b["rows"], width)[0]
    if b["kind"] == "image":
        return b["h"] + caption_h(b)
    if b["kind"] == "note":
        return wrapped(b["text"], width - 0.44, PT_BODY) * line_h(PT_BODY) + 0.52
    return line_h(PT_BODY)


def split_block(b: dict, avail: float, width: float):
    """`avail` 높이에 맞게 앞부분만 떼어낸다.

    **블록을 통째로만 옮기면 안 된다** — 25줄짜리 목록 한 덩이는 어느 장에도 안
    들어가 결국 한 장에 우겨넣게 된다(2026-08-09 실측 결함). 표는 머리행을 다시 붙인다.
    """
    if b["kind"] == "list":
        used, cut = 0.0, 0
        for i, (_, t) in enumerate(b["items"]):
            hh = wrapped(t, width - 0.24, PT_BODY) * line_h(PT_BODY) + 0.04
            if used + hh > avail:
                break
            used += hh; cut = i + 1
        if cut == 0:
            return None, b
        if cut >= len(b["items"]):
            return b, None
        return ({"kind": "list", "items": b["items"][:cut], "cont": True},
                {"kind": "list", "items": b["items"][cut:], "tail": True})

    if b["kind"] == "table":
        header, body = b["rows"][0], b["rows"][1:]
        _, _, heights = table_height(b["rows"], width)
        used, cut = heights[0], 0
        for i, h in enumerate(heights[1:]):
            if used + h > avail:
                break
            used += h; cut = i + 1
        if cut == 0:
            return None, b
        if cut >= len(body):
            return b, None
        return ({"kind": "table", "rows": [header] + body[:cut]},
                {"kind": "table", "rows": [header] + body[cut:]})

    if b["kind"] == "p":
        per = int(avail // line_h(PT_BODY)) * chars_per(width, PT_BODY)
        if per < chars_per(width, PT_BODY):
            return None, b
        if per >= len(b["text"]):
            return b, None
        cut = b["text"].rfind(" ", 0, per)
        cut = cut if cut > per // 2 else per
        # cont/tail 은 **이 둘이 원래 한 덩이였다**는 표시다 — 넓은 열에 다시 담을 때
        # 이것만 도로 붙인다. 표시 없이 인접만 보고 붙이면 성격이 다른 문단끼리
        # 한 덩이가 된다(2026-08-10 렌더: 설명·주의·열람범위가 한 문단이 됐다).
        return ({"kind": "p", "text": b["text"][:cut], "cont": True},
                {"kind": "p", "text": b["text"][cut:].lstrip(), "tail": True})

    return None, b


def merge_blocks(blocks: list[dict]) -> list[dict]:
    """쪼개졌던 같은 종류의 이웃을 도로 붙인다.

    좁은 단 기준으로 나눈 조각을 넓은 단에 다시 담을 때 필요하다. 안 붙이면
    한 문단이 두 덩이로 남아 사이에 간격이 생기고, 목록도 둘로 갈라진다.
    표는 붙이지 않는다 — 머리행이 가운데 끼어 있다.
    """
    out: list[dict] = []
    for b in blocks:
        prev = out[-1] if out else None
        joinable = bool(prev and prev.get("cont") and b.get("tail")
                        and prev["kind"] == b["kind"])
        if joinable and b["kind"] == "p":
            out[-1] = {"kind": "p", "text": f"{prev['text']} {b['text']}",
                       "cont": b.get("cont", False)}
        elif joinable and b["kind"] == "list":
            out[-1] = {"kind": "list", "items": prev["items"] + b["items"],
                       "cont": b.get("cont", False)}
        else:
            out.append(b)
    return out


def fill_of(page: list[dict], width: float) -> float:
    return sum(block_height(b, width) for b in page) + GAP * max(0, len(page) - 1)


def pack(blocks: list[dict], width: float, height: float) -> list[list[dict]]:
    """장수를 늘리지 않으면서 **고르게** 나눈다.

    그냥 채우면 마지막 장에 한 줄만 남는다(12·12·1). 같은 장수가 나오는 선에서
    한 장당 목표 높이를 낮춰 다시 담으면 9·8·8 처럼 고르게 퍼진다.

    **한 번만 시도해서는 부족하다.** 목표를 평균의 1.06배로 한 번 잡던 판은,
    큰 표나 강조 상자처럼 쪼갤 수 없는 덩이가 끼면 장수가 늘어나 버려 그대로
    포기했다 — 그 결과 마지막 장이 6%만 찬 슬라이드가 나왔다(2026-08-10 실측).
    그래서 여러 목표를 훑어 **가장 빈 장이 제일 덜 비는** 배치를 고른다.
    """
    base = greedy_pack(blocks, width, height)
    if len(base) <= 1:
        return base
    total = fill_of(blocks, width)
    best, best_score = base, min(fill_of(p, width) for p in base)
    for step in range(1, 41):
        target = total / len(base) * (1.0 + 0.02 * step)
        if target >= height:
            break
        alt = greedy_pack(blocks, width, target)
        if len(alt) != len(base):
            continue
        score = min(fill_of(p, width) for p in alt)
        if score > best_score:
            best, best_score = alt, score
    return best


def greedy_pack(blocks: list[dict], width: float, height: float) -> list[list[dict]]:
    pages, cur, used = [], [], 0.0
    queue = list(blocks)
    while queue:
        b = queue.pop(0)
        h = block_height(b, width)
        avail = height - used - (GAP if cur else 0)
        if h <= avail:
            cur.append(b); used += h + (GAP if len(cur) > 1 else 0)
            continue
        head, rest = split_block(b, avail, width)
        if head is not None:
            cur.append(head)
            pages.append(cur); cur, used = [], 0.0
            if rest:
                queue.insert(0, rest)
        elif cur:
            pages.append(cur); cur, used = [], 0.0
            queue.insert(0, b)
        else:
            cur.append(b); used += h
    if cur:
        pages.append(cur)
    return pages or [[]]


def image_block(shot: dict, root: Path) -> dict | None:
    path = root / shot["file"]
    if not path.exists():
        print(f"  ⚠ 스크린샷 없음 — 건너뜀: {path}", file=sys.stderr)
        return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            ratio = im.height / im.width
    except Exception:
        ratio = 1.6
    slot = IMG_SLOT_TALL if ratio >= 1 else IMG_SLOT_WIDE
    w = min(slot, IMG_MAX_H / ratio)
    return {"kind": "image", "path": path, "w": w, "h": w * ratio,
            "slot": slot, "caption": shot.get("caption", "")}


# ──────────────────────────────────────────────────────────────── 렌더링

def render_head(slide, kicker: str, title: str) -> None:
    if kicker:
        tf = textbox(slide, BODY_L, KICKER_T, BODY_W, KICKER_H)
        run = tf.paragraphs[0].add_run(); run.text = kicker
        set_font(run, size=PT_KICKER, bold=True, color=MUTED)
    tf = textbox(slide, BODY_L, TITLE_T if kicker else KICKER_T + 0.08, BODY_W, 0.60)
    run = tf.paragraphs[0].add_run(); run.text = title
    set_font(run, size=title_pt(title), bold=True)


def title_pt(title: str) -> float:
    """제목이 **한 줄에 들어가는** 가장 큰 크기.

    제목 자리는 0.60in 고정이다 — 늘리면 본문 시작선(1.16)을 먹는다. 그래서
    긴 제목은 크기로 접는다. 실제로 「⚠️ 지금 시스템은 「입력 대기」 상태입니다 (1/2)」
    가 24pt 에서 두 줄이 되어 상자를 0.36in 넘겼다(2026-08-10 점검).
    """
    size = PT_TITLE
    while size > 16 and wrapped(title, BODY_W, size) > 1:
        size -= 1
    return size


def render_page_no(slide, prs, n: int, total: int) -> None:
    """하단 장식줄(y 5.29) **아래**, 슬라이드 **가로 가운데**에 `3/65` 로 둔다.

    줄 위에 얹으면 숫자가 선에 걸쳐 지저분해진다(렌더 확인).

    **표지는 세지 않는다.** 본문 첫 장(Revision History)이 1이고 분모도 표지를
    뺀 수다 — 그래야 마지막 장이 `65/65` 로 맞아떨어진다. 분모만 빼면
    마지막이 `66/65` 가 되어 모순이 생긴다.

    가로는 **슬라이드 폭의 가운데**다. 로고(8.75~) 왼쪽에 붙여 두었더니 좌하단
    `Confidential` 과 균형이 맞지 않고 오른쪽으로 쏠려 보였다(2026-08-10 렌더).
    세로는 장식줄과 슬라이드 아래끝 사이의 가운데 — 위에 붙이면 로고보다 떠 보인다.
    """
    band_mid = (PAGE_RULE_Y + prs.slide_height / 914400) / 2
    h = line_h(PT_PAGENO) + 0.04
    left = prs.slide_width / 914400 / 2 - PAGENO_W / 2
    tf = textbox(slide, left, band_mid - h / 2, PAGENO_W, h,
                 anchor=MSO_ANCHOR.MIDDLE)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    run = p.add_run(); run.text = f"{n}/{total}"
    set_font(run, size=PT_PAGENO, color=MUTED)


def draw_table(slide, rows, left, top, width) -> float:
    total, widths, heights = table_height(rows, width)
    shape = slide.shapes.add_table(len(rows), len(widths), Inches(left), Inches(top),
                                   Inches(width), Inches(total))
    table = shape.table
    strip_table_style(table)
    for i, w in enumerate(widths):
        table.columns[i].width = Emu(int(Inches(w)))
    for i, h in enumerate(heights):
        table.rows[i].height = Emu(int(Inches(h)))
    for ri, row in enumerate(rows):
        for ci in range(len(widths)):
            cell = table.cell(ri, ci)
            cell.margin_left = cell.margin_right = Inches(0.10)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = INK if ri == 0 else WHITE
            if ri:
                cell_bottom_line(cell)
            tf = cell.text_frame
            tf.word_wrap = True
            run = tf.paragraphs[0].add_run()
            run.text = row[ci] if ci < len(row) else ""
            set_font(run, size=PT_TABLE, bold=(ri == 0),
                     color=WHITE if ri == 0 else INK)
    return total


def draw_blocks(slide, blocks, left, top, width) -> None:
    y = top
    for i, b in enumerate(blocks):
        if i:
            y += GAP
        h = block_height(b, width)
        if b["kind"] == "p":
            tf = textbox(slide, left, y, width, h)
            para = tf.paragraphs[0]
            para.line_spacing = LINE_SPACING
            run = para.add_run(); run.text = b["text"]
            set_font(run)
        elif b["kind"] == "list":
            tf = textbox(slide, left, y, width, h)
            for j, (marker, t) in enumerate(b["items"]):
                para = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                para.line_spacing = LINE_SPACING
                para.space_after = Pt(3)
                run = para.add_run(); run.text = t
                set_font(run)
                bullet(para, marker)
        elif b["kind"] == "table":
            draw_table(slide, b["rows"], left, y, width)
        elif b["kind"] == "image":
            l = left + (width - b["w"]) / 2
            slide.shapes.add_picture(str(b["path"]), Inches(l), Inches(y),
                                     Inches(b["w"]), Inches(b["h"]))
            if b["caption"]:
                tf = textbox(slide, left, y + b["h"] + 0.06, width, caption_h(b) - 0.06)
                p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
                run = p.add_run(); run.text = b["caption"]
                set_font(run, size=PT_CAP, color=MUTED)
        elif b["kind"] == "note":
            # 좌측 색 막대 대신 옅은 배경만 — 스트라이프는 자동생성 티가 난다
            box = slide.shapes.add_shape(5, Inches(left), Inches(y), Inches(width), Inches(h))
            box.fill.solid(); box.fill.fore_color.rgb = TINT
            box.line.fill.background()
            box.shadow.inherit = False
            tf = box.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = Inches(0.22)
            tf.margin_top = tf.margin_bottom = Inches(0.16)
            para = tf.paragraphs[0]
            para.alignment = PP_ALIGN.LEFT      # 도형 텍스트는 기본이 가운데다
            para.line_spacing = LINE_SPACING
            run = para.add_run()
            run.text = b.get("label", DEFAULT_LABELS["note"]) + "  "
            set_font(run, size=PT_BODY, bold=True, color=MUTED)
            run = para.add_run(); run.text = b["text"]
            set_font(run, size=PT_BODY)
        y += h


# ─────────────────────────────────────────────────────────── 페이지 명세 (1패스)

def build_content_pages(doc: dict, shots_root: Path) -> list[dict]:
    """슬라이드 명세를 만든다. **렌더 전에** 개수를 알아야 페이지 번호를 매길 수 있다."""
    pages: list[dict] = []
    note_label = doc.get("labels", {}).get("note", DEFAULT_LABELS["note"])
    for ch in doc["chapters"]:
        units = []
        if ch.get("body"):
            units.append({"id": ch.get("id"), "kicker": "", "title": ch["heading"],
                          "image": None, "blocks": parse_blocks(ch["body"])})
        for sec in ch.get("sections", []):
            imgs = [b for s in sec.get("shots", []) if (b := image_block(s, shots_root))]
            blocks = parse_blocks(sec.get("body", ""))
            if sec.get("note"):
                blocks.append({"kind": "note", "text": sec["note"], "label": note_label})
            units.append({"id": sec.get("id"), "kicker": ch["heading"],
                          "title": sec["heading"],
                          "image": imgs[0] if imgs else None,
                          "blocks": blocks + [b for b in imgs[1:]]})

        for unit in units:
            img = unit["image"]
            # 그림이 있고 글이 오른쪽 단에 들어가면 2단 — 세로로만 쌓으면 화면이 빈다
            if img:
                txt_w = BODY_W - img["slot"] - GUTTER
                need = sum(block_height(b, txt_w) for b in unit["blocks"])
                need += GAP * max(0, len(unit["blocks"]) - 1)
                if need <= BODY_H:
                    pages.append({"id": unit["id"], "kicker": unit["kicker"],
                                  "title": unit["title"], "layout": "split",
                                  "image": img, "text_w": txt_w,
                                  "blocks": unit["blocks"]})
                    continue
                # 첫 장만 그림 옆 좁은 단이다. **남은 것은 전체 폭으로 다시 담는다** —
                # 좁은 단 기준으로 자른 조각을 넓은 장에 그대로 얹으면 화면 절반이
                # 빈 채로 장수만 늘어난다(2026-08-10 렌더 확인: 12장이 두 줄뿐이었다).
                first, tail = split_around_image(unit["blocks"], txt_w, img)
                chunks = [first] + tail
                for i, chunk in enumerate(chunks, 1):
                    pages.append({"id": unit["id"] if i == 1 else None,
                                  "kicker": unit["kicker"], "title": unit["title"],
                                  "layout": "split" if i == 1 else "stack",
                                  "image": img if i == 1 else None,
                                  "text_w": txt_w if i == 1 else BODY_W,
                                  "blocks": chunk, "part": (i, len(chunks))})
                continue
            chunks = pack(unit["blocks"], BODY_W, BODY_H)
            for i, chunk in enumerate(chunks, 1):
                pages.append({"id": unit["id"] if i == 1 else None,
                              "kicker": unit["kicker"], "title": unit["title"],
                              "layout": "stack", "image": None, "blocks": chunk,
                              "part": (i, len(chunks))})
    return pages


def split_around_image(blocks: list[dict], txt_w: float, img: dict):
    """그림 절을 (첫 장 블록, 나머지 장들)로 가른다.

    **첫 장에 글을 꽉 채우면 안 된다.** 좁은 글 열(4.22in)에서 넘친 만큼을 다음
    장의 넓은 열(8.76in)에 담으면 높이가 **절반으로 줄어든다** — 그래서 뒷장이
    늘 40% 언저리로 비었다(2026-08-10 실측: 13·15·23·27·43장).

    첫 장은 왼쪽을 그림이 채우므로 **글이 적어도 비어 보이지 않는다.** 그 점을
    이용해 첫 장 글 목표를 낮춰 가며, 가장 빈 장이 제일 덜 비는 배분을 고른다.
    """
    img_h = img["h"] + caption_h(img)
    best, best_key = None, None
    for f in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5):
        head = pack(blocks, txt_w, BODY_H * f)
        spill = [b for c in head[1:] for b in c]
        if not spill:
            return head[0], []                      # 한 장에 다 들어갔다
        tail = pack(merge_blocks(spill), BODY_W, BODY_H)
        # 첫 장은 **글이 그림 높이만큼은 차야** 오른쪽이 비어 보이지 않는다.
        # 「그림이 채우니 글은 적어도 된다」로 잡았더니 오른쪽 절반이 텅 빈 장이
        # 나왔다(2026-08-10 렌더 12장).
        first = min(fill_of(head[0], txt_w) / img_h, 1.0)
        worst = min([first] + [fill_of(p, BODY_W) / BODY_H for p in tail])
        key = (round(worst, 2), -len(tail))          # 덜 비고, 장수는 적게
        if best_key is None or key > best_key:
            best, best_key = (head[0], tail), key
    return best


def page_title(page: dict) -> str:
    i, n = page.get("part", (1, 1))
    return page["title"] if n == 1 else f"{page['title']} ({i}/{n})"


# ────────────────────────────────────────────────────────────────── 문서 조립

def revision_rows(spec: dict, page_of: dict, labels: dict | None = None) -> list[list[str]]:
    lb = {**DEFAULT_LABELS, **(labels or {})}
    comps = [c["name"] for c in spec.get("components", [])]
    # 구성요소 이름도 표에 찍히는 글자다 — 언어판마다 갈아끼울 수 있어야 한다.
    if (over := lb.get("comps")) and len(over) == len(comps):
        comps = list(over)
    rows = [[lb["rev_manual"]] + comps + [lb["rev_summary"], lb["rev_location"]]]
    for rev in spec.get("revisions", []):
        # 적은 순서가 아니라 **페이지 순서**로 — 읽는 사람은 앞에서 뒤로 찾는다.
        refs = [f"p.{n}" for n in sorted({page_of[r] for r in rev.get("refs", [])
                                          if r in page_of})]
        rows.append([rev.get("manual", "")]
                    + [rev.get("versions", {}).get(c, "—") for c in comps]
                    + [rev.get("summary", ""), ", ".join(refs) or "—"])
    return rows


def render_cover(prs, spec: dict, title: str) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[LAYOUT_COVER])
    tf = textbox(slide, 0.62, 2.62, 8.76, 1.30)
    run = tf.paragraphs[0].add_run(); run.text = spec["project"]
    set_font(run, size=36, bold=True, latin=FONT_TITLE)
    p = tf.add_paragraph(); p.space_before = Pt(6)
    run = p.add_run(); run.text = title
    set_font(run, size=20, bold=True, color=MUTED)

    tf = textbox(slide, 0.62, 4.48, 6.5, 0.72)
    run = tf.paragraphs[0].add_run(); run.text = f"Manual {spec['manual_version']}"
    set_font(run, size=15, bold=True)
    p = tf.add_paragraph(); p.space_before = Pt(3)
    run = p.add_run()
    run.text = f"{spec.get('author', 'MyCompany')}   ·   {spec['date']}"
    set_font(run, size=12, color=MUTED)


def build_deck(spec, kind, lang, doc, shots_root: Path, out: Path) -> int:
    prs = Presentation(str(spec["template_path"]))
    drop_all_slides(prs)

    content = build_content_pages(doc, shots_root)
    labels = doc.get("labels", {})

    # Revision History 가 몇 장인지 알아야 본문 시작 번호가 정해진다.
    rev_rows = revision_rows(spec, {}, labels)
    header, body_rows = rev_rows[0], rev_rows[1:]
    per_slide = max(1, int(BODY_H // 0.42) - 1)
    rev_slides = max(1, -(-len(body_rows) // per_slide))
    # 표지는 세지 않는다 — Revision History 가 1번이고, 분모도 표지를 뺀 수다.
    first_no = 1 + rev_slides
    total_no = rev_slides + len(content)

    page_of = {}
    for i, page in enumerate(content):
        if page["id"]:
            page_of.setdefault(page["id"], first_no + i)

    render_cover(prs, spec, doc.get("title") or KINDS[kind])

    rows = revision_rows(spec, page_of, labels)
    header, body_rows = rows[0], rows[1:]
    rev_title = labels.get("rev_title", "Revision History")
    for s in range(rev_slides):
        chunk = body_rows[s * per_slide:(s + 1) * per_slide]
        slide = prs.slides.add_slide(prs.slide_layouts[LAYOUT_BODY])
        suffix = "" if rev_slides == 1 else f" ({s+1}/{rev_slides})"
        render_head(slide, "", f"{rev_title}{suffix}")
        draw_table(slide, [header] + chunk, BODY_L, BODY_T, BODY_W)
        render_page_no(slide, prs, 1 + s, total_no)

    for i, page in enumerate(content):
        slide = prs.slides.add_slide(prs.slide_layouts[LAYOUT_BODY])
        render_head(slide, page["kicker"], page_title(page))
        if page["layout"] == "split" and page["image"]:
            img = page["image"]
            txt_w = page.get("text_w", COL_TXT_W)
            draw_blocks(slide, [img], BODY_L, BODY_T, img["slot"])
            draw_blocks(slide, page["blocks"], BODY_L + BODY_W - txt_w, BODY_T, txt_w)
        else:
            draw_blocks(slide, page["blocks"], BODY_L, BODY_T, BODY_W)
        render_page_no(slide, prs, first_no + i, total_no)

    issues, sparse = qa_deck(prs, out.name)
    prune_layouts(prs, {LAYOUT_COVER, LAYOUT_BODY})
    prs.save(str(out))
    return len(prs.slides._sldIdLst), issues, sparse


# ─────────────────────────────────────────────────────────────────── 출력

SPARSE_AT = 0.60
"""본문 영역을 이만큼도 못 채우면 「허전한 장」으로 본다.

빈 장은 넘침·겹침과 달리 **좌표를 고쳐서 해결되지 않는다** — 설명을 더 써야 한다.
그래서 지적(issues)과 따로 세어, 빌드는 통과시키되 어느 장을 보강해야 하는지
번호로 알려 준다. 사람이 눈으로 훑어 찾으면 반드시 몇 장을 놓친다.
"""


def qa_deck(prs, name: str) -> tuple[int, list[tuple[int, int]]]:
    """저장 직전 자체 점검 — 넘침·겹침·화면 밖, 그리고 **허전한 장**.

    이 기기에는 PPT 렌더러가 없어 눈으로 볼 수 없다. 그래서 좌표로 대신 본다.
    실제로 여기서 제목·상위항목 상자가 0.04in 겹치는 것을 잡았다(2026-08-09).
    """
    E = 914400
    W, H = prs.slide_width / E, prs.slide_height / E
    issues, sparse = 0, []
    for i, slide in enumerate(prs.slides, 1):
        mine = []
        bottom = 0.0
        for sh in slide.shapes:
            if sh.left is None:
                continue
            box = (sh.left / E, sh.top / E,
                   (sh.left + sh.width) / E, (sh.top + sh.height) / E)
            mine.append((sh, box))
            # 본문 영역 안에 있는 것만 「얼마나 찼나」에 센다(배경·로고·쪽번호 제외)
            if box[2] - box[0] < W * 0.95 and box[1] < BODY_T + BODY_H:
                bottom = max(bottom, box[3])
            if box[0] < -0.01 or box[1] < -0.01 or box[2] > W + 0.01 or box[3] > H + 0.01:
                print(f"  ⚠ {name} {i}장 슬라이드 밖: {sh.name!r}", file=sys.stderr)
                issues += 1
            if sh.has_text_frame and sh.text_frame.text.strip():
                pad = (sh.text_frame.margin_left + sh.text_frame.margin_right) / E
                width = max(0.4, box[2] - box[0] - pad)
                need = 0.0
                for para in sh.text_frame.paragraphs:
                    t = "".join(r.text for r in para.runs)
                    if not t:
                        continue
                    pt = max((r.font.size.pt for r in para.runs if r.font.size),
                             default=PT_BODY)
                    need += wrapped(t, width, pt) * line_h(pt)
                if need > (box[3] - box[1]) + 0.06:
                    label = sh.text_frame.text.strip().replace("\n", " ")[:26]
                    print(f"  ⚠ {name} {i}장 넘침 의심: {label!r} "
                          f"{need:.2f}in > {box[3]-box[1]:.2f}in", file=sys.stderr)
                    issues += 1
        for x in range(len(mine)):
            for y in range(x + 1, len(mine)):
                (sa, ba), (sb, bb) = mine[x], mine[y]
                if (ba[2] - ba[0]) > W * 0.95 or (bb[2] - bb[0]) > W * 0.95:
                    continue                      # 배경 그림은 겹쳐도 정상
                if not (ba[2] - 0.02 <= bb[0] or bb[2] - 0.02 <= ba[0]
                        or ba[3] - 0.02 <= bb[1] or bb[3] - 0.02 <= ba[1]):
                    print(f"  ⚠ {name} {i}장 겹침: {sa.name!r} ↔ {sb.name!r}",
                          file=sys.stderr)
                    issues += 1
        if i > 2 and bottom:            # 표지·Revision History 는 규격이 따로다
            used = (bottom - BODY_T) / BODY_H
            if used < SPARSE_AT:
                sparse.append((i, round(used * 100)))
    return issues, sparse


# 이름 틀 YYMMDD-설명서-<대상>_v<판>_<언어>.pptx (2026-10-15 · R_Project_Structure H1.6.5 v3.10)
#   날짜 = spec["date"](그 판의 작성일) · 대상 = 종류의 우리말(없으면 kind 에서 -guide 를 뗀 것) · 언어 = Kor/Eng/Chn/Jpn
#   (종전 MANUAL_<판>_<언어> · MANUAL-<종류>_… — 2026-10-15 이전 산출물은 그 이름으로 남아 있다)
KIND_LABEL = {"user-guide": "사용자", "admin-guide": "관리자", "owner-guide": "서비스운영자", "operator-guide": "운영자"}
LANG_TAG = {"ko": "Kor", "en": "Eng", "zh": "Chn", "zh-CN": "Chn", "zh-TW": "Chn", "ja": "Jpn"}


def deck_name(kind: str, version: str, lang: str, date: str = "") -> str:
    ymd = re.sub(r"\D", "", str(date))[2:8] if date else datetime.date.today().strftime("%y%m%d")
    label = KIND_LABEL.get(kind, kind.replace("-guide", ""))
    ver = str(version).lstrip("vV")
    return f"{ymd}-설명서-{label}_v{ver}_{LANG_TAG.get(lang, lang.title())}.pptx"


def write_manifest(spec: dict, built: list[dict], out_dir: Path) -> Path:
    def q(v) -> str:
        return json.dumps(str(v), ensure_ascii=False)

    lines = [
        "# /manual 이 생성한다. 손으로 고치지 않는다 — 다음 실행 때 덮어써진다.",
        f"manual_version: {q(spec['manual_version'])}",
        f"date: {q(spec['date'])}",
        f"author: {q(spec.get('author', 'MyCompany'))}",
        f"source_commit: {q(spec.get('source_commit', ''))}",
        f"languages: [{', '.join(sorted({b['lang'] for b in built}))}]",
        "components:",
    ]
    for c in spec.get("components", []):
        lines += [f"  - name: {q(c['name'])}",
                  f"    repo: {q(c.get('repo', ''))}",
                  f"    version: {q(c.get('version', ''))}",
                  f"    source_ref: {q(c.get('source_ref', c.get('version', '')))}"]
    lines.append("docs:")
    for doc in spec["docs"]:
        files = {b["lang"]: b["file"] for b in built if b["kind"] == doc["kind"]}
        if not files:
            continue
        lines += [f"  - kind: {q(doc['kind'])}", "    files:"]
        lines += [f"      {lang}: {q(name)}" for lang, name in sorted(files.items())]
        first = doc["langs"][sorted(doc["langs"])[0]]
        lines.append("    sections:")
        for ch in first["chapters"]:
            for sec in ch.get("sections", []):
                lines += [f"      - id: {q(sec.get('id', sec['heading']))}",
                          f"        sources: [{', '.join(q(s) for s in sec.get('sources', []))}]",
                          f"        shots: [{', '.join(q(s['file']) for s in sec.get('shots', []))}]"]
    path = out_dir / "MANIFEST.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description="매뉴얼 PPTX 빌더 (/manual 전용)")
    ap.add_argument("spec", type=Path)
    args = ap.parse_args()

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    template = Path(spec.get("template", DEFAULT_TEMPLATE)).expanduser()
    if not template.exists():
        sys.exit(f"템플릿을 찾을 수 없다: {template}")
    spec["template_path"] = template

    out_dir = Path(spec["out_dir"]).expanduser().resolve()
    shots_dir = Path(spec["shots_dir"]).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    built = []
    for doc in spec["docs"]:
        if doc["kind"] not in KINDS:
            sys.exit(f"알 수 없는 매뉴얼 종류: {doc['kind']} (가능: {', '.join(KINDS)})")
        for lang, content in doc["langs"].items():
            name = deck_name(doc["kind"], spec["manual_version"], lang, spec.get("date", ""))
            n, issues, sparse = build_deck(spec, doc["kind"], lang, content,
                                           shots_dir / lang, out_dir / name)
            size = (out_dir / name).stat().st_size
            built.append({"kind": doc["kind"], "lang": lang, "file": name,
                          "slides": n, "bytes": size, "qa_issues": issues,
                          "sparse": sparse})
            mark = "✓" if not issues else "⚠"
            print(f"  {mark} {name}  ({n}장, {size / 1024:.0f} KB"
                  + (f", 점검 지적 {issues}건" if issues else ", 점검 이상 없음") + ")")
            if sparse:
                # 「보강할 곳」 목록이다. 빌드를 막지는 않는다 — 글로만 채울 수 있다.
                print(f"    · 허전한 장 {len(sparse)}개(본문 {int(SPARSE_AT*100)}% 미만): "
                      + ", ".join(f"{p}장 {u}%" for p, u in sparse))

    manifest = write_manifest(spec, built, out_dir)
    print(json.dumps({"decks": built, "manifest": str(manifest)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
