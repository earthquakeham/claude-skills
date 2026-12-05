#!/usr/bin/env python3
# /design choose — 디자인 요소 고르기 페이지 생성기(2026-11-20 사용자: 화면의 모든 요소를 기능별로 다시 묶고,
# 같은 기능이 지금 몇 가지 모양인지 실물로 보이고, 기능마다 후보 디자인을 보고 골라 확정하게 한다).
# 입력: 요소 조사 결과(inventory.json — 기능 이름 → 모양 목록, 모양마다 count·views·samples·crop·tag)
#       + 잘라 낸 그림 폴더 + 프로젝트 색 토큰을 읽을 HTML(그 :root 블록을 그대로 씀 — 후보가 그 프로젝트 색으로 보인다).
# 출력: 한 장짜리 HTML. 고른 것은 아티팩트 db `picks/<기능 id>` {picks:[…], note, at} 에 저장된다(capabilities {db:{}, comments:{}}).
# 기능마다 여럿 고를 수 있다(2026-11-21 사용자: 프로젝트가 가진 비슷한 방식들을 통일된 디자인으로) — one=True 기능만 하나.
# 프로젝트 맞춤(범용): 견본 글은 그 프로젝트의 실제 화면 글 · 없는 기능은 묻지 않음 · 설정 choices 칸의 current(지금 씀)·rec·skip.
# 사용: ui_choices.py <inventory.json> <crops 폴더> <토큰 HTML> <출력.html> [제목] [--config 설정.json]
# 종료 0 · 1 입력 문제 · 자체 시험: ui_choices.py --selftest
import base64, hashlib, html, json, os, re, sys

E = html.escape
# 기능 단위 정의 — inventory 의 기능 이름(또는 「이름:태그」)을 모은다. 후보는 프로젝트 토큰(--fg·--accent…)으로 그리고,
# 견본 글 {a}{b}{c} 는 그 기능의 실제 화면 글(inventory samples)로 채운다(없으면 eg). 프로젝트에 없는 기능은 화면에 넣지 않는다.
B = 'font:inherit;font-size:var(--fs-b,14px);border-radius:6px;cursor:pointer;border:0;padding:6px 16px;color:#fff'
FUNCS = [
 dict(id='heading', name='제목 — 화면·절·세부 메뉴·칸 이름', of=['제목'], eg=['수거 원장', '이번 달 실적', '가게 정보'],
  what='화면 제목 → 절 제목 → 세부 메뉴 제목 → 칸 이름. 단계마다 한 모양만 쓴다(2026-11-21 사용자: 세부 메뉴 제목 통일).', rec='scale',
  opts=[
   ('scale', '크기 단계만', '단계마다 크기·굵기만 다르고 색·선 없음', '<div class=col><b style="font-size:var(--fs-xl);font-weight:700">{a}</b><b style="font-size:var(--fs-l);font-weight:600">{b}</b><b style="font-size:var(--fs-b);font-weight:600">{c}</b><small class=mt>칸 이름</small></div>'),
   ('rule', '절 제목 아래 선', '절 제목 밑에 가는 선 · 나머지는 크기 단계', '<div class=col style="width:100%"><b style="font-size:var(--fs-xl);font-weight:700">{a}</b><b style="font-size:var(--fs-l);font-weight:600;border-bottom:1px solid var(--line);padding-bottom:4px">{b}</b><b style="font-size:var(--fs-b);font-weight:600">{c}</b></div>'),
   ('bar', '왼쪽 색 막대', '절 제목 왼쪽에 강조색 막대', '<div class=col><b style="font-size:var(--fs-xl);font-weight:700">{a}</b><b style="font-size:var(--fs-l);font-weight:600;border-left:3px solid var(--accent);padding-left:8px">{b}</b><b style="font-size:var(--fs-b);font-weight:600">{c}</b></div>'),
   ('eyebrow', '작은 머리글 + 제목', '절 제목 위에 작은 회색 대문자 머리글', '<div class=col><b style="font-size:var(--fs-xl);font-weight:700">{a}</b><small class=mt style="letter-spacing:.06em">SECTION</small><b style="font-size:var(--fs-l);font-weight:600;margin-top:-4px">{b}</b><b style="font-size:var(--fs-b);font-weight:600">{c}</b></div>'),
   ('mute', '세부 메뉴는 회색', '세부 메뉴 제목을 회색 보통 굵기로 낮춤', '<div class=col><b style="font-size:var(--fs-xl);font-weight:700">{a}</b><b style="font-size:var(--fs-l);font-weight:600">{b}</b><span class=mt style="font-size:var(--fs-b)">{c}</span></div>'),
   ('band', '절 제목 띠', '절 제목 줄에 연한 바탕 띠', '<div class=col style="width:100%"><b style="font-size:var(--fs-xl);font-weight:700">{a}</b><b style="font-size:var(--fs-l);font-weight:600;background:var(--soft,#f0f0f0);padding:4px 8px;border-radius:6px">{b}</b><b style="font-size:var(--fs-b);font-weight:600">{c}</b></div>')]),
 dict(id='single', name='하나 고르기 — 카드·막대', of=['하나 고르기:BUTTON', '하나 고르기:INPUT'], eg=['보고서', '회의록', '매뉴얼'],
  what='여러 선택지 중 하나만 정한다. 선택지마다 짧은 설명이 붙을 수 있다.', rec='card',
  opts=[
   ('card', '설명 카드', '이름 위 · 한 줄 설명 아래 · 고르면 파란 테두리', '<div class=row><b class="oc on">{a}<small>짧은 설명</small></b><b class=oc>{b}<small>짧은 설명</small></b></div>'),
   ('seg', '붙은 막대', '짧은 이름 2~5개를 한 줄 칸으로 — 설명 없음', '<div class=seg><b class=on>{a}</b><b>{b}</b><b>{c}</b></div>'),
   ('radio', '동그라미 목록', '세로 목록 · 왼쪽 동그라미 · 설명은 옆에', '<div class=col><label><i class="rd on"></i>{a}</label><label><i class=rd></i>{b}</label></div>'),]),
 dict(id='dropdown', one=True, name='드롭다운', of=['하나 고르기:SELECT'], eg=['인스타그램', '틱톡', '유튜브'],
  what='선택지가 많거나 자리가 좁을 때 접힌 목록에서 하나를 고른다.', rec='border',
  opts=[
   ('border', '테두리', '얇은 테두리 · 오른쪽 ▾', '<span class="dd bd">{a}<i>▾</i></span>'),
   ('fill', '채움', '연한 바탕 · 테두리 없음', '<span class="dd fl">{a}<i>▾</i></span>'),
   ('line', '밑줄', '아래 줄만 · 표 안에서 가볍게', '<span class="dd ln">{a}<i>▾</i></span>'),
   ('pop', '펼친 목록 꾸밈', '펼쳤을 때 체크 표시가 있는 자체 목록', '<span class=col><span class="dd bd">{a}<i>▴</i></span><span class=pop><b>✓ {a}</b><b>{b}</b><b>{c}</b></span></span>')]),
 dict(id='multi', name='여럿 고르기', of=['여럿 고르기'], eg=['PDF', 'Word', 'HTML'],
  what='선택지 중 여러 개를 켜고 끈다.', rec='chip',
  opts=[
   ('check', '체크 상자', '네모 체크 · 이름 옆', '<div class=col><label><i class="ck on">✓</i>{a}</label><label><i class=ck></i>{b}</label></div>'),
   ('chip', '켜는 칩', '알약 모양 · 켜면 파랑 채움', '<div class=row><b class="chip2 on">✓ {a}</b><b class=chip2>{b}</b></div>'),
   ('card', '체크 카드', '설명 카드 오른쪽 위에 체크', '<div class=row><b class="oc on">{a} ✓<small>짧은 설명</small></b><b class=oc>{b}<small>짧은 설명</small></b></div>')]),
 dict(id='primary', one=True, name='보내기·확정(주 단추)', of=['보내기·확정'], eg=['보내기', '반영하기', '확정'],
  what='이 화면에서 가장 중요한 한 동작 — 보내기·반영·확정.', rec='green',
  opts=[
   ('green', '주 색 하나', '주 동작은 모두 주 색(--prim)', f'<div class=row><button style="{B};background:var(--prim,var(--accent))">{{a}}</button><button style="{B};background:var(--prim,var(--accent))">{{b}}</button></div>'),
   ('two', '두 색', '되돌리기 어려운 확정만 다른 색(--ref)', f'<div class=row><button style="{B};background:var(--prim,var(--accent))">{{a}}</button><button style="{B};background:var(--ref,#c99a00);color:var(--ref-fg,#1a1400)">{{b}}</button></div>'),
   ('blue', '강조색 하나', '주 동작은 모두 강조색(링크·선택과 같은 색)', f'<div class=row><button style="{B};background:var(--accent)">{{a}}</button><button style="{B};background:var(--accent)">{{b}}</button></div>')]),
 dict(id='secondary', name='보조 단추(이동·더하기·그 밖)', of=['이동 단추', '더하기·찾기', '그 밖 단추'], eg=['찾아서 지정', '의견 추가', '열기'],
  what='주 단추 옆의 덜 중요한 동작 — 열기·다음·추가·찾기.', rec='two',
  opts=[
   ('two', '두 크기', '기본(높이 32) · 작게(높이 24, 줄 안) 두 가지만', '<div class=row><button class=b2>{a}</button><button class="b2 sm">{b}</button></div>'),
   ('one', '한 크기', '모든 보조 단추를 같은 크기로', '<div class=row><button class=b2>{a}</button><button class=b2>{b}</button></div>'),
   ('text', '글자 단추', '테두리 없이 파란 글자 — 줄 안에서 가볍게', '<div class=row><button class=bt>{a}</button><button class=bt>{b}</button></div>')]),
 dict(id='delete', name='지우기·거절', of=['지우기·거절'], eg=['지우기', '빼기', '삭제'],
  what='줄·항목을 빼거나 제안을 받지 않는다.', rec='icon',
  opts=[
   ('text', '회색 글자 단추', '작은 회색 단추', '<div class=row><span>항목 한 줄</span><button class="b2 sm mute">{a}</button></div>'),
   ('icon', '✕ 표시', '줄 오른쪽 끝 ✕ — 마우스를 올리면 빨강', '<div class=row><span>항목 한 줄</span><button class=bx title="{a}">✕</button></div>'),
   ('red', '빨간 글자', '되돌릴 수 없는 것만 빨강', '<div class=row><span>항목 한 줄</span><button class=bt style="color:var(--g-red,#cf222e)">{a}</button></div>')]),
 dict(id='fold', name='접기·펼치기·묶음 상자', of=['접기·펼치기', '접는 상자', '묶음 상자'], eg=['기획', '대본 방향성', '제작'],
  what='제목만 보이다 눌러서 내용을 펼친다 / 관련 내용을 한 상자로 묶는다.', rec='box',
  opts=[
   ('float', '떠 있는 카드', '그림자 · 열면 더 떠오름 · 오른쪽 화살표가 돈다', '<div class=col style="width:100%"><div class="fd fl2"><b>{a}<i>⌄</i></b></div><div class="fd fl2 open"><b>{b}<i style="transform:rotate(180deg)">⌄</i></b><p>열린 내용</p></div></div>'),
   ('line', '선 구분', '상자 없이 줄로만 나눔', '<div class=col style="width:100%"><div class="fd ln2"><b>{a}<i>⌄</i></b></div><div class="fd ln2"><b>{b}<i>⌄</i></b></div></div>'),
   ('box', '테두리 상자', '얇은 테두리 · 그림자 없음', '<div class=col style="width:100%"><div class="fd bx2"><b>{a}<i>⌄</i></b></div><div class="fd bx2"><b>{b}<i>⌄</i></b></div></div>')]),
 dict(id='status', name='상태 표시', of=['상태 표시'], eg=['✓ 확정', '초안', '확인 필요'],
  what='제목 줄 오른쪽 한 단어 — 문제 있음(노랑) / 문제 없음(파랑).', rec='text',
  opts=[
   ('text', '색 글자', '굵은 한 단어만', '<div class=row><b style="color:var(--accent)">{a}</b><b style="color:var(--wait-fg,var(--wait))">{b}</b></div>'),
   ('pill', '알약', '연한 바탕 알약', '<div class=row><b class=pl style="color:var(--accent);background:color-mix(in srgb,var(--accent) 14%,transparent)">{a}</b><b class=pl style="color:var(--wait-fg,var(--wait));background:color-mix(in srgb,var(--wait) 16%,transparent)">{b}</b></div>'),
   ('dot', '점 + 글자', '색 점 하나와 보통 글자', '<div class=row><span><i class=dt style="background:var(--accent)"></i>{a}</span><span><i class=dt style="background:var(--wait)"></i>{b}</span></div>')]),
 dict(id='tag', name='꼬리표·부가 글', of=['꼬리표'], eg=['2026-11-17', '공식', '3'],
  what='날짜·출처·개수처럼 본문 옆에 붙는 작은 정보.', rec='two',
  opts=[
   ('two', '두 가지만', '회색 작은 글(정보) + 테두리 칩(분류) — 굵기 한 가지', '<div class=row><small class=mt>{a} · {c}</small><b class=chip3>{b}</b></div>'),
   ('chip', '모두 칩', '모든 꼬리표를 칩으로', '<div class=row><b class=chip3>{a}</b><b class=chip3>{b}</b></div>'),
   ('text', '모두 글', '칩 없이 회색 글과 · 로 잇기', '<div class=row><small class=mt>{a} · {b} · {c}</small></div>')]),
 dict(id='input', one=True, name='글 입력', of=['글 입력'], eg=['~/coding/projects/App', '', ''],
  what='한 줄·여러 줄 글을 쓴다.', rec='border',
  opts=[
   ('border', '테두리', '얇은 테두리 · 누르면 파란 테두리', '<span class="in bd">{a}</span>'),
   ('fill', '채움', '연한 바탕 · 테두리 없음', '<span class="in fl">{a}</span>'),
   ('line', '밑줄', '아래 줄만', '<span class="in ln">{a}</span>')]),
 dict(id='tabs', name='단계·탭 이동', of=['단계·탭 이동'], eg=['종류/형식', '기획', '내용'],
  what='한 화면 안의 여러 단계·여러 탭 사이를 오간다.', rec='under',
  opts=[
   ('under', '밑줄 탭', '지금 탭만 파란 밑줄', '<div class=tb><b class=on>{a}</b><b>{b}</b><b>{c}</b></div>'),
   ('pill', '알약 탭', '지금 탭만 채운 알약', '<div class="tb pl2"><b class=on>{a}</b><b>{b}</b><b>{c}</b></div>'),
   ('num', '번호 단계', '동그라미 번호 → 끝난 단계는 ✓', '<div class=tb><b class=nm><i>✓</i>{a}</b><b class="nm on"><i>2</i>{b}</b><b class=nm><i>3</i>{c}</b></div>')]),
 dict(id='nav', one=True, name='메뉴', of=['메뉴 이동', '보기 바꾸기'], eg=['References', 'Proposals', 'Results'],
  what='화면 사이를 옮겨 다니는 메뉴.', rec='bg',
  opts=[
   ('bg', '연한 바탕', '지금 메뉴에 연한 회색 바탕', '<div class=nv><b class=on>{a}</b><b>{b}</b></div>'),
   ('bar', '왼쪽 막대', '지금 메뉴 왼쪽에 파란 막대', '<div class="nv br"><b class=on>{a}</b><b>{b}</b></div>'),
   ('bold', '굵게 + 색', '바탕 없이 굵은 파란 글자', '<div class="nv bo"><b class=on>{a}</b><b>{b}</b></div>')]),
 dict(id='notice', name='안내 글', of=['안내 글'], eg=['🔒 앞 단계가 끝나지 않았습니다', '', ''],
  what='화면 위에 꼭 읽어야 할 한두 줄 — 막힘·주의·도움말.', rec='band',
  opts=[
   ('box', '연한 상자', '연한 바탕 상자', '<p class="nt bx3">{a}</p>'),
   ('band', '왼쪽 띠', '바탕 없이 왼쪽 색 띠', '<p class="nt bd3">{a}</p>'),
   ('icon', '아이콘 글', '상자 없이 글만', '<p class=nt>{a}</p>')]),
 dict(id='number', name='수 바꾸기', of=['수 바꾸기'], eg=['3', '', ''],
  what='편수처럼 작은 수를 하나씩 올리고 내린다.', rec='step',
  opts=[
   ('step', '붙은 단추', '− 3 ＋ 를 한 덩어리로', '<span class=st2><b>−</b><i>3</i><b>＋</b></span>'),
   ('sep', '따로 단추', '− 와 ＋ 를 따로 둔 작은 단추', '<span class=row><button class="b2 sm">−</button><b>3</b><button class="b2 sm">＋</button></span>'),
   ('field', '숫자 칸', '숫자 입력칸에 바로 쓰기', '<span class="in bd" style="min-width:56px">3</span>')]),
 dict(id='link', one=True, name='바깥 링크', of=['바깥 링크'], eg=['원문 보기', '', ''],
  what='다른 사이트·원문을 연다.', rec='arrow',
  opts=[
   ('arrow', '파란 글 + ↗', '밑줄 없이 화살표로 바깥임을 알림', '<a class=lk2>{a} ↗</a>'),
   ('under', '밑줄', '파란 글 + 밑줄', '<a class=lk2 style="text-decoration:underline">{a}</a>')]),
 dict(id='table', name='표', of=['표'], eg=['항목', '값', ''],
  what='여러 줄 × 여러 칸의 값을 견준다.', rec='line',
  opts=[
   ('line', '가로줄', '줄 사이 가는 선만', '<table class="tt ln3"><tr><th>{a}</th><th>{b}</th></tr><tr><td>가</td><td>1</td></tr><tr><td>나</td><td>2</td></tr></table>'),
   ('zebra', '줄무늬', '한 줄 걸러 연한 바탕', '<table class="tt zb"><tr><th>{a}</th><th>{b}</th></tr><tr><td>가</td><td>1</td></tr><tr><td>나</td><td>2</td></tr></table>'),
   ('grid', '칸 선', '모든 칸에 선', '<table class="tt gd"><tr><th>{a}</th><th>{b}</th></tr><tr><td>가</td><td>1</td></tr><tr><td>나</td><td>2</td></tr></table>')]),
]

