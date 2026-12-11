#!/usr/bin/env python3
"""레퍼런스 분석 → MANUAL.xlsx `S7.참고사이트` 시트(상단=비교 매트릭스 / 하단=종합 시사점).
프로젝트가 SITES·SUMMARY 데이터를 Chrome 분석 결과로 채운 뒤 실행(멱등). 별도 xlsx/pptx 생성하지 않는다."""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

MANUAL = "docs/pjt-start/MANUAL.xlsx"
SHEET = "S7.참고사이트"

ITEMS = ["기능·핵심플로우","IA·내비게이션","색 팔레트(HEX)","타이포","레이아웃·그리드·여백",
         "핵심 컴포넌트","시그니처 인터랙션·모션","데이터 시각화 방식","접근성(고대비·터치·다크)",
         "강점(배울 점)","약점(피할 점)","프로젝트 관련성(S5·S4)","차용 우선순위"]

S = [
 {"n":"Windy","tag":"★ 도메인직결","sw":["1B2A4A","4DA6D9","8DC63F","F2C200","9D0300"],
  "v":["풀스크린 기상/해양 지도·레이어 전환·시간 타임라인+재생·입자 흐름","지도 중심 + 우측 세로 레이어 메뉴 + 좌상단 검색·날씨카드","베이스 다크그레이 #4D4D4D·#888 / 액센트 골드 #D49500 / 경고 #9D0300 / 데이터 색램프(파랑→초록→노랑→빨강→보라)","system-ui","풀스크린 지도 + 반투명 오버레이 칩 + 하단 타임바","색램프 범례·타임슬라이더·레이어 토글·날씨 카드","타임슬라이더 스크럽→지도 애니메이션·입자 흐름·재생(▶)","연속 색램프 + 흐름 파티클(시간축 예보) ★","다크 베이스(야외 가독)·풀스크린","시간축 예측 시각화·레이어 체계·범례","정보 밀도 높아 초보 진입장벽·Premium 광고 침범","S5 D1 예측 화면 · S4 SC-3 상승위치 예측 시각화","상 ★"]},
 {"n":"Surfline","tag":"패턴","sw":["0B2642","0BD674","FFCD1E","FF9500","FFFFFF"],
  "v":["해양 컨디션 리포트·예보·라이브캠·등급","상단 내비(Cams&Forecasts·Maps) + 카드형","화이트 베이스 / 컨디션 그린 #0BD674·틸 #009371·옐로 #FFCD1E·오렌지 #FF9500","Source Sans Pro(큰 헤드라인)","좌 영상 + 우 카피 분할·카드 그리드","컨디션 카드·등급 배지·시간축 예보 그래프·라이브캠","시간축 예보 스크럽·라이브캠","컨디션 등급 색 + 시간축 그래프","밝은 톤(주간 활동)·큰 타이포","컨디션 등급을 직관 색으로·카드 요약","상세는 로그인 의존·정보 깊이 제한","다이빙 지점 '오늘 컨디션 카드'(입수 적기)","중"]},
 {"n":"MarineTraffic","tag":"★ 도메인직결","sw":["29333C","111827","2ECC71","E74C3C","9B59B6"],
  "v":["선박 실시간 AIS 추적·다중·클릭 상세·레이어/필터","좌우 세로 아이콘 사이드바 + 지도 중심 + 상단 검색","다크 네이비 #29333C·#111827·#1F2937 / 화이트 반투명 / 선박 타입색(초록·빨강·보라·청록)","Roboto","풀스크린 지도 + 좌우 사이드바 + 우하단 줌·좌표","방향 아이콘·클러스터·정보 팝업·필터·활성 카운터(319K)","줌아웃 클러스터링·아이콘 클릭 팝업·레이어 토글","타입별 색 방향 아이콘 + 밀도","다크 네이비(야간 관제)·고밀도","다중 객체 관제·상태색·활성 카운터","줌아웃 시 정보 과밀·학습곡선","관제탑 admin-web 다중 다이버 ★ (S5 D1·S4 SC-0~5)","상 ★"]},
 {"n":"Craftwork Kit","tag":"영감","sw":["1E1E1E","CAFC00","303030","FFFFFF","595959"],
  "v":["해양 대시보드 Figma UI 키트($24)","제품 페이지(미리보기·구매)","다크 #1E1E1E / 라임 액센트 #CAFC00","Euclid Circular","대시보드 그리드(좌 내비 + 메인 패널)","카드·게이지·차트·지도 컴포넌트 셋","(키트 — 정적)","게이지·차트 위주","다크 테마","해양 대시보드 컴포넌트 셋(빠른 출발점)","유료·운송 톤이라 안전/다이빙 무드로 재색칠 필요","admin-web 대시보드 컴포넌트 구성 참고","중(구성 참고)"]},
 {"n":"Life360","tag":"★ 도메인직결","sw":["762EEB","FFCE19","5DCEFF","F4F0E7","FFFFFF"],
  "v":["실시간 위치 공유·멤버 지도·도착/이탈 알림·위치 히스토리","지도 + 하단 시트(멤버) + 탭","화이트 베이스 / 퍼플 #762EEB / 옐로 #FFCE19 / 스카이 #5DCEFF / 크림 #F4F0E7","CentraNo2","지도 + 하단 시트(멤버 리스트)","원형 아바타 핀·하단 시트(상태·배터리)·지오펜스 알림","멤버 선택→포커스·실시간 이동·지오펜스 자동 알림","아바타 핀 위치 + 상태","밝은·친근한 톤","위치공유 UX·하단 시트·도착/이탈 자동 알림","프라이버시 우려·광고","다이버↔선장 위치 협조 ★ (S4 SC-0·SC-5)","상 ★"]},
 {"n":"what3words","tag":"★ 도메인직결","sw":["0A3049","E11F26","DBEFFA","FFFFFF","333333"],
  "v":["3m 격자를 3단어 주소로·공유·내비","좌상단 위치 카드 + 풀스크린 지도 + 좌 사이드바","화이트 / 네이비 #0A3049 / 레드 액센트 #E11F26 / 라이트블루 #DBEFFA","Source Sans 3","좌상단 카드 오버레이 + 풀스크린 지도","위치 카드(검색+///단어+공유·길안내·저장+복사)","지도 이동→3단어 갱신·1탭 공유/내비","3m 격자 3단어(읽기 쉬운 좌표)","미니멀·읽기 쉬운 위치(긴급 가독)","위치를 읽기 쉽게·1탭 공유·미니멀","독자 표준(생태계 의존)","픽업 지점 정밀 좌표 공유 ★ (S4 SC-5)","상 ★"]},
 {"n":"Citizen","tag":"★ 도메인직결","sw":["000000","1D4ED8","FFFFFF","1A1A1A","E11F26"],
  "v":["실시간 안전 알림·사건 피드·라이브 비디오","수직 피드 + 지도 + 상단 내비","블랙 #000 베이스 / 화이트 / 블루 #1D4ED8 / 다크 지도 배경 / 긴급 레드","SF Pro Text","다크 풀블리드·피드 + 지도","사건 카드(타임스탬프·배지)·라이브 비디오·피드","실시간 피드 갱신·사건→지도","타임스탬프·카테고리 배지·지도 핀","블랙 고대비(긴급·저조도)","실시간 긴급 피드·타임스탬프·고대비","불안 유발 가능·정보 검증 이슈","no-show·SOS 실시간 알림 ★ (S4 SC-E1~E7·불변규약 ⑦)","상 ★"]},
]

