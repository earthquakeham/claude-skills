"""make-doc 화면 빌드 — page.html 의 DOCP 자리에 presets.json 을 넣어 out/index.html 을 쓴다.
  python3 build.py          # 0 성공 · 1 자리 없음
(2026-12-08 Contents 운영판에서 떼어 옴. 게시는 SKILL.md «0. 화면 열기»)"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(H, "..", "presets.json"), encoding="utf-8"))
s = open(os.path.join(H, "page.html"), encoding="utf-8").read()
if s.count("/*DOCP*/null") != 1: print("[위반] page.html 에 DOCP 자리(/*DOCP*/null)가 하나가 아님"); sys.exit(1)
s = s.replace("/*DOCP*/null", json.dumps(P, ensure_ascii=False).replace("<", "\\u003c"))
os.makedirs(os.path.join(H, "out"), exist_ok=True)
open(os.path.join(H, "out", "index.html"), "w", encoding="utf-8").write(s)
print("→", os.path.join(H, "out", "index.html"))