# 후보 더하기(2026-11-21 사용자: 후보가 더 다양하기를 원한다) — 기능마다 흔히 쓰는 꼴을 넓게 보인다
# 메뉴별 레이아웃 후보(2026-11-25 사용자: 부품을 정한 뒤 메뉴마다 레이아웃을 확정해 반영) — 철사 그림(토큰 색)
W = 'background:var(--line,#ccc);border-radius:4px'
def _bx(st, h=14): return f'<i style="display:block;{W};height:{h}px;{st}"></i>'
LAYOUTS = [
 ('stack', '한 열 쌓기', '절 상자를 위에서 아래로 한 줄씩 — 읽는 순서가 분명', '<div class=col style="width:100%">' + _bx('', 10) + _bx('', 30) + _bx('', 30) + _bx('', 30) + '</div>'),
 ('summary', '위 요약 + 아래 목록', '맨 위 숫자·상태 한 줄, 그 아래 목록 카드', '<div class=col style="width:100%"><div class=row>' + _bx('flex:1', 22) * 3 + '</div>' + _bx('', 16) * 4 + '</div>'),
 ('split', '왼쪽 목록 · 오른쪽 상세', '2열 — 목록에서 고르면 오른쪽에 내용', '<div class=row style="width:100%;align-items:stretch"><div class=col style="flex:1">' + _bx('', 12) * 5 + '</div><div style="flex:2">' + _bx('', 80) + '</div></div>'),
 ('grid', '카드 격자', '같은 꼴 카드를 2~4열로 — 훑어보기 좋음', '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;width:100%">' + _bx('', 34) * 6 + '</div>'),
 ('table', '표 중심', '한 장의 표로 비교 — 줄을 누르면 펼침', '<div class=col style="width:100%">' + _bx('', 12) + ''.join(_bx('opacity:.6', 9) for _ in range(6)) + '</div>'),
 ('tabs', '탭으로 나눔', '위 탭으로 덩어리를 나눠 한 번에 하나만', '<div class=col style="width:100%"><div class=row>' + _bx('width:50px', 10) * 4 + '</div>' + _bx('', 70) + '</div>'),
]
P = 'font:inherit;font-size:var(--fs-m,13px);border-radius:6px;cursor:pointer'
EXTRA = {
 'single': [
  ('pic', '그림 카드', '견본 그림 위 · 이름 아래 — 모양을 보고 고를 때', '<div class=row><b class="pc on"><i></i>{a}</b><b class=pc><i></i>{b}</b><b class=pc><i></i>{c}</b></div>'),
  ('tile', '아이콘 타일', '정사각 타일에 큰 기호와 이름', '<div class=row><b class="tl on"><i>▤</i>{a}</b><b class=tl><i>✎</i>{b}</b><b class=tl><i>☰</i>{c}</b></div>'),
  ('list', '줄 목록', '고른 줄만 연한 바탕 · 오른쪽 ✓', '<div class=ls><b class=on>{a}<i>✓</i></b><b>{b}</b><b>{c}</b></div>'),
  ('pill', '알약 하나', '알약 여러 개 중 하나만 채워짐', '<div class=row><b class="chip2 on">{a}</b><b class=chip2>{b}</b><b class=chip2>{c}</b></div>')],
 'dropdown': [
  ('search', '찾기 드롭다운', '글을 쳐서 좁히는 목록', '<span class=col><span class="dd bd">🔍 {a}<i>▾</i></span><span class=pop><b>{a}</b><b>{b}</b></span></span>'),
  ('chipdd', '알약 드롭다운', '둥근 알약 + ▾ — 거르기 칸에', '<span class="dd bd" style="border-radius:99px;min-width:0">{a}<i>▾</i></span>'),
  ('ghost', '글자 드롭다운', '테두리 없이 글자와 ▾ 만', '<span class=dd style="min-width:0;font-weight:600">{a}<i>▾</i></span>')],
 'multi': [
  ('switch', '켜기 스위치', '줄마다 오른쪽 스위치', '<div class=col><label class=sw><span>{a}</span><i class=on></i></label><label class=sw><span>{b}</span><i></i></label></div>'),
  ('tagin', '쌓이는 꼬리표', '고른 것이 칩으로 쌓이고 ✕ 로 뺌', '<span class="in bd" style="display:flex;gap:4px;min-width:0"><b class=chip3>{a} ✕</b><b class=chip3>{b} ✕</b><small class=mt>＋</small></span>'),
  ('listck', '줄 목록 체크', '줄 오른쪽 체크 · 고른 줄 굵게', '<div class=ls><b class=on>{a}<i>✓</i></b><b class=on>{b}<i>✓</i></b><b>{c}</b></div>'),
  ('pic', '체크 그림 카드', '그림 카드 모서리에 체크', '<div class=row><b class="pc on"><i>✓</i>{a}</b><b class=pc><i></i>{b}</b></div>')],
 'primary': [
  ('pillp', '둥근 알약', '주 색 · 끝이 둥근 단추', f'<div class=row><button style="{P};border:0;padding:7px 18px;border-radius:99px;background:var(--prim,var(--accent));color:#fff">{{a}}</button></div>'),
  ('wide', '넓은 단추', '폭을 꽉 채운 큰 단추 — 화면 끝 하나', f'<button style="{P};border:0;padding:9px;width:100%;background:var(--prim,var(--accent));color:#fff;font-weight:700">{{a}}</button>'),
  ('icon', '기호 + 글', '앞에 기호를 붙여 동작을 알림', f'<div class=row><button style="{P};border:0;padding:6px 14px;background:var(--prim,var(--accent));color:#fff">➤ {{a}}</button></div>'),
  ('tonal', '연한 주 색', '주 색을 연하게 깔고 글자를 진하게', f'<div class=row><button style="{P};border:0;padding:6px 16px;font-weight:700;background:color-mix(in srgb,var(--prim,var(--accent)) 22%,transparent);color:var(--prim,var(--accent))">{{a}}</button></div>')],
 'secondary': [
  ('outline', '테두리 알약', '둥근 테두리만', f'<div class=row><button style="{P};padding:4px 14px;border-radius:99px;border:1px solid var(--line);background:none;color:var(--fg)">{{a}}</button><button style="{P};padding:4px 14px;border-radius:99px;border:1px solid var(--line);background:none;color:var(--fg)">{{b}}</button></div>'),
  ('tonal', '회색 바탕', '테두리 없이 연한 회색 바탕', f'<div class=row><button style="{P};padding:5px 14px;border:0;background:color-mix(in srgb,var(--fg) 10%,transparent);color:var(--fg)">{{a}}</button><button style="{P};padding:5px 14px;border:0;background:color-mix(in srgb,var(--fg) 10%,transparent);color:var(--fg)">{{b}}</button></div>'),
  ('iconb', '기호 단추', '기호만(＋ ↗ ⋯) · 올리면 이름', '<div class=row><button class=bx style="border:1px solid var(--line);border-radius:6px;width:28px;height:28px" title="{a}">＋</button><button class=bx style="border:1px solid var(--line);border-radius:6px;width:28px;height:28px" title="{b}">↗</button></div>'),
  ('link', '밑줄 글자', '본문 안 밑줄 글자', '<div class=row><a class=lk2 style="text-decoration:underline">{a}</a><a class=lk2 style="text-decoration:underline">{b}</a></div>')],
 'delete': [
  ('trash', '휴지통 기호', '줄 끝 🗑 — 올리면 빨강', '<div class=row><span>항목 한 줄</span><button class=bx title="{a}">🗑</button></div>'),
  ('menu', '⋯ 메뉴 안', '줄 끝 ⋯ 를 누르면 지우기가 나옴', '<div class=row><span>항목 한 줄</span><span class=col><button class=bx>⋯</button><span class=pop><b style="color:var(--g-red,#cf222e)">{a}</b></span></span></div>'),
  ('confirm', '두 번 눌러 확인', '한 번 누르면 «정말?» 으로 바뀜', '<div class=row><span>항목 한 줄</span><button class="b2 sm" style="color:var(--g-red,#cf222e);border-color:var(--g-red,#cf222e)">정말 {a}?</button></div>'),
  ('hover', '올리면 보이는 ✕', '평소엔 숨기고 줄에 올리면 ✕', '<div class=row style="background:color-mix(in srgb,var(--fg) 6%,transparent);padding:4px 8px;border-radius:6px;width:100%;justify-content:space-between"><span>항목 한 줄</span><button class=bx>✕</button></div>')],
 'fold': [
  ('band', '왼쪽 색 띠', '상자 왼쪽에 강조 색 띠', '<div class=col style="width:100%"><div class="fd bx2" style="border-left:4px solid var(--accent)"><b>{a}<i>⌄</i></b></div><div class="fd bx2" style="border-left:4px solid var(--accent)"><b>{b}<i>⌄</i></b></div></div>'),
  ('tint', '연한 바탕', '테두리 없이 연한 바탕 상자', '<div class=col style="width:100%"><div class=fd style="background:color-mix(in srgb,var(--fg) 7%,transparent);border-radius:8px"><b>{a}<i>⌄</i></b></div><div class=fd style="background:color-mix(in srgb,var(--fg) 7%,transparent);border-radius:8px"><b>{b}<i>⌄</i></b></div></div>'),
  ('pm', '＋ − 표시', '제목 왼쪽 ＋ / − · 선 구분', '<div class=col style="width:100%"><div class="fd ln2"><b style="justify-content:flex-start;gap:8px"><i>＋</i>{a}</b></div><div class="fd ln2"><b style="justify-content:flex-start;gap:8px"><i>−</i>{b}</b><p>열린 내용</p></div></div>'),
  ('head', '색 제목 줄', '제목 줄만 연한 강조색 바탕 · 내용은 흰 바탕', '<div class=col style="width:100%"><div class="fd bx2" style="overflow:hidden"><b style="background:color-mix(in srgb,var(--accent) 14%,transparent);color:var(--accent)">{a}<i>⌄</i></b><p style="padding-top:8px">열린 내용</p></div></div>')],
 'status': [
  ('icon', '기호 원', '✓ ! ? 원 기호 + 글', '<div class=row><span><i class=ic style="background:var(--accent)">✓</i>{a}</span><span><i class=ic style="background:var(--wait)">!</i>{b}</span></div>'),
  ('outline', '테두리 알약', '색 테두리 알약 · 바탕 없음', '<div class=row><b class=pl style="color:var(--accent);border:1px solid var(--accent)">{a}</b><b class=pl style="color:var(--wait-fg,var(--wait));border:1px solid var(--wait)">{b}</b></div>'),
  ('solid', '진한 배지', '색을 꽉 채운 배지 · 흰 글자', '<div class=row><b class=pl style="background:var(--accent);color:#fff">{a}</b><b class=pl style="background:var(--wait);color:#1a1400">{b}</b></div>'),
  ('bar', '왼쪽 막대', '글 앞에 짧은 색 막대', '<div class=row><span style="box-shadow:inset 3px 0 var(--accent);padding-left:8px">{a}</span><span style="box-shadow:inset 3px 0 var(--wait);padding-left:8px">{b}</span></div>')],
 'tag': [
  ('soft', '연한 색 칩', '강조색을 연하게 깐 칩', '<div class=row><b class=chip3 style="border:0;background:color-mix(in srgb,var(--accent) 15%,transparent);color:var(--accent)">{a}</b><b class=chip3 style="border:0;background:color-mix(in srgb,var(--accent) 15%,transparent);color:var(--accent)">{b}</b></div>'),
  ('hash', '# 글', '앞에 # 를 붙인 회색 글', '<div class=row><small class=mt>#{a}</small><small class=mt>#{b}</small></div>'),
  ('mono', '고정폭 상자', '날짜·숫자를 고정폭 작은 상자로', '<div class=row><code style="font-size:var(--fs-s);padding:1px 6px;border-radius:4px;background:color-mix(in srgb,var(--fg) 9%,transparent)">{a}</code><code style="font-size:var(--fs-s);padding:1px 6px;border-radius:4px;background:color-mix(in srgb,var(--fg) 9%,transparent)">{b}</code></div>'),
  ('iconm', '기호 + 글', '📅 날짜 · 🔗 출처처럼 기호로 종류를 알림', '<div class=row><small class=mt>📅 {a}</small><small class=mt>🔗 {b}</small></div>')],
 'input': [
  ('label', '위 이름 + 테두리', '칸 위에 작은 이름', '<span class=col style="gap:3px"><small class=mt>이름</small><span class="in bd">{a}</span></span>'),
  ('floatl', '테두리 위 이름', '이름이 테두리 선 위에 걸침', '<span class="in bd" style="position:relative;margin-top:6px">{a}<small style="position:absolute;top:-8px;left:8px;background:var(--soft,var(--surface));padding:0 4px;font-size:var(--fs-xs);color:var(--accent)">이름</small></span>'),
  ('pill', '둥근 칸', '끝이 둥근 입력 칸', '<span class="in bd" style="border-radius:99px">{a}</span>'),
  ('iconin', '기호 붙은 칸', '왼쪽에 🔍·📁 같은 기호', '<span class="in bd">📁 {a}</span>')],
 'tabs': [
  ('seg', '붙은 막대', '탭을 한 덩어리 칸으로', '<div class=seg><b class=on>{a}</b><b>{b}</b><b>{c}</b></div>'),
  ('folder', '폴더 탭', '위 모서리만 둥근 상자 · 지금 탭이 본문과 이어짐', '<div class=tb style="gap:2px"><b class=on style="box-shadow:none;border:1px solid var(--line);border-bottom-color:var(--soft,var(--surface));border-radius:6px 6px 0 0;margin-bottom:-1px">{a}</b><b>{b}</b><b>{c}</b></div>'),
  ('arrow', '화살표 단계', '단계 사이 › — 지금 단계 굵게', '<div class=row><b style="color:var(--mute);font-weight:400">{a}</b>›<b>{b}</b>›<b style="color:var(--mute);font-weight:400">{c}</b></div>'),
  ('dots', '점 진행', '●●○ 진행 점 + 지금 단계 이름', '<div class=row><span style="letter-spacing:3px;color:var(--accent)">●●<span style="color:var(--line)">○</span></span><b>{b}</b><small class=mt>2 / 3</small></div>')],
 'nav': [
  ('pill', '알약 채움', '지금 메뉴를 강조색 알약으로', '<div class=nv><b class=on style="background:var(--accent);color:#fff;border-radius:99px">{a}</b><b>{b}</b></div>'),
  ('icon', '기호 + 글', '메뉴마다 앞에 기호', '<div class=nv><b class=on>▤ {a}</b><b>✎ {b}</b></div>'),
  ('group', '작은 묶음 제목', '묶음 제목을 작은 대문자 회색으로', '<div class=nv><small class=mt style="letter-spacing:.08em;padding:0 10px">GROUP</small><b class=on>{a}</b><b>{b}</b></div>'),
  ('tree', '들여쓴 선', '묶음 아래 메뉴를 왼쪽 선으로 들여씀', '<div class=nv><b style="font-weight:700">{a}</b><b class=on style="margin-left:10px;box-shadow:inset 2px 0 var(--line);border-radius:0">{b}</b><b style="margin-left:10px;box-shadow:inset 2px 0 var(--line);border-radius:0">{c}</b></div>')],
 'notice': [
  ('banner', '진한 띠', '강조색 바탕에 흰 글 — 꼭 봐야 할 때', '<p class=nt style="padding:8px 12px;border-radius:6px;background:var(--wait);color:#1a1400;font-weight:600">{a}</p>'),
  ('card', '기호 카드', '왼쪽 기호 원 + 제목 + 한 줄', '<div class=row style="border:1px solid var(--line);border-radius:8px;padding:8px 10px;flex-wrap:nowrap"><i class=ic style="background:var(--wait)">!</i><span class=col style="gap:0"><b>주의</b><small class=mt>{a}</small></span></div>'),
  ('inline', 'ⓘ 작은 글', '제목 아래 작은 회색 ⓘ 글', '<small class=mt>ⓘ {a}</small>'),
  ('toast', '떠 있는 알림', '화면 구석에 잠깐 뜨는 상자', '<span style="padding:8px 12px;border-radius:8px;background:var(--fg);color:var(--bg);font-size:var(--fs-m);box-shadow:0 6px 16px #0004">{a}</span>')],
 'number': [
  ('slider', '밀대', '좌우로 끄는 밀대 + 숫자', '<span class=row style="flex-wrap:nowrap"><span style="width:120px;height:4px;border-radius:2px;background:linear-gradient(90deg,var(--accent) 40%,var(--line) 40%);position:relative"><i style="position:absolute;left:40%;top:-6px;width:14px;height:14px;border-radius:50%;background:var(--accent);margin-left:-7px"></i></span><b>3</b></span>'),
  ('chips', '수 칩', '자주 쓰는 수를 칩으로(1 2 3 5)', '<div class=row><b class=chip2>1</b><b class=chip2>2</b><b class="chip2 on">3</b><b class=chip2>5</b></div>'),
  ('big', '큰 숫자', '큰 숫자 위아래 ▴▾', '<span class=col style="align-items:center;gap:0"><small class=mt>▴</small><b style="font-size:var(--fs-xl)">3</b><small class=mt>▾</small></span>')],
 'link': [
  ('icon', '🔗 + 글', '앞에 🔗 기호', '<a class=lk2>🔗 {a}</a>'),
  ('btn', '작은 단추', '테두리 단추 + ↗', '<button class="b2 sm">{a} ↗</button>'),
  ('card', '링크 카드', '제목 + 주소를 작은 카드로', '<span class=col style="gap:0;border:1px solid var(--line);border-radius:8px;padding:6px 10px"><b class=lk2>{a} ↗</b><small class=mt>example.com/…</small></span>')],
 'table': [
  ('head', '색 머리 줄', '머리 줄만 연한 바탕', '<table class="tt ln3 hd"><tr><th>{a}</th><th>{b}</th></tr><tr><td>가</td><td>1</td></tr><tr><td>나</td><td>2</td></tr></table>'),
  ('cards', '줄마다 카드', '좁은 화면에서 줄을 카드로 쌓음', '<span class=col><span class="oc" style="flex-direction:row;gap:12px"><small class=mt>{a}</small>가 <small class=mt>{b}</small>1</span><span class="oc" style="flex-direction:row;gap:12px"><small class=mt>{a}</small>나 <small class=mt>{b}</small>2</span></span>'),
  ('compact', '촘촘한 줄', '줄 높이를 줄이고 숫자 오른쪽 정렬', '<table class="tt ln3" style="font-size:var(--fs-xs)"><tr><th>{a}</th><th style="text-align:right">{b}</th></tr><tr><td style="padding:2px 10px">가</td><td style="padding:2px 10px;text-align:right">1</td></tr><tr><td style="padding:2px 10px">나</td><td style="padding:2px 10px;text-align:right">2</td></tr></table>')],
}
for _f in FUNCS: _f['opts'] = _f['opts'] + EXTRA.get(_f['id'], [])