# 종합 시사점(→ 3-0 브리프 입력): (요소, 결정, 출처)
SUMMARY = [
 ("베이스 톤","관제·야간=다크 네이비/딥블루(#29333C~#0A3049), 다이버·선장앱은 밝은 변형 병행 (D1-G1-F1·D2 / SC-0~5 / M1)","MarineTraffic·what3words·Citizen·Surfline"),
 ("액센트·위계","신뢰=네이비 / 중요·공유·긴급=레드(#E11F26) / 보조=틸·스카이블루 (D1-G1-F3·D2-G7 / SC-E1·E2)","what3words·Surfline·Life360"),
 ("상태색 표준","입수=파랑·상승=노랑·픽업대기=주황·no-show/SOS=레드·완료=그린(#0BD674) (D2-G3-F9·D2-G5-F14·D2-G6-F16 / SC-2·4·5·E1 / M2·M3)","MarineTraffic·Surfline"),
 ("관제 레이아웃 원형","풀스크린 지도 + 좌우 세로 사이드바 + 오버레이 카드 + 하단 멤버 시트, 위험자 최상단 (D1-G1-F1·F2 / SC-0~5 / M1)","MarineTraffic·Windy·Life360"),
 ("예측 시각화(USP)","수심별 해류 색램프 + 흐름 파티클 + 반투명 오차원(임박 시 축소) + 타임슬라이더 재생 (D4-G3-F7·F8·D1-G3-F10·D2-G4-F13 / SC-3·SC-3a / M2)","Windy ★"),
 ("예측↔실제 검증","예상=점선 오차원 / 실제=실선 핀 + prediction_error_m 라벨 + 오차 추이 그래프 (D1-G2-F6·D2-G5-F14 / SC-4·SC-4b / M3)","Windy·Surfline"),
 ("다중 다이버 관제","방향 아이콘 + 상태색 핀 + 클러스터 + 클릭 패널 + 활성 카운터 (D1-G1-F1 / SC-0~5 / M1)","MarineTraffic ★"),
 ("안전 경보 피드","수직 실시간 피드 + 타임스탬프 + 심각도 배지 + 긴급 레드 고대비, 사건→지도 (D1-G1-F3·D2-G8-F21 / SC-E1·E1a~d / M7)","Citizen ★"),
 ("단계 경보 에스컬레이션","🟡주의→🟠경고→🔴신고 색·강도 점증 타임라인(X10/Y20/Z30분) (D4-G2-F5·D2-G8-F21 / SC-E1 / M7)","Citizen·Surfline"),
 ("자동신고 60초 관문","풀스크린 적색 + 대형 카운트다운 + 2액션(이상없음/지금신고) (D2-G8-F22·D1-G4-F14 / SC-E2 / M5)","Citizen"),
 ("픽업 위치 공유 카드","대형 좌표 카드 + 1탭 공유/길안내/저장 + 픽업 경로 추천 오버레이 (D1-G3-F13·D2-G6-F17 / SC-5 / M4)","what3words ★·Life360"),
 ("픽업 3중 피드백","거리 초대형 숫자 + 구간별(200+/50~200/~50/~10/~3m) 음성·진동, 배터리 자동제어 (D2-G6-F16 / SC-5 / FR-5.1)","what3words·Life360"),
 ("멤버 하단 시트","원형 아바타 핀 + 상태·배터리·잔압 하단 시트 + 도착/이탈 자동 알림 (D1-G1-F1·D2-G2-F6 / SC-0·1·5)","Life360 ★"),
 ("Ready 신호등","자동+선장+다이버+유효GPS 4조건 🟢 신호등 카드, GPS 불량 fallback 표시 (D2-G2-F7 / SC-1·SC-1a / M11)","Surfline·MarineTraffic"),
 ("입수 이중지점 지도","수동지점 파란핀 ┄ 자동지점 주황핀 + 거리·시각차 라벨 (D2-G3-F9 / SC-2 / M11)","MarineTraffic·what3words"),
 ("해류·환경 레이어","수심별 해류·풍·파고 토글 + 색램프 범례 + 데이터소스 신선도 배지 (D1-G3-F10·F11 / SC-3·SC-3c / M2·M4)","Windy ★"),
 ("출항 적합도 카드","기상+해류 등급 색 컨디션 카드 '오늘 안전한가' (D1-G3-F12·D2-G2-F4 / SC-1 / P4)","Surfline ★"),
 ("원탭 안전신호","OK/공기부족/이상/복귀 대형 4버튼 + SOS 3초 길게(적색) (D2-G7-F18·F19 / SC-D2·E1 / SF)","what3words·Citizen"),
 ("오프라인 상태 배지","전 화면 '오프라인·마지막 동기화 N분전' 배지 + 복구 시 자동 동기화 (D2-G3-F11·D4-G1-F2 / SC-E6 / M6)","Life360·Citizen"),
 ("admin 컴포넌트 셋","카드·게이지·차트 + 위험도 스코어 게이지 (D1-G1-F5·D1-G2-F6 / M3)","Craftwork·Surfline"),
 ("세션 타임라인 복기","사건 시간순 타임라인(타임스탬프+배지) + 실시간 재생 (D1-G1-F4·D3-G3-F11 / SC-D8 / M1)","Citizen·Windy"),
 ("타이포","Sans-serif 본문(Source Sans·Roboto·SF Pro) + 큰 헤드라인 위계, 거리·카운트다운 초대형 (전반 / SC-5·E2)","Surfline·Citizen·what3words"),
 ("접근성","고대비·큰 터치·1탭 핵심동작(젖은 손·햇빛·스트레스)·다크 야외 가독 (D2-G6·G7·G8 / SC-5·E1·E2)","Citizen·what3words·Windy"),
]

