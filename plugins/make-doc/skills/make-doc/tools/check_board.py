#!/usr/bin/env python3
"""make-doc 화면 빌드가 presets.json 과 같은가.
  check_board.py   # 0 같음 · 1 다름(다시 빌드) · 3 모름(빌드 없음)"""
import json, os, re, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(H, 'board', 'out', 'index.html')
if not os.path.isfile(out): print('[모름] 빌드 없음 — board/build.py'); sys.exit(3)
m = re.search(r'const DOCP=(\{.*?\});\n', open(out, encoding='utf-8').read(), re.S)
if not m: print('[위반] DOCP 자리를 못 찾음'); sys.exit(1)
same = json.loads(m.group(1).replace('\\u003c', '<')) == json.load(open(os.path.join(H, 'presets.json'), encoding='utf-8'))
print('통과' if same else '[위반] presets.json 이 바뀌었는데 화면을 다시 빌드하지 않음'); sys.exit(0 if same else 1)