# 사이트 규칙(2026-12-01 사용자: 후보에서 고른 것이 사이트에 그대로 반영되게) — 설정 choices.rules
#   radius: 사이트 모서리 값 → 견본 전체를 그 값으로 그린다 · 0px 이면 «알약·둥근»이 이름인 후보는 뺀다(이름이 거짓이 되므로)
#   shadow: false → 떠 있는 그림자가 있는 후보를 뺀다(inset 선은 그림자가 아니라 막대·밑줄이라 남긴다)
#   forbid: ["기능id|후보id"] → 브리프가 금지한 꼴(예: 대문자 머리글)
DROP_SHADOW = re.compile(r'box-shadow:\s*0 \d|class="?[^">]*\b(fl2|pop)\b')
def rule_conflict(fid, oid, on, demo, rules):
    if not rules: return None
    if f'{fid}|{oid}' in (rules.get('forbid') or []): return '브리프 금지'
    if rules.get('radius') in ('0', '0px') and re.search('알약|둥근', on): return '둥근 모서리'
    if rules.get('shadow') is False and DROP_SHADOW.search(demo): return '그림자'
    return None
def rule_css(rules):
    r = (rules or {}).get('radius')
    return f'.opt .demo,.opt .demo *{{border-radius:{r}!important}}' if r not in (None, '') else ''

