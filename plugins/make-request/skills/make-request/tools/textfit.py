# 칸 폭과 줄바꿈 계산. 만드는 쪽과 검사하는 쪽이 같은 계산을 쓴다.
import re, math, unicodedata
def char_w(c):
    if unicodedata.east_asian_width(c) in 'WF' or (unicodedata.east_asian_width(c) == 'A' and ord(c) > 0x2000): return 1.9
    if c == ' ': return 0.5
    if c in '.,:;\'|!il()[]·': return 0.55
    if c.isupper() or c.isdigit(): return 1.0
    return 0.9
def dw(s, size=10):
    return sum(char_w(c) for c in str(s or '')) * size / 10
def usable(w):
    return max(w * 0.97 - 0.7, 1)
_BREAK_ANY = re.compile(r'[぀-ヿ㐀-鿿]')
def _tokens(text, words):
    # words=True: 공백에서만 끊는다(한글·영문 낱말). 일본어·한자는 어디서나 끊긴다.
    out, cur = [], ''
    for c in text:
        if c == ' ':
            cur += c; out.append(cur); cur = ''
        elif not words or _BREAK_ANY.match(c):
            if cur: out.append(cur)
            cur = ''; out.append(c)
        else:
            cur += c
    if cur: out.append(cur)
    return out
def wrap_lines(text, width, size=10, words=True):
    """줄마다의 폭 목록을 돌려준다."""
    u = usable(width); res = []
    for para in str(text or '').split('\n'):
        cur = 0.0
        for t in _tokens(para, words):
            tw = dw(t, size)
            if tw > u:   # 칸보다 긴 낱말은 글자 단위로 끊긴다
                for c in t:
                    cw = dw(c, size)
                    if cur + cw > u and cur > 0: res.append(cur); cur = 0.0
                    cur += cw
            else:
                if cur + dw(t.rstrip(), size) > u and cur > 0: res.append(cur); cur = 0.0
                cur += tw
        res.append(cur)
    return res
def line_count(text, width, size=10):
    # 엑셀의 끊는 위치를 정확히 알 수 없어 많은 쪽을 믿는다. 적게 잡으면 글자가 잘린다.
    return max(len(wrap_lines(text, width, size, True)), len(wrap_lines(text, width, size, False)))
ORPHAN = 0.25   # 마지막 줄이 칸 폭의 이 비율보다 짧으면 낭비다
def is_orphan(text, width, size=10, ratio=ORPHAN):
    """몇 글자 때문에 한 줄을 더 쓰는가. 만드는 쪽은 ratio 를 높여 여유를 둔다(재계산 때 칸 폭이 조금 변한다)."""
    # 글자 폭 계산은 실제 엑셀보다 조금 넓게 나온다(2026-11 실측: 낱말 하나가 더 들어갔다).
    # 실제 폭이 그 안쪽 어디여도 낭비가 없어야 하므로 여러 폭으로 본다.
    for k in (1.0, 1.05, 1.1, 1.15):
        w = width * k; u = usable(w)
        for words in (True, False):
            ls = wrap_lines(text, w, size, words)
            if len(ls) >= 2 and ls[-1] < u * ratio: return True
    return False
def line_h(size): return size * 1.4
def need_h(lines, size): return lines * line_h(size) + 4
