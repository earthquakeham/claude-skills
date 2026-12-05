#!/usr/bin/env python3
"""내부 테스터 참여 안내서(안드로이드·아이폰) PDF 를 만든다 — /tester-guide 스킬의 실행부.

사용:  python3 ~/.claude/scripts/tester-guide/build.py <프로젝트 루트> [android|ios|all]

입력(프로젝트 쪽):
  <루트>/docs/manual/tester-guide.json   — 빈칸 값(아래 KEYS)
  <루트>/docs/manual/shots/tester/<이름>.png|jpg — 실기기 캡처(템플릿의 {{SHOT:이름}})
출력:
  <루트>/docs/manual/<YYMMDD>-테스터안내서-<안드로이드|아이폰>_v<판>_Kor.pdf (+ 같은 이름 .html — 원고 확인용) · H1.6.5 v3.10

종료코드: 0 = 완성 · 2 = 캡처가 빠진 자리가 있다(«캡처 필요» 상자로 찍힘 — 배포하지 말 것) ·
          1 = 설정 누락 등 실패. ⚠️ 빠진 캡처를 조용히 넘기지 않는다 — 기계가 읽는 자리(종료코드)에 둔다.
"""
import base64
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
KEYS = {
    'APP_NAME': 'app_name',
    'ANDROID_JOIN_LINK': 'android_join_link',
    'ANDROID_ACCOUNT_NOTE': 'android_account_note',
    'IOS_INVITE_NOTE': 'ios_invite_note',
    'CONTACT': 'contact',
    'GUIDE_VERSION': 'guide_version',
}
NEED = {'android': ['app_name', 'android_join_link', 'contact'], 'ios': ['app_name', 'ios_invite_note', 'contact']}

STYLE = """
@page { size: A4; margin: 14mm 14mm 16mm; }
* { box-sizing: border-box; }
body { font-family: 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif; color: #1b1f24; font-size: 11.5pt; line-height: 1.6; }
.cover { border-bottom: 2px solid #1b1f24; padding-bottom: 10px; margin-bottom: 14px; }
.brand { display: flex; align-items: center; gap: 14px; }
.brand img { width: 56px; height: 56px; border-radius: 12px; }
.app { font-size: 22pt; font-weight: 800; }
.kind { font-size: 13pt; color: #3a4350; }
.lead { margin: 10px 0; }
table { border-collapse: collapse; width: 100%; }
.meta th, .meta td, .faq th, .faq td { border: 1px solid #c9ced6; padding: 6px 8px; vertical-align: top; text-align: left; }
.meta th { width: 22%; background: #f1f3f6; }
.faq th { background: #f1f3f6; }
.faq td:first-child { width: 34%; }
h2 { font-size: 15pt; margin: 18px 0 6px; border-left: 5px solid #1b6fd1; padding-left: 8px; break-after: avoid; }
h2 small { font-size: 10pt; color: #5b6573; font-weight: 400; }
h3 { font-size: 12.5pt; margin: 14px 0 4px; break-after: avoid; clear: both; }
p { margin: 4px 0; }
.warn { color: #9a3b00; }
.cap { margin-top: 10px; font-weight: 700; text-align: center; }
/* 단계 = «글 + 그림» 한 덩어리(.step) — 쪽이 바뀌어도 같이 움직인다. 그림은 글 오른쪽.
   ⚠️ 그림을 가운데에 크게 두거나 따로 띄우면(float) 다음 쪽으로 밀려 자기 단계와 떨어졌다(실측). */
.step { display: flex; gap: 14px; align-items: flex-start; break-inside: avoid; margin: 10px 0; }
.step .txt { flex: 1; }
.step .txt h3 { margin-top: 0; }
figure { width: 30%; flex: none; margin: 0; text-align: center; }
figure img { width: 100%; max-height: 330px; object-fit: contain; border: 1px solid #c9ced6; border-radius: 10px; }
.missing { padding: 40px 6px; border: 2px dashed #d33; color: #d33; border-radius: 10px; font-weight: 700; font-size: 9pt; }
section::after { content: ''; display: block; clear: both; }
h2, footer, table { clear: both; }
section { break-inside: auto; }
footer { margin-top: 16px; font-size: 9pt; color: #5b6573; border-top: 1px solid #c9ced6; padding-top: 6px; }
"""


def img_tag(path: str, alt: str) -> str:
    ext = os.path.splitext(path)[1].lower().lstrip('.')
    mime = 'image/jpeg' if ext in ('jpg', 'jpeg') else 'image/png'
    data = base64.b64encode(open(path, 'rb').read()).decode()
    return f'<img src="data:{mime};base64,{data}" alt="{alt}">'