CSS = r"""
.whr{display:block;font-weight:600;color:var(--fg,inherit);margin-bottom:2px}

.autob.dif{color:var(--wait,#b58100)} .folb{margin-left:6px;font:inherit;font-size:var(--fs-s);padding:2px 8px;border-radius:6px;border:1px solid var(--line);background:none;color:inherit;cursor:pointer}

.autob{margin-left:auto;font-size:var(--fs-s);color:var(--accent);font-weight:600}

.lbody{display:flex;flex-direction:column;gap:8px;padding:10px} .lrow{display:grid;grid-template-columns:220px 1fr 24px 1fr 240px;gap:10px;align-items:start;padding:8px;border:1px solid var(--line);border-radius:8px}
.lrow.chg{border-color:color-mix(in srgb,var(--accent) 35%,var(--line))} .lrow.on{background:color-mix(in srgb,var(--accent) 8%,transparent);border-color:var(--accent)}
.lmeta{display:flex;flex-direction:column;gap:3px;font-size:var(--fs-s)} .lmeta span{color:var(--mute)} .larr{align-self:center;text-align:center;color:var(--mute)} .lw{max-height:240px;overflow:hidden}
.lpro{display:flex;flex-direction:column;gap:6px;font-size:var(--fs-s)} .lck{display:inline-flex;gap:6px;align-items:center;font-weight:600;cursor:pointer} .lkeep{color:var(--mute);font-size:var(--fs-s)} .fh .lck{margin-left:auto}
@media(max-width:900px){.lrow{grid-template-columns:1fr}.larr{display:none}}

.wfd{display:flex;flex-direction:column;gap:4px;width:100%;font-size:var(--fs-xs,11px)} .wfd .wb{border:1px solid var(--line);border-radius:4px;padding:3px 4px 4px;display:flex;flex-direction:column;gap:3px;min-height:14px;background:color-mix(in srgb,var(--fg) 3%,transparent)}
.wfd .wb{position:static;height:auto;width:auto;margin:0;box-sizing:border-box;align-self:stretch;flex-shrink:0} .wfd>*,.wfd .wg{flex-shrink:0} .wfd .wb>em{font-style:normal;color:var(--mute);line-height:1.1} .opt .demo.wfd{display:flex;flex-direction:column;align-items:stretch;justify-content:flex-start;max-height:460px;overflow:hidden} .wfd .wg{width:100%} .now img.shot{max-height:none;width:100%} .wfd .w-머리,.wfd .w-탭{border-style:dashed} .wfd .w-절{border-color:color-mix(in srgb,var(--accent) 60%,var(--line))} .wfd .w-표{background:repeating-linear-gradient(transparent 0 7px,var(--line) 7px 8px);min-height:34px}
.wfd .wl{display:block;height:5px;border-radius:3px;background:var(--line);margin:1px 0} .wfd .wm{font-style:normal;color:var(--mute);text-align:center;line-height:1} .wfd .wg{display:grid;gap:3px} .now2{margin-top:6px;max-height:420px;overflow:auto}

.lvh{margin:40px 0 4px;padding:8px 12px;border-left:6px solid var(--accent);background:var(--soft,rgba(127,127,127,.08));font-size:var(--fs-xl,20px)}
.sum .sumlv{grid-column:1/-1;background:none;border:0;padding:10px 0 2px;font-size:var(--fs-b,14px)}

:root{--fs-xs:11px;--fs-s:12px;--fs-m:13px;--fs-b:14px;--fs-l:16px;--fs-xl:24px}
body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--font,system-ui,sans-serif);font-size:var(--fs-b)}
main{max-width:1240px;margin:0 auto;padding:24px 16px 80px}
h1{font-size:var(--fs-xl);margin:0 0 6px} .lead{color:var(--mute);margin:0 0 16px;line-height:1.6}
.sum{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:6px;margin:0 0 24px}
.sum a{display:flex;gap:8px;align-items:center;padding:6px 10px;border-radius:8px;border-left:4px solid var(--fc);background:color-mix(in srgb,var(--fc) 9%,transparent);color:var(--fg);text-decoration:none;font-size:var(--fs-m)}
.sum a b{flex:1;font-weight:600} .sum a span{font-size:var(--fs-s);color:var(--mute)} .sum a .pk{color:var(--fc);font-weight:700}
section.fn{border:1px solid var(--line);border-left:5px solid var(--fc);border-radius:12px;margin:0 0 20px;background:var(--surface);overflow:hidden}
.fh{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:10px 16px;background:color-mix(in srgb,var(--fc) 13%,transparent);border-bottom:1px solid color-mix(in srgb,var(--fc) 30%,transparent)}
.fh .no{width:24px;height:24px;border-radius:50%;background:var(--fc);color:#fff;display:grid;place-items:center;font-size:var(--fs-s);font-weight:700;flex:none}
.fh h2{font-size:var(--fs-l);margin:0;color:var(--fc)} .fh .stat{font-size:var(--fs-s);color:var(--mute)} .fh .def{font-size:var(--fs-m);color:var(--fg);opacity:.85;flex:1 1 300px}
.fb{display:grid;grid-template-columns:minmax(220px,300px) 1fr;gap:14px;padding:14px 16px}
@media (max-width:820px){.fb{grid-template-columns:1fr}}
.lbl{display:inline-block;font-size:var(--fs-s);font-weight:700;padding:2px 10px;border-radius:99px;margin:0 0 8px}
.now{background:var(--bg);border:1px dashed var(--line);border-radius:10px;padding:10px}
.now .lbl{background:color-mix(in srgb,var(--mute) 18%,transparent);color:var(--mute)}
.now figure{margin:0 0 8px;display:flex;flex-direction:column;gap:3px} .now figure:last-child{margin:0}
.now img{max-width:100%;max-height:80px;object-fit:contain;object-position:left;display:block;border-radius:4px}
.now figcaption{font-size:var(--fs-xs);color:var(--mute)} .sv{font-size:var(--fs-s);color:var(--mute);margin:4px 0 0} .hsl{margin:4px 0 0;padding-left:18px;font-size:var(--fs-s);color:var(--mute)} .hsl li{margin:5px 0} .hsl b{color:var(--fg)}
.cand .lbl{background:color-mix(in srgb,var(--fc) 22%,transparent);color:var(--fc)}
.opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:10px}
.opt{border:1px solid var(--line);border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:8px;background:var(--bg);cursor:pointer}
.opt.on{border-color:var(--fc);box-shadow:0 0 0 2px color-mix(in srgb,var(--fc) 45%,transparent)}
.opt .demo{min-height:56px;display:flex;align-items:center;padding:8px;border-radius:8px;background:var(--soft,var(--surface));pointer-events:none}
.opt .ft{display:flex;gap:8px;align-items:center} .opt .tx{flex:1;min-width:0;font-size:var(--fs-s);color:var(--mute);line-height:1.4}
.opt .tx b{color:var(--fg);font-size:var(--fs-m);margin-right:6px}
.opt .bg2{font-size:var(--fs-xs);font-weight:700;padding:1px 7px;border-radius:99px;margin-right:4px}
.opt .cur{background:color-mix(in srgb,var(--mute) 22%,transparent);color:var(--fg)} .opt .rec{background:color-mix(in srgb,var(--fc) 22%,transparent);color:var(--fc)}
.pick{font:inherit;font-size:var(--fs-s);border:1px solid var(--line);background:var(--btn,var(--surface));color:var(--fg);border-radius:6px;padding:4px 10px;cursor:pointer;flex:none;white-space:nowrap}
.opt.on .pick{background:var(--fc);color:#fff;border-color:var(--fc)}
.nt2{font:inherit;font-size:var(--fs-m);width:100%;box-sizing:border-box;margin-top:10px;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px 10px}
/* 후보 견본 */
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap} .col{display:flex;flex-direction:column;gap:6px}
.oc{display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-weight:600;font-size:var(--fs-m);background:var(--bg)}
.oc small{font-weight:400;color:var(--mute);font-size:var(--fs-s)} .oc.on{border-color:var(--accent);outline:1px solid var(--accent);outline-offset:-2px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden} .seg b{padding:6px 12px;font-weight:500;font-size:var(--fs-m);border-right:1px solid var(--line)} .seg b:last-child{border:0} .seg b.on{background:var(--accent);color:#fff}
label{display:flex;gap:8px;align-items:center;font-size:var(--fs-m)} label small{color:var(--mute)}
.rd{width:14px;height:14px;border-radius:50%;border:1.5px solid var(--mute);display:inline-block} .rd.on{border:4px solid var(--accent)}
.ck{width:16px;height:16px;border-radius:4px;border:1.5px solid var(--mute);display:inline-grid;place-items:center;font-size:11px;font-style:normal;color:#fff} .ck.on{background:var(--accent);border-color:var(--accent)}
.chip2{border:1px solid var(--line);border-radius:99px;padding:4px 12px;font-weight:500;font-size:var(--fs-m)} .chip2.on{background:var(--accent);border-color:var(--accent);color:#fff}
.dd{display:inline-flex;justify-content:space-between;gap:24px;min-width:150px;padding:6px 10px;font-size:var(--fs-m);border-radius:6px} .dd i{font-style:normal;color:var(--mute)}
.dd.bd{border:1px solid var(--line);background:var(--bg)} .dd.fl{background:var(--sel,color-mix(in srgb,var(--fg) 8%,transparent))} .dd.ln{border-bottom:1px solid var(--mute);border-radius:0}
.pop{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:6px;background:var(--bg);box-shadow:0 6px 16px #0003;min-width:150px} .pop b{padding:5px 10px;font-weight:400;font-size:var(--fs-m)} .pop b:first-child{color:var(--accent);font-weight:600}
.b2{font:inherit;font-size:var(--fs-b);height:32px;padding:0 14px;border-radius:6px;border:1px solid var(--btn-line,var(--line));background:var(--btn,var(--surface));color:var(--fg)} .b2.sm{height:24px;padding:0 10px;font-size:var(--fs-s)} .b2.mute{color:var(--mute)}
.bt{font:inherit;font-size:var(--fs-m);border:0;background:none;color:var(--accent);padding:2px 4px} .bx{border:0;background:none;color:var(--mute);font-size:var(--fs-b)} .bx:hover{color:var(--g-red,#cf222e)}
.fd{width:100%} .fd b{display:flex;justify-content:space-between;padding:8px 12px;font-weight:600;font-size:var(--fs-m)} .fd i{font-style:normal;color:var(--mute)} .fd p{margin:0;padding:0 12px 10px;font-size:var(--fs-s);color:var(--mute)}
.fl2{border-radius:10px;background:var(--bg);box-shadow:0 1px 3px #0002;margin-bottom:8px} .fl2.open{box-shadow:0 6px 18px #0003}
.ln2{border-bottom:1px solid var(--line)} .bx2{border:1px solid var(--line);border-radius:8px;margin-bottom:6px}
.pl{padding:2px 10px;border-radius:99px;font-size:var(--fs-s)} .dt{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.mt{color:var(--mute);font-size:var(--fs-s)} .chip3{border:1px solid var(--line);border-radius:99px;padding:1px 8px;font-size:var(--fs-s);font-weight:500;color:var(--mute)}
.in{display:inline-block;min-width:200px;padding:6px 10px;font-size:var(--fs-m);border-radius:6px} .in.bd{border:1px solid var(--line);background:var(--bg)} .in.fl{background:var(--sel,color-mix(in srgb,var(--fg) 8%,transparent))} .in.ln{border-bottom:1px solid var(--mute);border-radius:0}
.tb{display:flex;gap:4px;border-bottom:1px solid var(--line)} .tb b{padding:6px 10px;font-weight:500;font-size:var(--fs-m);color:var(--mute)} .tb b.on{color:var(--fg);box-shadow:inset 0 -2px var(--accent)}
.tb.pl2{border:0} .tb.pl2 b.on{box-shadow:none;background:var(--accent);color:#fff;border-radius:99px}
.tb .nm{display:flex;gap:6px;align-items:center;box-shadow:none} .tb .nm i{font-style:normal;width:18px;height:18px;border-radius:50%;display:grid;place-items:center;font-size:var(--fs-xs);border:1px solid var(--mute)} .tb .nm.on{color:var(--fg)} .tb .nm.on i{background:var(--accent);color:#fff;border-color:var(--accent)}
.nv{display:flex;flex-direction:column;gap:2px;width:160px} .nv b{padding:4px 10px;font-weight:400;font-size:var(--fs-s);border-radius:6px} .nv b.on{background:var(--sel,color-mix(in srgb,var(--fg) 10%,transparent));font-weight:600}
.nv.br b.on{background:none;box-shadow:inset 3px 0 var(--accent);border-radius:0} .nv.bo b.on{background:none;color:var(--accent);font-weight:700}
.nt{margin:0;font-size:var(--fs-m)} .bx3{padding:8px 12px;border-radius:8px;background:color-mix(in srgb,var(--wait) 12%,transparent);border:1px solid color-mix(in srgb,var(--wait) 40%,transparent)} .bd3{padding:4px 12px;box-shadow:inset 3px 0 var(--wait)}
.st2{display:inline-flex;border:1px solid var(--line);border-radius:6px;overflow:hidden} .st2 b,.st2 i{padding:3px 10px;font-style:normal;font-size:var(--fs-m)} .st2 b{background:var(--btn,var(--surface))} .st2 i{border-left:1px solid var(--line);border-right:1px solid var(--line)}
.lk2{color:var(--accent);font-size:var(--fs-m);text-decoration:none}
.tt{border-collapse:collapse;font-size:var(--fs-s)} .tt th,.tt td{padding:4px 10px;text-align:left} .tt th{color:var(--mute);font-weight:600}
.ln3 tr+tr td{border-top:1px solid var(--line)} .zb tr:nth-child(odd) td{background:var(--sel,color-mix(in srgb,var(--fg) 6%,transparent))} .gd th,.gd td{border:1px solid var(--line)}
.pc{display:flex;flex-direction:column;gap:4px;font-size:var(--fs-s);font-weight:600;border:1px solid var(--line);border-radius:8px;padding:5px;position:relative} .pc i{display:grid;place-items:center;width:58px;height:38px;border-radius:5px;background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 30%,transparent),color-mix(in srgb,var(--fg) 8%,transparent));font-style:normal;color:#fff} .pc.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
.tl{display:flex;flex-direction:column;align-items:center;gap:2px;width:62px;padding:8px 4px;border:1px solid var(--line);border-radius:10px;font-size:var(--fs-s);font-weight:500} .tl i{font-style:normal;font-size:var(--fs-l)} .tl.on{border-color:var(--accent);color:var(--accent);background:color-mix(in srgb,var(--accent) 10%,transparent)}
.ls{display:flex;flex-direction:column;width:100%;border:1px solid var(--line);border-radius:8px;overflow:hidden} .ls b{display:flex;justify-content:space-between;padding:5px 10px;font-weight:400;font-size:var(--fs-m)} .ls b+b{border-top:1px solid var(--line)} .ls b.on{background:color-mix(in srgb,var(--accent) 12%,transparent);font-weight:600} .ls i{font-style:normal;color:var(--accent)}
.sw{justify-content:space-between;width:100%} .sw i{width:28px;height:16px;border-radius:99px;background:var(--line);position:relative} .sw i::after{content:'';position:absolute;top:2px;left:2px;width:12px;height:12px;border-radius:50%;background:#fff} .sw i.on{background:var(--accent)} .sw i.on::after{left:14px}
.ic{display:inline-grid;place-items:center;width:16px;height:16px;border-radius:50%;color:#fff;font-size:var(--fs-xs);font-style:normal;margin-right:6px;flex:none} .hd th{background:color-mix(in srgb,var(--accent) 12%,transparent)}
.opt .demo .tb,.opt .demo .row{flex-wrap:wrap}
.finb{margin-left:12px;padding:6px 16px;border:0;border-radius:6px;background:var(--prim,var(--accent));color:#fff;font-weight:700;cursor:pointer} .finb:disabled{background:var(--line);color:var(--mute);cursor:default}
.bar{position:sticky;bottom:0;background:var(--bg);border-top:1px solid var(--line);padding:10px 16px;text-align:center;font-size:var(--fs-m);color:var(--mute)}
"""