URLS = {"Windy":"https://www.windy.com","Surfline":"https://www.surfline.com","MarineTraffic":"https://www.marinetraffic.com","Craftwork Kit":"https://craftwork.design/product/maritime-dashboard-ui-kit","Life360":"https://www.life360.com","what3words":"https://what3words.com","Citizen":"https://citizen.com"}

NAVY="1F3A5F"; thin=Side(style="thin",color="C9C9C9"); BORDER=Border(left=thin,right=thin,top=thin,bottom=thin)
def _w(s): return sum(2 if ord(c)>0x2E80 else 1 for c in str(s))

def build_matrix(ws, r0):
    """상단 그룹: 항목(행) × 사이트(열) 비교 매트릭스. 마지막 행 반환."""
    hd=ws.cell(r0,1,"[ 그룹1 ] 사이트별 비교  (항목 \\ 사이트)")
    hd.font=Font(bold=True,color="FFFFFF",size=11,name="맑은 고딕"); hd.fill=PatternFill("solid",fgColor=NAVY)
    hd.alignment=Alignment(vertical="center")
    for j,site in enumerate(S):
        c=ws.cell(r0,2+j,f"{site['n']}\n[{site['tag']}]")
        c.font=Font(bold=True,color="FFFFFF",size=10,name="맑은 고딕"); c.fill=PatternFill("solid",fgColor=NAVY)
        c.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True)
    sw=ws.cell(r0+1,1,"대표 색"); sw.font=Font(bold=True,size=9,name="맑은 고딕")
    for j,site in enumerate(S):
        c=ws.cell(r0+1,2+j,"  ".join("■" for _ in site["sw"]))
        c.fill=PatternFill("solid",fgColor=site["sw"][0]); c.font=Font(size=9,color="FFFFFF")
        c.alignment=Alignment(horizontal="center",vertical="center")
    # 링크 행
    lk=ws.cell(r0+2,1,"사이트 링크"); lk.font=Font(bold=True,size=9,name="맑은 고딕")
    for j,site in enumerate(S):
        u=URLS.get(site["n"],""); c=ws.cell(r0+2,2+j,u or "—")
        if u: c.hyperlink=u; c.font=Font(size=9,color="1155CC",underline="single",name="맑은 고딕")
        else: c.font=Font(size=9,name="맑은 고딕")
        c.alignment=Alignment(horizontal="center",vertical="center")
    for i,item in enumerate(ITEMS):
        r=r0+3+i
        ic=ws.cell(r,1,item); ic.font=Font(bold=True,size=9,name="맑은 고딕"); ic.fill=PatternFill("solid",fgColor="EEF2F7")
        ic.alignment=Alignment(vertical="center",wrap_text=True)
        for j,site in enumerate(S):
            v=site["v"][i] if i<len(site["v"]) else ""
            c=ws.cell(r,2+j,v); c.font=Font(size=9,name="맑은 고딕"); c.alignment=Alignment(vertical="center",wrap_text=True)
            if item=="차용 우선순위" and "상" in str(v): c.fill=PatternFill("solid",fgColor="D9F2D9")
    return r0+2+len(ITEMS)