def build(root: str, os_name: str, cfg: dict) -> int:
    missing_keys = [k for k in NEED[os_name] if not str(cfg.get(k, '')).strip()]
    if missing_keys:
        print(f'[{os_name}] 설정 누락: {missing_keys} — docs/manual/tester-guide.json', file=sys.stderr)
        return 1
    html = open(os.path.join(HERE, f'{os_name}.html'), encoding='utf-8').read()
    vals = {k: str(cfg.get(v, '')) for k, v in KEYS.items()}
    vals['GUIDE_VERSION'] = vals['GUIDE_VERSION'] or '1.0'
    vals['GUIDE_DATE'] = cfg.get('guide_date') or date.today().isoformat()
    vals.setdefault('ANDROID_ACCOUNT_NOTE', '')
    if not vals['ANDROID_ACCOUNT_NOTE']:
        vals['ANDROID_ACCOUNT_NOTE'] = '테스터 목록에 올린 주소'
    icon = cfg.get('icon')
    icon_path = os.path.join(root, icon) if icon else ''
    vals['ICON_IMG'] = img_tag(icon_path, '앱 아이콘') if icon_path and os.path.exists(icon_path) else ''
    vals['STYLE'] = STYLE
    for k, v in vals.items():
        html = html.replace('{{' + k + '}}', v)

    shots_dir = os.path.join(root, cfg.get('shots_dir', 'docs/manual/shots/tester'))
    missing = []

    def shot(m: re.Match) -> str:
        name = m.group(1)
        for ext in ('png', 'jpg', 'jpeg'):
            p = os.path.join(shots_dir, f'{name}.{ext}')
            if os.path.exists(p):
                return f'<figure>{img_tag(p, name)}</figure>'
        missing.append(name)
        return f'<figure><div class="missing">캡처 필요: {name}</div></figure>'

    html = re.sub(r'\{\{SHOT:([a-z0-9-]+)\}\}', shot, html)
    # 단계 묶기 — <h3> 부터 다음 <h3>/<h2>/</section> 앞까지가 한 단계. 그림이 있으면 글과 그림을 한 덩어리로.
    def step(m: re.Match) -> str:
        block = m.group(0)
        figs = re.findall(r'<figure>.*?</figure>', block, flags=re.S)
        if not figs:
            return block
        txt = re.sub(r'<figure>.*?</figure>', '', block, flags=re.S)
        return f'<div class="step"><div class="txt">{txt}</div>{"".join(figs)}</div>'
    html = re.sub(r'<h3>.*?(?=<h3>|<h2>|</section>)', step, html, flags=re.S)
    left = re.findall(r'\{\{[A-Z_]+\}\}', html)
    if left:
        print(f'[{os_name}] 채우지 못한 빈칸: {sorted(set(left))}', file=sys.stderr)
        return 1

    out_dir = os.path.join(root, 'docs/manual')
    # 이름 틀 YYMMDD-<자료명>_v<판>_<언어> (2026-10-15 · R_Project_Structure H1.6.5 v3.10) — 날짜는 만든 날
    base = f'{datetime.date.today():%y%m%d}-테스터안내서-{"안드로이드" if os_name == "android" else "아이폰"}_v{vals["GUIDE_VERSION"]}_Kor'
    html_path = os.path.join(out_dir, base + '.html')
    pdf_path = os.path.join(out_dir, base + '.pdf')
    open(html_path, 'w', encoding='utf-8').write(html)
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                            f'--user-data-dir={td}', f'--print-to-pdf={pdf_path}', 'file://' + html_path],
                           capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(pdf_path):
        print(f'[{os_name}] PDF 인쇄 실패: {r.stderr[-400:]}', file=sys.stderr)
        return 1
    print(f'[{os_name}] {os.path.relpath(pdf_path, root)}' + (f' — ⚠️ 캡처 필요 {len(missing)}: {missing}' if missing else ' — 완성'))
    return 2 if missing else 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    root = os.path.abspath(sys.argv[1])
    which = sys.argv[2] if len(sys.argv) > 2 else 'all'
    cfg_path = os.path.join(root, 'docs/manual/tester-guide.json')
    if not os.path.exists(cfg_path):
        print(f'설정 파일이 없다: {cfg_path}', file=sys.stderr)
        return 1
    cfg = json.load(open(cfg_path, encoding='utf-8'))
    codes = [build(root, o, cfg) for o in (['android', 'ios'] if which == 'all' else [which])]
    return 1 if 1 in codes else (2 if 2 in codes else 0)


if __name__ == '__main__':
    sys.exit(main())