JS = r"""
const P={};let DBX=null,FIN=null;const $=s=>document.querySelector(s);
const PK=f=>{const v=P[f]||{};return v.picks||(v.pick?[v.pick]:[]);};   // 옛 기록(pick 하나)도 읽는다
function paint(){for(const f of FIDS){const L=PK(f);document.querySelectorAll(`[data-f="${f}"] .opt`).forEach(o=>{const on=L.includes(o.dataset.o);o.classList.toggle('on',on);o.querySelector('.pick').textContent=on?'✓ 고름':(ONE.includes(f)?'이것으로':'고르기');});
 const t=$(`[data-f="${f}"] .nt2`);if(t&&document.activeElement!==t)t.value=(P[f]||{}).note||'';const s=$(`#s_${f}`);if(s){s.textContent=(L.length&&(P[f]||{}).auto?'↑ ':'')+(L.length?L.map(o=>LBL[f+'|'+o]||o).join(' + '):'아직');s.classList.toggle('pk',!!L.length);}
 const sec=document.querySelector(`section[data-f="${f}"]`);if(sec){let a=sec.querySelector('.autob');const au=(P[f]||{}).auto,df=(P[f]||{}).diff,lv=x=>{const q=document.querySelector(`section[data-f="${x}"]`);return q&&q.dataset.lvn||'위 레벨';};
  if((au&&L.length)||df){if(!a){a=document.createElement('span');a.className='autob';sec.querySelector('.fh').appendChild(a);}
   a.innerHTML=au?`↑ ${lv(au)} 따라감 — 맞으면 그대로 두세요`:`⚠ 위 레벨(${lv(df)}) 고른 것과 다름 — 직접 고름 <button class=folb data-fol="${f}">위 레벨 따르기</button>`;a.classList.toggle('dif',!au);}else if(a)a.remove();}}
 const n=FIDS.filter(f=>PK(f).length).length;$('#cnt').textContent=`${n} / ${FIDS.length} 기능을 골랐습니다`+(DBX?' — 고를 때마다 저장됩니다.':' — ⚠️ 저장이 연결되지 않았습니다(이 창에만 남음).');
 const k=$('#fin');if(k){const done=FIN&&FIN.done,sent=FIN&&FIN.sent&&!done;k.disabled=!DBX||n<FIDS.length||sent;
  k.textContent=done?'✓ 확정 반영됨 — 다시 보내기':sent?'⏳ 반영 중 '+(FIN.at||'').slice(11,16):n<FIDS.length?`최종 확정 (${FIDS.length-n}개 남음)`:'최종 확정 — Claude 에게 보내기';}}
async function wake(text){try{const cm=await window.claude.use('comments');if(cm&&await cm.canSendToClaude()==='available'){await cm.sendToClaude({anchor:await cm.anchorFor(document.body),text});return true;}}catch(e){}return false;}
// 고른 견본의 실제 값 — 반영 뒤 사이트를 다시 재서 이 값과 다르면 실패(ui_inventory.py --expect). 열쇠 요소 = 견본 안 .on, 없으면 글이 있는 첫 요소
// shadow 판정은 ui_inventory 지문과 같다(boxShadow 가 none 이 아니면 그림자 — 안쪽 막대·고리 포함). 견본도 같은 잣대로 재야 대조가 맞는다
// shortcut: 열쇠 요소는 .on → 글 있는 첫 요소로 고른다 — 체크 상자처럼 표시 요소와 글 요소가 다른 꼴은 data-k 로 집어 줘야 정확하다
const KEYV=['borderTopWidth','borderLeftWidth','borderRadius','fontSize','fontWeight'];
function spec(f,o){const d=document.querySelector(`[data-f="${f}"] .opt[data-o="${o}"] .demo`);if(!d)return null;
 const k=d.querySelector('[data-k]')||d.querySelector('.on')||[...d.querySelectorAll('*')].find(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()));if(!k)return null;
 const c=getComputedStyle(k),r={};KEYV.forEach(x=>r[x]=c[x]);r.shadow=c.boxShadow!=='none';r.filled=!/rgba\(0, 0, 0, 0\)|transparent/.test(c.backgroundColor);return r;}
function expectOf(picks){const ex={};for(const f of FIDS){const L=picks[f]||[];if(!L.length||!OF[f])continue;
 if(f==='heading_scale'){const o=document.querySelector(`[data-f="${f}"] .opt[data-o="${L[0]}"]`);ex[f]={of:['제목'],lv:'',sizes:o?[...o.querySelectorAll('.demo span')].map(e=>getComputedStyle(e).fontSize):[]};continue;}
 ex[f]={of:OF[f][0],lv:OF[f][1],specs:L.map(o=>spec(f,o)).filter(Boolean)};}return ex;}
async function fin(){const picks={};FIDS.forEach(f=>picks[f]=PK(f));FIN={at:new Date().toISOString(),picks,expect:expectOf(picks),sent:true};paint();
 try{await DBX.doc(FK).set(FIN);}catch(e){$('#cnt').textContent='저장 실패: '+(e.code||e.message);return;}
 const ok=await wake(WAKE);
 if(!ok){FIN.sent=false;paint();$('#cnt').textContent='Claude 를 깨우지 못했습니다 — 채팅에 「확정했다」라고 알려 주세요(고른 것은 저장됨).';}}
async function prev(){const picks={};FIDS.forEach(f=>picks[f]=PK(f));try{await DBX.doc('final/preview').set({at:new Date().toISOString(),picks});}catch(e){}
 const ok=await wake('[디자인 2단계 미리보기] db final/preview 의 고른 것(지금까지)으로 운영판 대표 화면 1~2개를 다시 그려 이 화면의 «미리보기» 칸에 올림 — 확정 아님');$('#cnt').textContent=ok?'미리보기를 요청했습니다 — 잠시 뒤 맨 위 «미리보기»에 그림이 올라옵니다.':'Claude 를 깨우지 못했습니다 — 채팅에 「미리보기」라고 알려 주세요.';}
async function put(f){if(DBX){try{await DBX.doc(PC+'/'+f).set(P[f]);}catch(e){$('#cnt').textContent='저장 실패: '+(e.code||e.message);}}}
// 반영 기준(2026-11-25 사용자): 같은 기능은 레벨 위→아래로, «가장 가까운 위 레벨에서 사람이 고른 것»을 따른다.
// 사람이 고른 칸 = auto 표시가 없는 칸(이 기능 전에 고른 것 포함). 그 칸이 다시 아래의 기준이 되고, 위와 다르면 «위 레벨과 다름».
// 화면을 열 때와 고를 때마다 전부 다시 맞춘다 — 고른 순서와 상관없이 결과가 같다.
function resolve(){const T=typeof TREE!=='undefined'?TREE:{},ch=[],by={};Object.keys(T).forEach(g=>(by[T[g][0]]=by[T[g][0]]||[]).push(g));
 Object.values(by).forEach(G=>{G.sort((x,y)=>T[x][1]-T[y][1]);let carry=null,src=null;
  G.forEach(g=>{const v=P[g]||{},pk=PK(g);
   if(pk.length&&!v.auto){const d=carry&&JSON.stringify([...carry].sort())!==JSON.stringify([...pk].sort())?src:null;if((v.diff||null)!==d){v.diff=d;P[g]=v;}carry=pk;src=g;return;}
   if(!carry){if(v.auto){delete P[g];ch.push(g);}return;}
   const ok=new Set([...document.querySelectorAll(`[data-f="${g}"] .opt`)].map(o=>o.dataset.o)),L=carry.filter(o=>ok.has(o));
   if(!(v.auto===src&&JSON.stringify(v.picks)===JSON.stringify(L))){P[g]={picks:L,auto:src,at:new Date().toISOString()};ch.push(g);}});});
 return ch;}
async function sync(D){for(const g of D){if(P[g])await put(g);else if(DBX){try{await DBX.doc(PC+'/'+g).delete();}catch(e){}}}}
async function save(f){P[f]={...(P[f]||{}),at:new Date().toISOString()};delete P[f].pick;const D=resolve();paint();if(P[f])await put(f);else if(DBX){try{await DBX.doc(PC+'/'+f).delete();}catch(e){}}await sync(D.filter(g=>g!==f));}
document.addEventListener('click',e=>{const fb=e.target.closest('[data-fol]');if(fb){const f=fb.dataset.fol;delete P[f];save(f);return;}if(e.target.closest('#prev'))return prev();if(e.target.closest('#fin'))return fin();const o=e.target.closest('.opt');if(!o)return;const f=o.closest('[data-f]').dataset.f,id=o.dataset.o;
 let L=PK(f);L=L.includes(id)?L.filter(x=>x!==id):(ONE.includes(f)?[id]:[...L,id]);P[f]={...(P[f]||{}),picks:L};delete P[f].auto;delete P[f].own;save(f);});
document.addEventListener('change',e=>{const t=e.target.closest('.nt2');if(!t)return;const f=t.closest('[data-f]').dataset.f;P[f]={...(P[f]||{}),picks:PK(f),note:t.value};save(f);});
paint();
(async()=>{try{const db=await window.claude?.use?.('db');if(!db){paint();return;}DBX=db;db.collection(PC).onSnapshot(s=>{s.docs.forEach(d=>{P[d.id]={...d.data()};});const D=resolve();paint();sync(D);},()=>{});db.doc(FK).onSnapshot(d=>{FIN=d&&d.exists!==false&&d.data?d.data():FIN;paint();},()=>{});paint();}catch(e){paint();}})();
"""


def tokens(src):
    s = open(src, encoding="utf-8").read()
    out = re.findall(r'@media[^{]*prefers-color-scheme[^{]*\{\s*:root[^{]*\{[^}]*\}\s*\}', s)
    out += [m for m in re.findall(r':root[^{]*\{[^}]*\}', s) if '--fg' in m or '--bg' in m]
    return "\n".join(dict.fromkeys(out))


def gather(groups, of, lv=None):
    rows = []
    for key in of:
        name, _, tag = key.partition(':')
        rows += [r for r in groups.get(name, []) if (not tag or r['tag'] == tag) and (lv is None or r.get('lv', '') == lv)]
    return sorted(rows, key=lambda r: -r['count'])


def words(rows, eg):
    """견본에 넣을 그 프로젝트의 실제 글 세 개(짧고 겹치지 않는 것) — 모자라면 eg 로 채운다."""
    out = []
    for r in rows:
        for t in r.get('samples', []):
            t = t.strip()
            if 1 < len(t) <= 14 and re.search(r'\w', t) and t not in out: out.append(t)
    out += [e for e in eg if e not in out]
    return (out + ['', '', ''])[:3]


def fill(demo, w):
    return demo.replace('{a}', E(w[0])).replace('{b}', E(w[1] or w[0])).replace('{c}', E(w[2] or w[1] or w[0]))


# ── 1단계: 그룹별 레이아웃(2026-11-25 사용자 결정: 레이아웃 먼저) ─────────────────────────────
def tree_txt(T):   # 구성 나무를 한 줄 글로: 절(카드…(묶음))
    return ' · '.join(x['r'] + ('…' if x.get('n', 1) > 1 else '') + (f'[{x["c"]}열]' if x.get('c', 1) > 1 else '') + (f'({tree_txt(x["k"])})' if x.get('k') else '') for x in T)

def wf(T, d=0, cols=None, cut=9):   # 철사 그림 — 역할마다 회색 상자, 반복은 두 장 + …, cut 보다 깊으면 줄로
    out = []
    for x in T:
        if d >= cut:
            out.append('<i class=wl></i>'); continue
        inner = wf(x.get('k') or [], d + 1, x.get('c', 1), cut) if x.get('k') else ''
        box = f'<div class="wb w-{E(x["r"])}"><em>{E(x["r"])}</em>{inner}</div>'
        out.append(box + (box + '<em class=wm>…</em>' if x.get('n', 1) > 1 else ''))
    c = cols or 1
    return f'<div class=wg style="grid-template-columns:repeat({c},1fr)">{"".join(out)}</div>' if c > 1 else ''.join(out)

def _map(T, fn): return [fn(dict(x, k=_map(x.get('k') or [], fn))) for x in T]
def _top_secs(T): return sum(3 if x.get('n', 1) > 1 else 1 for x in T if x['r'] == '절')
def _has(T, r, rep=False): return any((x['r'] == r and (not rep or x.get('n', 1) > 1)) or _has(x.get('k') or [], r, rep) for x in T)

def _conv(T, mode):   # 어느 겹에 있든 반복 카드를 격자(3열) 또는 표 한 장으로
    o = []
    for x in T:
        x = dict(x, k=_conv(x.get('k') or [], mode))
        if x['r'] == '카드' and x.get('n', 1) > 1:
            x = {'r': '격자', 'c': 3, 'n': 1, 'k': [x, dict(x, n=1)]} if mode == 'grid' else {'r': '표', 'k': [], 'n': 1}
        o.append(x)
    return o

def lay_opts(L):   # 그 그룹의 구성에 맞는 후보만
    T, dep = L.get('tree') or [], L.get('depth') or 0
    head = [x for x in T if x['r'] in ('머리', '탭')]; body = [x for x in T if x['r'] not in ('머리', '탭')]
    secs = [x for x in body if x['r'] == '절']
    o = [('keep', '지금대로', f'구성 그대로(최대 {dep}겹)', wf(T))]
    if dep >= 3: o.append(('flat', '한 겹 줄이기', f'{dep}겹 → {dep-1}겹 — 가장 안쪽 상자를 줄 목록으로', wf(T, cut=dep - 1)))
    if dep >= 4: o.append(('flat2', '두 겹 줄이기', f'{dep}겹 → {dep-2}겹 — 카드 속 카드를 없앰', wf(T, cut=dep - 2)))
    if _has(T, '카드', True):
        o.append(('grid', '카드 격자', '반복 카드를 2~3열로 늘어놓음', wf(_conv(T, 'grid'))))
        o.append(('table', '카드 → 표', '반복 카드를 표 한 장의 줄로 — 누르면 펼침', wf(_conv(T, 'table'))))
    if _top_secs(body) >= 2:
        o.append(('tabs', '절 → 탭', '절마다 탭 하나 — 한 번에 한 절만', wf(head + [{'r': '탭', 'k': [], 'n': 1}] + secs[:1])))
        o.append(('toc', '왼쪽 목차 + 오른쪽 내용', '절 이름을 왼쪽에 — 누르면 오른쪽에 그 절', f'<div class=wg style="grid-template-columns:1fr 3fr">{wf([{"r": "목차", "k": [], "n": 2}])}<div>{wf(secs[:1])}</div></div>'))
    if _has(T, '카드') and not _has(T, '카드', True):
        o.append(('stack', '한 열 쌓기', '상자를 위에서 아래로 한 줄씩', wf(_map(T, lambda x: dict(x, c=1)))))
    rec = 'flat2' if dep >= 5 else 'flat' if dep >= 4 else 'toc' if _top_secs(body) >= 4 else 'keep'
    return o, rec if rec in [x[0] for x in o] else 'keep'