def build_summary(ws, r0):
    """하단 그룹: 종합 시사점(→ 3-0 브리프 입력)."""
    hd=ws.cell(r0,1,"[ 그룹2 ] 종합 디자인 시사점  (→ 3-0 디자인 브리프 입력)")
    hd.font=Font(bold=True,color="FFFFFF",size=11,name="맑은 고딕"); hd.fill=PatternFill("solid",fgColor="2E5A2E")
    hd.alignment=Alignment(vertical="center")
    for j,h in enumerate(["요소","결정","출처"]):
        c=ws.cell(r0+1,1+j,h); c.font=Font(bold=True,color="FFFFFF",size=10,name="맑은 고딕"); c.fill=PatternFill("solid",fgColor="4E7A4E")
        c.alignment=Alignment(horizontal="center",vertical="center")
    for i,(el,dec,src) in enumerate(SUMMARY):
        r=r0+2+i
        for j,val in enumerate([el,dec,src]):
            c=ws.cell(r,1+j,val); c.font=Font(size=9,name="맑은 고딕",bold=(j==0)); c.alignment=Alignment(vertical="center",wrap_text=True)
    return r0+1+len(SUMMARY)

wb=openpyxl.load_workbook(MANUAL)
if SHEET in wb.sheetnames: del wb[SHEET]
ws=wb.create_sheet(SHEET)
last=build_matrix(ws,1)
build_summary(ws,last+2)   # 빈 한 줄 띄우고 하단 그룹
for row in ws.iter_rows():
    for c in row:
        if c.value not in (None,""): c.border=BORDER