def norm_tree(T):   # 같은 역할이 이어지면 내용이 조금 달라도(표 / 표·묶음) 한 «여럿»으로 — 가장 풍부한 속을 남긴다
    o = []
    for x in T:
        x = dict(x, k=norm_tree(x.get('k') or []))
        if o and o[-1]['r'] == x['r']:
            p = o[-1]; o[-1] = dict(p if len(tree_txt([p])) >= len(tree_txt([x])) else x, n=2)
        else: o.append(x)
    return o

def _depth(T): return max((1 + _depth(x.get('k') or []) for x in T), default=0)

def regroup(lays):   # 메뉴마다 그룹 하나 — 그 메뉴의 화면이 가장 많이 쓰는 구성으로 정하고, 그 구성이 같은 메뉴끼리 묶는다
    per = {}
    for L in lays:
        t = norm_tree(L.get('tree') or []); k = json.dumps(t, ensure_ascii=False)
        for n in (L.get('names') or [L['name']]):
            d = per.setdefault(n, {}); e = d.setdefault(k, {'tree': t, 'views': [], 'shot': L.get('shot')}); e['views'] += L['views']
    G = {}
    for n, d in per.items():
        k, e = max(d.items(), key=lambda kv: len(kv[1]['views']))
        g = G.setdefault(k, {'name': n, 'names': [], 'tree': e['tree'], 'depth': _depth(e['tree']), 'shot': e['shot'], 'views': [], 'variants': 0, '_big': 0})
        g['names'].append(n); vs = sum(len(x['views']) for x in d.values()); g['views'] += [v for x in d.values() for v in x['views']]
        g['variants'] += len(d) - 1; g['depth'] = max(g['depth'], *(_depth(x['tree']) for x in d.values()))
        if len(e['views']) > g['_big']: g['shot'], g['_big'] = e['shot'], len(e['views'])
    return sorted(G.values(), key=lambda L: -len(L['views']))

# 레벨별 배치 정리(2026-11-25 사용자: 같은 레벨의 모든 레이아웃을 정리하고, 줄마다 제안 → 하나씩 또는 전체 선택)
LVN = [('페이지', '① 페이지 틀'), ('절', '② 절 안'), ('묶음', '③ 묶음 안'), ('카드', '④ 카드 안'), ('접기', '⑤ 접기 안')]
def _pat(K): return ' · '.join(x['r'] + ('…' if x.get('n', 1) > 1 else '') for x in K)

def level_rows(inv):   # {레벨: {패턴: {kids, views:set, names:set}}}
    R = {}
    def walk(T, lv, v, nm):
        if lv in dict(LVN):
            e = R.setdefault(lv, {}).setdefault(_pat(T), {'kids': T, 'views': set(), 'names': set()})
            e['views'].add(v); e['names'].add(nm)
            if len(tree_txt(T)) > len(tree_txt(e['kids'])): e['kids'] = T
        for x in T:
            if x.get('k'): walk(x['k'], x['r'], v, nm)
    for L in inv.get('layouts') or []:
        T = norm_tree(L.get('tree') or [])
        for v in L['views']: walk(T, '페이지', v, L.get('name', ''))
    return R

def propose(lv, K, base):   # 줄마다 제안 — (바꿀까, 한 줄 설명, 바뀐 뒤 자식 목록)
    rs = [x['r'] for x in K]; kinds = {r for r in rs if r not in ('머리', '탭')}
    if lv == '페이지':
        if _pat(K) == base: return False, '기준 — 가장 많이 쓰는 틀', K
        out = [x for x in K if x['r'] in ('머리', '탭')]
        if '탭' not in rs: out = out + [{'r': '탭', 'k': [], 'n': 1}]
        body = [x for x in K if x['r'] not in ('머리', '탭')]
        loose = [x for x in body if x['r'] != '절']
        secs = [x for x in body if x['r'] == '절'] or [{'r': '절', 'k': [], 'n': 1}]
        if loose: secs = [dict(secs[0], k=loose + (secs[0].get('k') or []))] + secs[1:]
        why = ([] if '탭' in rs else ['안내 탭을 넣어 기준 틀과 같게']) + (['절 밖에 떠 있는 ' + '·'.join(sorted({x['r'] for x in loose})) + ' 상자를 절 안으로'] if loose else [])
        return bool(why), ' · '.join(why) or '그대로', out + secs
    if lv == '묶음' and '절' in rs:
        return True, '묶음 안의 절 상자를 없애 한 겹 줄임', [y for x in K for y in (x.get('k') or [x])]
    if lv == '접기' and rs == ['묶음']:
        return True, '접기 안 묶음 상자를 없애 한 겹 줄임(카드 속 카드)', K[0].get('k') or [{'r': '줄', 'k': [], 'n': 2}]
    if lv == '절' and len(kinds) > 1:
        return True, '종류가 섞임 — 종류마다 절을 나눔', [{'r': '절', 'k': [x], 'n': 1} for x in K]
    return False, '그대로 — 이 레벨에서 흔한 배치', K

def level_sections(inv, shown, lbl):
    R = level_rows(inv); parts, summ = [], []
    for lv, title in LVN:
        rows = sorted((R.get(lv) or {}).items(), key=lambda kv: -len(kv[1]['views']))
        if not rows: continue
        base = rows[0][0]; body = []; nchg = 0
        for pat, e in rows:
            chg, why, after = propose(lv, e['kids'], base)
            rid = 'lv_' + hashlib.md5((lv + '|' + pat).encode()).hexdigest()[:8]
            names = sorted(e['names']); nm = ' · '.join(names[:3]) + (f' 외 {len(names) - 3}' if len(names) > 3 else '')
            before = f'<div class="wb w-{E(lv)}"><em>{E(lv)}</em>{wf(e["kids"], cut=2)}</div>'
            after_h = f'<div class="wb w-{E(lv)}"><em>{E(lv)}</em>{wf(after, cut=2)}</div>' if chg else '<p class=sv>바꾸지 않음</p>'
            if chg:
                nchg += 1; shown.append({'id': rid, 'lv': lv}); lbl[rid + '|yes'] = why
            ck = f'<label class=lck><input type=checkbox class=lyes data-r="{rid}"> 제안 받기</label>' if chg else '<span class=lkeep>기준·그대로</span>'
            body.append(f'<div class="lrow{" chg" if chg else ""}" data-f="{rid}"><div class=lmeta><b>{E(pat or "(비어 있음)")}</b><span>{len(e["views"])}화면 · {E(nm)}</span></div>'
                        f'<div class="wfd lw">{before}</div><div class=larr>→</div><div class="wfd lw">{after_h}</div><div class=lpro><span class=lbl>제안</span>{E(why)}{ck}</div></div>')
        allck = f'<label class=lck><input type=checkbox class=lall data-lv="{E(lv)}"> 이 레벨 제안 전체 선택 ({nchg})</label>' if nchg else '<span class=lkeep>바꿀 제안 없음 — 이미 한 가지</span>'
        parts.append(f'<section class=fn id="L_{E(lv)}" data-lv="{E(lv)}"><div class=fh><h2>{E(title)}</h2><span class=stat>지금 배치 {len(rows)}가지 · 바꿀 제안 {nchg}</span>{allck}</div><div class=lbody>{"".join(body)}</div></section>')
        summ.append(f'<a href="#L_{E(lv)}"><b>{E(title)}</b><span>배치 {len(rows)}가지</span><span>제안 {nchg}</span></a>')
    return parts, summ

LJS = r"""
const P={};let DBX=null,FIN=null;const $=s=>document.querySelector(s);
function paint(){FIDS.forEach(f=>{const c=document.querySelector(`.lyes[data-r="${f}"]`);if(c)c.checked=!!(P[f]&&P[f].yes);const r=c&&c.closest('.lrow');if(r)r.classList.toggle('on',c.checked);});
 document.querySelectorAll('.lall').forEach(a=>{const L=[...document.querySelectorAll(`[data-lv="${a.dataset.lv}"] .lyes`)];a.checked=L.length&&L.every(x=>x.checked);});
 const n=FIDS.filter(f=>P[f]&&P[f].yes).length;$('#cnt').textContent=`바꿀 제안 ${FIDS.length}개 중 ${n}개를 받기로 했습니다 — 받지 않은 줄은 그대로 둡니다`+(DBX?'.':' (⚠️ 저장 연결 안 됨).');
 const al=$('#allall');if(al)al.checked=n==FIDS.length&&n>0;
 const k=$('#fin');const done=FIN&&FIN.done,sent=FIN&&FIN.sent&&!done;k.disabled=!DBX||sent;k.textContent=done?'✓ 확정 반영됨 — 다시 보내기':sent?'⏳ 반영 중 '+(FIN.at||'').slice(11,16):`최종 확정 — 받기 ${n}개 반영`;}
async function wake(text){try{const cm=await window.claude.use('comments');if(cm&&await cm.canSendToClaude()==='available'){await cm.sendToClaude({anchor:await cm.anchorFor(document.body),text});return true;}}catch(e){}return false;}
async function setY(f,y){P[f]={yes:y,at:new Date().toISOString()};if(DBX){try{await DBX.doc('picks/'+f).set(P[f]);}catch(e){$('#cnt').textContent='저장 실패: '+(e.code||e.message);}}}
async function fin(){const picks={};FIDS.forEach(f=>picks[f]=!!(P[f]&&P[f].yes));FIN={at:new Date().toISOString(),picks,why:LBL,sent:true};paint();
 try{await DBX.doc(FK).set(FIN);}catch(e){$('#cnt').textContent='저장 실패: '+(e.code||e.message);return;}
 if(!await wake(WAKE)){FIN.sent=false;paint();$('#cnt').textContent='Claude 를 깨우지 못했습니다 — 채팅에 「확정했다」라고 알려 주세요(고른 것은 저장됨).';}}
document.addEventListener('change',e=>{const t=e.target;
 if(t.classList.contains('lyes')){setY(t.dataset.r,t.checked);paint();}
 else if(t.classList.contains('lall')){document.querySelectorAll(`[data-lv="${t.dataset.lv}"] .lyes`).forEach(c=>setY(c.dataset.r,t.checked));paint();}
 else if(t.id=='allall'){FIDS.forEach(f=>setY(f,t.checked));paint();}});
document.addEventListener('click',e=>{if(e.target.closest('#fin'))fin();});
paint();
(async()=>{try{const db=await window.claude?.use?.('db');if(!db){paint();return;}DBX=db;db.collection('picks').onSnapshot(s=>{s.docs.forEach(d=>{P[d.id]={...d.data()};});paint();},()=>{});db.doc(FK).onSnapshot(d=>{FIN=d&&d.exists!==false&&d.data?d.data():FIN;paint();},()=>{});paint();}catch(e){paint();}})();
"""

HSCALES = [('now', '지금 단계표', [24, 16, 16, 14]), ('calm', '차분하게', [22, 16, 15, 14]), ('strong', '단계 차이 크게', [28, 20, 16, 14]),
           ('compact', '촘촘하게', [20, 15, 14, 13]), ('flat3', '세 단계로', [24, 16, 14, 14])]
HLV = ['화면 제목', '절 제목', '묶음 제목', '칸 이름']
def where(views, VN, cut=4):   # 이 모양을 쓰는 화면 이름 — 브랜드만 다른 화면은 한 줄로 묶는다
    if VN and len(set(views)) >= 0.8 * len(VN): return f'거의 모든 화면({len(set(views))}/{len(VN)}개)'
    segs = [[x.strip() for x in str(VN.get(v, v)).split('›')] for v in views]; grp = {}
    for sg in segs:
        key = (sg[0], tuple(sg[2:])) if len(sg) >= 3 else (' › '.join(sg), ())
        grp.setdefault(key, []).append(sg[1] if len(sg) >= 3 else None)
    out = []
    for (a, rest), mids in grp.items():
        mids = list(dict.fromkeys(m for m in mids if m))
        mid = mids[0] if len(mids) == 1 else (f'{mids[0]} 외 {len(mids) - 1}' if mids else '')
        out.append(' › '.join([a] + ([mid] if mid else []) + list(rest)))
    out = [o.replace('<브랜드>', '각 브랜드') for o in out]
    return ' · '.join(out[:cut]) + (f' 외 {len(out) - cut}곳' if len(out) > cut else '')

def heading_rows(inv):   # 제목 크기·굵기마다 {px, w, count, views, samples} — 큰 것부터
    acc = {}
    for r in (inv.get('groups') or {}).get('제목', []):
        m = re.search(r'\|(\d+(?:\.\d+)?)px\|(\d+)\|', r.get('sig', ''))
        if not m: continue
        a = acc.setdefault((float(m.group(1)), int(m.group(2))), {'px': float(m.group(1)), 'w': int(m.group(2)), 'count': 0, 'views': [], 'samples': []})
        a['count'] += r.get('count', 0)
        a['views'] += [v for v in r.get('views', []) if v not in a['views']]
        a['samples'] += [s for s in r.get('samples', []) if s not in a['samples']][:max(0, 3 - len(a['samples']))]
    return sorted(acc.values(), key=lambda a: (-a['px'], -a['w']))

def heading_now(rows):   # «지금 단계표» = 많이 쓰는 크기 넷을 큰 순으로(고정값을 «지금»이라 부르지 않는다)
    by = {}
    for a in rows: by[a['px']] = by.get(a['px'], 0) + a['count']
    top = sorted(by, key=lambda p: -by[p])[:4]
    return sorted((int(p) if p == int(p) else p for p in top), reverse=True) + [14] * (4 - len(top))

def heading_scale(inv, shown, lbl, VN=None):   # 제목은 레벨마다 고르지 않고 크기 순서 하나로 — 뒤집힘 방지
    VN = VN or {}
    rows = heading_rows(inv)
    # 크기마다 «몇 곳 · 쓰는 곳 · 예» — 크기만 나열하면 어디를 바꾸는지 모른다(2026-12-01 사용자 지적)
    now = ''.join(f'<li><b>{a["px"]:g}px · {a["w"]}</b> {a["count"]}곳 · 쓰는 곳 {E(where(a["views"], VN))}'
                  f'{" · 예: " + E(" / ".join(a["samples"][:2])) if a["samples"] else ""}</li>' for a in rows)
    now = f'<ul class=hsl>{now}</ul>' if now else '<p class=sv>없음</p>'
    fid = 'heading_scale'; k = len(shown) + 1; shown.append({'id': fid, 'one': True}); opts = []
    for oid, on, L in [('now', '지금 많이 쓰는 크기', heading_now(rows))] + HSCALES[1:]:
        lbl[fid + '|' + oid] = on
        demo = '<div class=col style="width:100%;gap:4px">' + ''.join(f'<span style="font-size:{px}px;font-weight:{700 if j < 3 else 600}">{HLV[j]} {px}</span>' for j, px in enumerate(L)) + '</div>'
        opts.append(f'<div class=opt data-o="{oid}"><div class=demo>{demo}</div><div class=ft><div class=tx>{"<span class=\"bg2 rec\">★ 지금</span>" if oid == "now" else ""}<b>{E(on)}</b>{" › ".join(map(str, L))}</div><button class=pick>이것으로</button></div></div>')
    sec = (f'<section class=fn id="f_{fid}" data-f="{fid}"><div class=fh><span class=no>{k}</span><h2>제목 크기 단계표 — 레벨마다 따로 고르지 않음</h2>'
           f'<span class=def>제목 크기 순서를 한 번에 정합니다 — 뒤집히지 않게</span></div><div class=fb><div class=now><span class=lbl>지금 제목 크기 · 큰 순 · 쓰는 곳</span>{now}</div><div class=cand><span class=lbl>단계표 — 하나만 고름</span><div class=opts>{"".join(opts)}</div>'
           f'<input class=nt2 placeholder="바꿀 점(선택)"></div></div></section>')
    return sec, f'<a href="#f_{fid}"><b>{k}. 제목 크기 단계표</b><span>하나</span><span id="s_{fid}">아직</span></a>'

def layout_sections(inv, crops, shown, lbl):
    lays = regroup(inv.get('layouts') or []); lp, ls = [], []
    for i, L in enumerate(lays):
        fid = f'lay_{i}'; k = len(shown) + 1; shown.append({'id': fid, 'one': True}); fc = f'hsl({(k * 47 + 200) % 360} 62% 52%)'
        p = os.path.join(crops, L.get('shot', '') + '.jpg')
        img = f'<img class=shot alt="" src="data:image/jpeg;base64,{base64.b64encode(open(p, "rb").read()).decode()}">' if L.get('shot') and os.path.exists(p) else ''
        nm = L.get('names') or [L['name']]; title = ' · '.join(nm[:3]) + (f' 외 {len(nm) - 3}' if len(nm) > 3 else '')
        opts, rec = lay_opts(L); ob = []
        for oid, on, od, demo in opts:
            lbl[fid + '|' + oid] = on
            ob.append(f'<div class=opt data-o="{oid}"><div class="demo wfd">{demo}</div><div class=ft><div class=tx>{"<span class=\"bg2 rec\">★ 추천</span>" if oid == rec else ""}<b>{E(on)}</b>{E(od)}</div><button class=pick>고르기</button></div></div>')
        lp.append(f'<section class=fn id="f_{fid}" data-f="{fid}" style="--fc:{fc}"><div class=fh><span class=no>{k}</span><h2>{E(title)}</h2>'
                  f'<span class=stat>같은 구성 화면 {len(L["views"])}개 · 최대 {L.get("depth") or "?"}겹{f" · 내용 상태에 따른 변형 {L[chr(118)+'ariants']}가지 더" if L.get("variants") else ""}</span><span class=def>구성: {E(tree_txt(L.get("tree") or []))[:400]}</span></div><div class=fb>'
                  f'<div class=now><span class=lbl>지금 모습(첫 화면 위쪽)</span><figure>{img}</figure><span class=lbl>지금 구성(철사 그림)</span><div class="wfd now2">{wf(L.get("tree") or [])}</div></div>'
                  f'<div class=cand><span class=lbl>레이아웃 — 하나만 고름</span><div class=opts>{"".join(ob)}</div>'
                  f'<input class=nt2 placeholder="이 그룹에서 바꿀 배치·예외(선택)"></div></div></section>')
        ls.append(f'<a href="#f_{fid}" style="--fc:{fc}"><b>{k}. {E(title)}</b><span>화면 {len(L["views"])} · {L.get("depth") or "?"}겹</span><span id="s_{fid}">아직</span></a>')
    return lp, ls


def page(inv, crops, tok, title, cfg=None, stage='all'):
    cfg = cfg or {}; cur = cfg.get('current', {}); recs = cfg.get('rec', {}); skip = set(cfg.get('skip', []))
    groups = inv['groups']; parts = []; summ = []; lbl = {}; shown = []
    # 레벨(2026-11-25 사용자: 메인 메뉴 › 하위 메뉴 › 그 하부 — 같은 레벨 안에서만 맞춘다). 레벨이 없으면 예전처럼 한 덩어리
    VN = {v['view']: v.get('name') or v['view'] for v in inv.get('views', [])}
    LV = [] if stage == 'layout' else (sorted({r.get('lv', '') for L in groups.values() for r in L}) or [''])
    for li, lv in enumerate(LV):
      lvp, lvs = [], []
      for f0 in FUNCS:
        rows = gather(groups, f0['of'], lv); n = sum(r['count'] for r in rows)
        if f0['id'] in skip or (not n and not cfg.get('keep_empty')): continue   # 그 레벨에 없는 기능은 묻지 않는다
        if stage == 'parts' and f0['id'] == 'heading': continue   # 제목은 레벨마다 따로 고르지 않고 크기 단계표 하나로(2026-11-25 사용자)
        f = dict(f0, id=f0['id'] if len(LV) == 1 else f"{f0['id']}_L{li}", base=f0['id'], li=li, lvname=lv)
        shown.append(f); k = len(shown); fc = f'hsl({(k * 47 + 200) % 360} 62% 52%)'
        scr = len({v for r in rows for v in r['views']}); nsh = len({r.get('sig_nc', r.get('sig')) for r in rows})
        figs = []
        for r in rows[:6]:
            img = ''
            p = os.path.join(crops, (r.get('crop') or '') + '.png')
            if r.get('crop') and os.path.exists(p):
                img = f'<img alt="" src="data:image/png;base64,{base64.b64encode(open(p, "rb").read()).decode()}">'
            figs.append(f'<figure>{img}<figcaption><b class=whr>쓰는 곳 · {E(where(r["views"], VN))}</b>{r["count"]}곳 · 예: {E(" / ".join(r["samples"][:2]) or r["tag"].lower())}</figcaption></figure>')
        more = f'<p class=sv>그 밖 {len(rows) - 6}가지 생략</p>' if len(rows) > 6 else ''
        w = words(rows, f['eg']); cl = cur.get(f['base']) or []; cl = [cl] if isinstance(cl, str) else cl   # 지금 씀은 하나 또는 여럿
        rules = cfg.get('rules') or {}
        fo = [o for o in f['opts'] if not rule_conflict(f['base'], o[0], o[1] + ' ' + o[2], o[3], rules)]
        cut = len(f['opts']) - len(fo)
        rec = recs.get(f['base']) or (cl[0] if cl else f['rec'])
        if rec not in [o[0] for o in fo] and fo: rec = fo[0][0]
        opts = []
        for oid, on, od, demo in fo:
            lbl[f['id'] + '|' + oid] = on
            badge = ('<span class="bg2 cur">지금 씀</span>' if oid in cl else '') + ('<span class="bg2 rec">★ 추천</span>' if oid == rec else '')
            opts.append(f'<div class=opt data-o="{oid}"><div class=demo>{fill(demo, w)}</div><div class=ft><div class=tx>{badge}<b>{E(on)}</b>{E(od)}</div><button class=pick>고르기</button></div></div>')
        how = '하나만 고름' if f.get('one') else '여럿 고를 수 있음 — 함께 고른 것은 같은 디자인 계열로 맞춰 쓰임새별로 씀'
        lvp.append(f'<section class=fn id="f_{f["id"]}" data-f="{f["id"]}" data-lvn="{E(lv)}" style="--fc:{fc}"><div class=fh><span class=no>{k}</span><h2>{E(f["name"])}</h2>'
                     f'<span class=stat>{n}곳 · 화면 {scr}개 · 지금 모양 {nsh}가지</span><span class=def>{E(f["what"])}</span></div><div class=fb>'
                     f'<div class=now><span class=lbl>지금 쓰는 모양 · 많이 쓴 순</span>{"".join(figs) or "<p class=sv>없음</p>"}{more}</div>'
                     f'<div class=cand><span class=lbl>후보 — {how}</span>{f"<p class=sv>사이트 규칙에 어긋나는 후보 {cut}개는 뺐습니다.</p>" if cut else ""}<div class=opts>{"".join(opts)}</div>'
                     f'<input class=nt2 placeholder="고친 점·예외·여럿 골랐다면 어디에 무엇을 쓸지(선택)"></div></div></section>')
        lvs.append(f'<a href="#f_{f["id"]}" style="--fc:{fc}"><b>{k}. {E(f["name"])}</b><span>{nsh}가지</span><span id="s_{f["id"]}">아직</span></a>')
      if lvp:
        hd = f'<h2 class=lvh id="lv{li}">레벨 {E(lv)}</h2><p class=sv>이 레벨 안에서만 모양을 맞춥니다 — 다른 레벨과는 크기·무게가 달라도 됩니다.</p>' if lv else ''
        parts.append(hd + ''.join(lvp)); summ.append((f'<a class=sumlv href="#lv{li}"><b>{E(lv)}</b></a>' if lv else '') + ''.join(lvs))
    lays = inv.get('layouts') or []
    if stage == 'parts':   # 제목 크기 단계표 하나 + 확정 전 미리보기
        hs = heading_scale(inv, shown, lbl, VN); parts.insert(0, hs[0]); summ.insert(0, hs[1])
    if stage == 'layout':
        lp, ls = level_sections(inv, shown, lbl)
        parts.append('<p class=sv><label class=lck><input type=checkbox id=allall> 모든 레벨 제안 전체 선택</label></p>' + ''.join(lp)); summ.append(''.join(ls))
    elif lays and stage == 'all':
        lp, ls = [], []
        from collections import Counter
        dup, seen_n = Counter(str(L['name']) for L in lays), Counter()
        for L in lays:   # 이름이 겹치면(같은 메뉴의 단계 화면 등) 순번을 붙인다
            nm = str(L['name']); seen_n[nm] += 1
            if dup[nm] > 1: L['name'] = f'{nm} · {seen_n[nm]}단계'
        for i, L in enumerate(lays):
            fid = f'lay_{i}'; k = len(shown) + 1; shown.append({'id': fid, 'one': True}); fc = f'hsl({(k * 47 + 200) % 360} 62% 52%)'
            p = os.path.join(crops, L.get('shot', '') + '.jpg')
            img = f'<img alt="" src="data:image/jpeg;base64,{base64.b64encode(open(p, "rb").read()).decode()}">' if L.get('shot') and os.path.exists(p) else ''
            lvtx = ' · '.join(f'{E(a or "-")} {b}' for a, b in sorted((L.get('lv') or {}).items()))
            rec = (cfg.get('layout_rec') or {}).get(str(L['key']), 'stack')
            opts = []
            for oid, on, od, demo in LAYOUTS:
                lbl[fid + '|' + oid] = on
                opts.append(f'<div class=opt data-o="{oid}"><div class=demo>{demo}</div><div class=ft><div class=tx>{"<span class=\"bg2 rec\">★ 추천</span>" if oid == rec else ""}<b>{E(on)}</b>{E(od)}</div><button class=pick>고르기</button></div></div>')
            lp.append(f'<section class=fn id="f_{fid}" data-f="{fid}" style="--fc:{fc}"><div class=fh><span class=no>{k}</span><h2>{E(str(L["name"]))}</h2>'
                      f'<span class=stat>같은 틀 화면 {len(L["views"])}개</span><span class=def>레벨별 요소 수: {lvtx or "-"}</span></div><div class=fb>'
                      f'<div class=now><span class=lbl>지금 모습(첫 화면 위쪽)</span><figure>{img}</figure></div>'
                      f'<div class=cand><span class=lbl>레이아웃 — 하나만 고름</span><div class=opts>{"".join(opts)}</div>'
                      f'<input class=nt2 placeholder="이 메뉴에서 바꿀 배치·예외(선택)"></div></div></section>')
            ls.append(f'<a href="#f_{fid}" style="--fc:{fc}"><b>{k}. {E(str(L["name"]))}</b><span>화면 {len(L["views"])}</span><span id="s_{fid}">아직</span></a>')
        parts.append('<h2 class=lvh id="lays">메뉴별 레이아웃 — 부품을 고른 뒤 메뉴마다 배치를 정합니다</h2><p class=sv>위 레벨별 부품이 들어갈 자리입니다. 같은 틀을 쓰는 화면(예: 브랜드마다의 대본)은 한 메뉴로 묶었습니다.</p>' + ''.join(lp))
        summ.append('<a class=sumlv href="#lays"><b>메뉴별 레이아웃</b></a>' + ''.join(ls))
    nv = len(inv['views']); ne = sum(r['count'] for L in groups.values() for r in L); ns = sum(len(L) for L in groups.values())
    note = f' 「지금 씀」은 {E(cfg["current_note"])}.' if cfg.get('current_note') else ''
    FK = {'layout': 'final/layout', 'parts': 'final/parts'}.get(stage, 'final/now')
    WAKE = {'layout': '[디자인 1단계 확정 · 레이아웃] db final/layout 의 그룹별 레이아웃(lay_*)을 /design choose 흐름 3단계대로 반영 — 그룹마다 고친 화면을 띄워 확인 · 최대 겹 수 가드 → 다시 전수 조사 → 2단계(뜻 기준 레벨 부품) 고르기 화면 → final/layout 에 done·result',
            'parts': '[디자인 2단계 확정 · 부품] db final/parts 의 레벨+기능별 부품을 반영 — 같은 레벨 안에서만 통일 · 제목은 크기 단계표 · 공용 부품·가드 → --save-baseline → /design check → final/parts 에 done·result'}.get(stage, '[디자인 최종 확정] db final/now 의 고른 것을 /design choose 대로 적용 → final/now 에 done·result')
    tree = {f['id']: [f.get('base', f['id']), f.get('li', 0)] for f in shown}   # 상위 레벨 고르기 → 하위 레벨 같은 기능 자동(2026-11-25 사용자)
    js = (f'const PC={json.dumps("parts" if stage == "parts" else "picks")};const TREE={json.dumps(tree)};const FK={json.dumps(FK)};const WAKE={json.dumps(WAKE, ensure_ascii=False)};const FIDS={json.dumps([f["id"] for f in shown])};const ONE={json.dumps([f["id"] for f in shown if f.get("one")])};'
          f'const LBL={json.dumps(lbl, ensure_ascii=False)};' + (LJS if stage == 'layout' else JS))
    js = f'const OF={json.dumps({f["id"]: [f.get("of", ["제목"]), f.get("lvname", "")] for f in shown}, ensure_ascii=False)};' + js
    return (f'<title>{E(title)}</title><style>{tok}\n{CSS}\n{rule_css(cfg.get("rules"))}</style><main><h1>{E(title)}</h1>'
            + (f'<p class=lead>화면 {nv}개를 실제로 띄워 페이지마다 구성(절·카드·묶음·표의 겹과 배치)을 뽑고, 레벨(페이지 틀 › 절 안 › 묶음 안 › 카드 안 › 접기 안)마다 지금 쓰는 배치를 모두 줄로 정리했습니다. 줄마다 제안(바꿀 배치)을 달았으니 하나씩 «제안 받기»를 체크하거나 레벨·전체로 한 번에 고르세요. 받지 않은 줄은 그대로 둡니다. «최종 확정»을 누르면 반영한 뒤 2단계(레벨별 부품) 화면을 드립니다.</p>' if stage == 'layout' else
            f'<p class=lead>화면 {nv}개를 실제로 띄워 보이는 요소 {ne}개를 뽑았고, 하는 일별로 {len(shown)}가지 기능으로 묶었습니다(지금 모양 {ns}가지). '
            f'기능마다 후보를 고르세요 — 지금 프로젝트에서 함께 쓰는 방식이 있으면 여럿 고르면 같은 디자인 계열로 맞춥니다. 견본은 이 프로젝트의 색과 실제 화면 글로 그렸습니다.{note}</p>')
            + f'<div class=sum>{"".join(summ)}</div>'
            f'{"".join(parts)}</main><div class=bar><span id=cnt></span> {"<button id=prev class=finb>미리보기 요청</button> " if stage == "parts" else ""}<button id=fin class=finb disabled>최종 확정</button></div><script>{js}</script>')