# 엑셀 서식 표준: 열 max 내용 100 초과만 줄바꿈, 이하 한 줄(자동 너비)
cm={}
for row in ws.iter_rows():
    for c in row:
        if c.value not in (None,""):
            L=get_column_letter(c.column); cm[L]=max(cm.get(L,0), max((_w(x) for x in str(c.value).split("\n")),default=0))
wrapc={L for L,w in cm.items() if w>100}
for L,w in cm.items(): ws.column_dimensions[L].width=100 if w>100 else w*1.1+2
for row in ws.iter_rows():
    for c in row:
        if c.value in (None,""): continue
        a=c.alignment; L=get_column_letter(c.column)
        c.alignment=Alignment(horizontal=a.horizontal,vertical="center",wrap_text=(("\n" in str(c.value)) or (L in wrapc)))
ws.freeze_panes="B3"
# 위치: S6.구현목표 다음(없으면 끝)
anchor=next((n for n in ("S6.구현목표","S5.구현대상","안내") if n in wb.sheetnames), None)
if anchor:
    i_a=wb.sheetnames.index(anchor); cur=wb.sheetnames.index(SHEET)
    wb.move_sheet(SHEET,(i_a+1)-cur)
wb.save(MANUAL)
print(f"{SHEET} 생성(상단 매트릭스 {len(ITEMS)}항목×{len(S)}사이트 + 하단 종합 {len(SUMMARY)}) · 위치 idx", wb.sheetnames.index(SHEET))