def selftest():
    inv = {'views': [{'view': 'a', 'n': 2}], 'groups': {'하나 고르기': [{'f': '하나 고르기', 'tag': 'SELECT', 'count': 3, 'views': ['a'], 'samples': ['서울역'], 'crop': ''},
                                                                        {'f': '하나 고르기', 'tag': 'BUTTON', 'count': 2, 'views': ['a'], 'samples': ['y'], 'crop': ''}]}}
    assert len(gather(inv['groups'], ['하나 고르기:SELECT'])) == 1 and len(gather(inv['groups'], ['하나 고르기:BUTTON'])) == 1
    h = page(inv, '/nonexistent', ':root{--bg:#fff}', '시험', {'current': {'dropdown': 'fill'}})
    h2 = page(inv, '/nonexistent', ':root{--bg:#fff}', '시험', {'current': {'single': ['radio', 'pic']}})
    assert h2.count('지금 씀') == 2, '지금 씀을 여럿 표시하지 못함'
    assert h.count('<section class=fn') == 2 and '3곳' in h, '프로젝트에 있는 기능만 보여야 함'
    assert '서울역' in h, '견본에 프로젝트의 실제 글이 들어가지 않음'
    assert '지금 씀' in h, '지금 쓰는 모양 표시가 없음'
    assert all(f['rec'] in [o[0] for o in f['opts']] for f in FUNCS), '추천이 후보에 없음'
    assert len({f['id'] for f in FUNCS}) == len(FUNCS)
    assert all(len({o[0] for o in f['opts']}) == len(f['opts']) and len(f['opts']) >= 5 for f in FUNCS), '후보 이름 겹침 또는 후보 5개 미만'
    assert 'id=fin' in h and "doc(FK)" in h and 'const FK="final/now"' in h and 'sendToClaude' in h, '최종 확정 단추·확정 기록·Claude 깨우기 중 빠진 것이 있음'
    assert 'const ONE=["dropdown"]' in h, '하나만 고르는 기능 표시가 없음'
    assert "'이것으로'" in h and "'고르기'" in h and '✓ 고름' in h and '하나만 고름' in h, '후보 단추 글 규칙(이것으로·고르기·✓ 고름·하나만 고름)이 빠짐'
    lvinv = {'views': [{'view': 'a', 'n': 2}], 'groups': {'제목': [{'tag': 'H2', 'count': 2, 'views': ['a'], 'samples': ['절'], 'crop': '', 'lv': '② 절', 'sig_nc': 'x'},
                                                             {'tag': 'B', 'count': 5, 'views': ['a'], 'samples': ['카드'], 'crop': '', 'lv': '③ 카드', 'sig_nc': 'y'}]}}
    h3 = page(lvinv, '/nonexistent', ':root{--bg:#fff}', '시험')
    assert h3.count('class=lvh') == 2 and 'heading_L0' in h3 and 'heading_L1' in h3, '레벨마다 따로 고르게 나누지 않음'
    lvinv['layouts'] = [{'key': 'k', 'name': '대본', 'shot': '', 'views': ['a', 'b'], 'lv': {'② 절': 3}}]
    h4 = page(lvinv, '/nonexistent', ':root{--bg:#fff}', '시험')
    assert 'lay_0' in h4 and '"lay_0"' in h4.split('const ONE=')[1].split(';')[0] and '한 열 쌓기' in h4, '메뉴별 레이아웃 고르기가 없거나 하나만 고르기가 아님'
    lvinv['layouts'] = [{'key': 'k', 'name': '대본', 'names': ['대본', '제작'], 'shot': '', 'views': ['a', 'b'], 'depth': 4,
                         'tree': [{'r': '머리', 'k': [], 'n': 1}, {'r': '절', 'n': 2, 'k': [{'r': '카드', 'n': 2, 'k': [{'r': '묶음', 'n': 1, 'k': [{'r': '표', 'k': [], 'n': 1}]}]}]}]}]
    h5 = page(lvinv, '/nonexistent', ':root{--bg:#fff}', '시험', stage='layout')
    assert 'class=lvh id="lv' not in h5 and 'final/layout' in h5 and 'id=allall' in h5 and 'id="L_페이지"' in h5, '1단계 화면에 부품이 섞였거나 전체 선택이 없음'
    R = level_rows(lvinv); assert set(R) >= {'페이지', '절', '카드', '묶음'}, '레벨별 배치를 모으지 못함'
    assert propose('페이지', [{'r': '머리', 'k': [], 'n': 1}, {'r': '절', 'k': [], 'n': 1}], '머리 · 탭 · 절')[0], '탭 빠진 페이지 틀을 제안하지 못함'
    assert propose('접기', [{'r': '묶음', 'k': [{'r': '표', 'k': [], 'n': 1}], 'n': 1}], '')[2][0]['r'] == '표', '접기 안 묶음 겹 줄이기 제안이 틀림'
    h6 = page(lvinv, '/nonexistent', ':root{--bg:#fff}', '시험', stage='parts')
    assert 'lay_0' not in h6 and 'final/parts' in h6, '2단계 화면에 레이아웃이 섞임'
    a = {'r': '카드', 'n': 1, 'k': [{'r': '표', 'k': [], 'n': 1}]}; b2 = {'r': '카드', 'n': 2, 'k': [{'r': '표', 'k': [], 'n': 1}, {'r': '묶음', 'k': [], 'n': 1}]}
    g = regroup([{'name': 'x', 'views': ['1'], 'tree': [{'r': '절', 'n': 1, 'k': [a, b2]}]}, {'name': 'y', 'views': ['2'], 'tree': [{'r': '절', 'n': 1, 'k': [b2]}]}])
    assert len(g) == 1 and len(g[0]['views']) == 2, '내용만 조금 다른 같은 구성을 한 그룹으로 묶지 못함'
    T0 = [{'r': '카드', 'n': 2, 'k': []}]
    assert _conv(T0, 'table')[0]['r'] == '표' and _conv(T0, 'grid')[0]['c'] == 3, '맨 위 겹의 반복 카드를 바꾸지 못함'
    assert 'heading_scale' in h6 and 'id=prev' in h6 and 'heading_L' not in h6, '2단계에 제목 단계표·미리보기가 없거나 제목을 레벨마다 묻고 있음'
    assert h6.split('id="f_heading_scale"')[1].split('</section>')[0].count('class=now') == 1, '제목 단계표에 «지금» 칸이 없어 후보가 한 줄로 몰림'
    assert 'const TREE=' in h6 and 'function resolve(' in h6 and 'data-fol' in h6, '상위 레벨 고르기를 하위 레벨에 따라가게 하는 장치가 없음'
    assert where(['a', 'b', 'c'], {'a': 'C › T › 대본', 'b': 'C › D › 대본', 'c': 'R › Ref', 'd': 'x', 'e': 'y'}) == 'C › T 외 1 › 대본 · R › Ref' and where(['a'], {'a': 'x'}).startswith('거의 모든'), '쓰는 곳 묶기가 틀림'
    hinv = {'groups': {'제목': [{'sig': 'H1|x|x|0px|0px|0px|0px 0px|32px|700|x|', 'count': 3, 'views': ['v1'], 'samples': ['작업실']},
                               {'sig': 'H2|x|x|0px|0px|0px|0px 0px|14px|700|x|', 'count': 9, 'views': ['v1', 'v2'], 'samples': ['번호']}]}}
    hsec = heading_scale(hinv, [], {}, {'v1': '메일', 'v2': '설정', 'v3': 'a', 'v4': 'b', 'v5': 'c'})[0].split('class=now>')[1].split('class=cand')[0]
    assert '쓰는 곳 메일' in hsec and '9곳' in hsec and '-:' not in hsec, '제목 단계표 «지금» 칸에 쓰는 곳·개수가 없음(크기만 나열)'
    assert heading_now(heading_rows(hinv)) == [32, 14, 14, 14], '«지금 단계표»가 조사값이 아니라 고정값'
    R = {'radius': '0px', 'shadow': False, 'forbid': ['heading|eyebrow']}
    assert rule_conflict('fold', 'float', '떠 있는 카드', '<div class="fd fl2">', R) and rule_conflict('multi', 'chip', '켜는 칩', '<b class=chip2>', R) is None
    assert rule_conflict('tabs', 'pill', '알약 탭', '', R) and rule_conflict('heading', 'eyebrow', 'x', '', R) and rule_conflict('tabs', 'under', '밑줄 탭', '<b style="box-shadow:inset 0 -2px">', R) is None, '사이트 규칙 거르기가 틀림'
    hr = page({'views': [{'view': 'v'}], 'groups': {'그 밖 단추': [{'sig': 'B|x|x|1px|1px|6px|1px 1px|14px|400|x|', 'sig_nc': 'a', 'count': 1, 'views': ['v'], 'samples': ['열기'], 'tag': 'BUTTON'}]}}, '/x', '', 't', {'rules': R}, 'parts')
    assert 'border-radius:0px!important' in hr and 'function expectOf(' in hr and 'expect:expectOf(picks)' in hr and 'const OF=' in hr, '확정에 고른 견본의 실제 값이 실리지 않음 또는 규칙 CSS 없음'
    print('자체 시험 26건 통과'); return 0


if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']: sys.exit(selftest())
    a = sys.argv[1:]; cfg = {}
    stage = 'all'
    if '--stage' in a:
        i = a.index('--stage'); stage = a[i + 1]; del a[i:i + 2]
    if '--config' in a:
        i = a.index('--config'); cfg = json.load(open(a[i + 1], encoding='utf-8')).get('choices', {}); del a[i:i + 2]
    if len(a) < 4: print('사용: ui_choices.py <inventory.json> <crops> <토큰 HTML> <출력.html> [제목] [--config 설정.json(choices 칸: current·rec·skip·current_note)]'); sys.exit(1)
    inv = json.load(open(a[0], encoding='utf-8'))
    out = page(inv, a[1], tokens(a[2]), a[4] if len(a) > 4 else '디자인 요소 고르기', cfg, stage)
    open(a[3], 'w', encoding='utf-8').write(out); print('씀:', a[3], f'{len(out)//1024}KB')
