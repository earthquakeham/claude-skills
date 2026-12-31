#!/usr/bin/env python3
"""데이터 JSON 으로 추적 대장 xlsx 를 만든다. 형식은 references/schema.md.
  build_tracker.py <데이터.json> <출력.xlsx>   종료코드 0 성공 · 1 데이터 오류 · 3 재계산 불가(값 없음)"""
import sys, os, json, math, glob, copy, subprocess, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labels import labels, LANGS, FONT, count_fmt, count_suffix, month_fmt
from textfit import dw, line_count, is_orphan, need_h
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter as CL

INK='0F160D';MUTE='6B6B6B';SOFT='EEEEEE';CANVAS='F3F3F3';WHITE='FFFFFF';LIME='8DB758';LIME2='B9D970';LIME3='D1DE78';AMBER='EDB972';PALE='F3E3C8';ALERT='B5482F';IDLE='527291';WARN='8A5E15';LINE='D9D9D9'
STATUS=[('live',LIME,INK),('ops',LIME2,INK),('trial',LIME3,INK),('data',AMBER,INK),('answer',PALE,WARN),('build',ALERT,WHITE),('todo',SOFT,INK),('check',IDLE,WHITE),('no',WHITE,MUTE)]
STAGE_OF={'live':'st_done','ops':'st_done','trial':'st_wip','data':'st_wip','answer':'st_wip','build':'st_wip','check':'st_wip','todo':'st_todo','no':'st_no'}
TURNS=('owner','requester','both','none'); KINDS=('feature','fix','dataop','doc','release','account')

def die(msg): print('[데이터 오류]',msg); sys.exit(1)
def parse(s):
    if not s: return None
    return dt.datetime.strptime(s,'%Y-%m-%d %H:%M') if ' ' in s else dt.datetime.strptime(s,'%Y-%m-%d')
def dfmt(s): return 'yyyy-mm-dd hh:mm' if s and ' ' in s else 'yyyy-mm-dd'
def lines(s,w,size=10): return line_count(s,w,size)
def height(cells):  # cells: [(글자, 폭, 크기)]
    return max([18]+[need_h(lines(t,w,sz),sz) for t,w,sz in cells if t])

MARGIN=0.32
def orph(t,w,sz):
    # 재계산이 칸 폭을 약 0.8 늘려 저장한다(실측 9 → 9.8). 그 근처 어느 폭에서도 낭비가 없어야 한다.
    return any(is_orphan(t,w+d,sz,MARGIN) for d in (0.4,0.8,1.2))
def fit_sheet(ws,tune=True):
    """칸 폭을 데이터에 맞추고, 몇 글자 때문에 생기는 줄바꿈을 없앤다. 그 뒤 줄 높이를 다시 잡는다."""
    cover={};
    for m in ws.merged_cells.ranges:
        for r in range(m.min_row,m.max_row+1):
            for c in range(m.min_col,m.max_col+1): cover[(r,c)]=m
    def isv(c): return isinstance(c.value,str) and not c.value.startswith('=') and c.value
    def W(i): return ws.column_dimensions[CL(i)].width or 8.43
    def mw(c):
        m=cover.get((c.row,c.column))
        return sum(W(i) for i in range(m.min_col,m.max_col+1)) if m else W(c.column)
    cells=[c for row in ws.iter_rows() for c in row if isv(c) and c.alignment.wrap_text and (not cover.get((c.row,c.column)) or (cover[(c.row,c.column)].min_row,cover[(c.row,c.column)].min_col)==(c.row,c.column))]
    if tune:
        by={}
        for c in cells:
            if (c.row,c.column) not in cover: by.setdefault(c.column,[]).append(c)
        for j,cs in by.items():
            base=W(j);best=None
            for k in range(0,int(max(base*0.5,8))+1):
                w=base+k
                o_=sum(orph(c.value,w,c.font.size) for c in cs)
                extra=sum(lines(c.value,w,c.font.size)-1 for c in cs)
                score=o_*12+extra*2+k*0.4
                if best is None or score<best[0]: best=(score,w)
            ws.column_dimensions[CL(j)].width=best[1]
    hs={}
    for c in cells:
        w=mw(c);sz=c.font.size
        if orph(c.value,w,sz):
            n=lines(c.value,w+0.8,sz)
            if n<=2:
                # 한 줄에 조금 넘치면 글자를 살짝 줄여 한 줄로 끝낸다. 줄이는 양은 엑셀이 정한다.
                al=copy.copy(c.alignment);al.wrap_text=False;al.shrink_to_fit=True;c.alignment=al
                continue
            if sz>8 and not orph(c.value,w,sz-1):
                fo=copy.copy(c.font);fo.sz=sz-1;c.font=fo;sz-=1
        hs[c.row]=max(hs.get(c.row,0),need_h(lines(c.value,w,sz),sz))
    for r in {c.row for c in cells}:
        cur=ws.row_dimensions[r].height or 15
        floor=18 if cur<=60 else cur
        ws.row_dimensions[r].height=max(floor,hs.get(r,0))

def validate(D):
    if D.get('lang') not in LANGS: die(f"lang 은 {LANGS} 중 하나")
    for k in ('as_of','requests'):
        if not D.get(k): die(f'{k} 없음')
    ids=[r['id'] for r in D['requests']]
    if len(ids)!=len(set(ids)): die('요청 번호 중복')
    for r in D['requests']:
        if r.get('status') not in STAGE_OF: die(f"{r['id']} 상태 {r.get('status')}")
        if r.get('turn') not in TURNS: die(f"{r['id']} 차례 {r.get('turn')}")
        if not r.get('when'): die(f"{r['id']} 요청 일시 없음. 모르면 날짜만 쓰고 basis 에 근거를 적는다")
        parse(r['when'])
        if STAGE_OF[r['status']]=='st_wip' and r['turn']=='none': die(f"{r['id']} 진행 중인데 차례가 없음")
        if not r.get('content'): die(f"{r['id']} 요청 내용 없음")
        if not r.get('now'): die(f"{r['id']} 현황(now) 없음. 첫 시트에 항목마다 나간다")
    for a in D.get('applied',[]):
        if a.get('req') not in ids: die(f"적용 내역의 요청 번호 {a.get('req')} 없음")
        if a.get('kind') not in KINDS: die(f"적용 내역 구분 {a.get('kind')}")
        parse(a['when'])

def build(D,out):
    validate(D)
    lang=D['lang'];T=labels(lang,D.get('roles'));FN=FONT[lang];sfx=count_suffix(lang)
    def f(**k): k.setdefault('name',FN);k.setdefault('size',10);k.setdefault('color',INK);return Font(**k)
    def fl(c): return PatternFill('solid',start_color=c,end_color=c)
    soft=Side(style='thin',color=SOFT);thick=Side(style='medium',color=MUTE);btm=Border(bottom=soft)
    TOP=Alignment(vertical='top',wrap_text=True);CT=Alignment(horizontal='center',vertical='top',wrap_text=True);CEN=Alignment(horizontal='center',vertical='center',wrap_text=True)
    LINK=dict(color=IDLE,underline='single')
    R=sorted(D['requests'],key=lambda x:(parse(x['when']),x['id']))
    A=sorted(D.get('applied',[]),key=lambda a:(parse(a['when'])))
    for x in R:
        x['stage']=STAGE_OF[x['status']]
        ap=[a for a in A if a['req']==x['id']]
        x['ap']=ap
        ver=[a for a in ap if a.get('version')]
        x['first_ver']=ver[0]['version'] if ver else ''
        x['official']=(T['yes'] if ver[0].get('official') else T['noo']) if ver else ''
        refs=[a for a in ap if a.get('ref')]
        best=[a for a in refs if a['kind'] not in('doc','release')] or refs
        x['rep']=best[0] if best else None
        x['end']=max([parse(a['when']) for a in ap],default=None) or parse(x['when'])
    wb=Workbook();h=wb.active;h.title=T['s_home']
    wD=wb.create_sheet(T['s_done']);wW=wb.create_sheet(T['s_wip']);wX=wb.create_sheet(T['s_rest']);ws=wb.create_sheet(T['s_req']);wa=wb.create_sheet(T['s_app']) 
    for w,c in ((wD,LIME),(wW,AMBER),(wX,LINE),(ws,INK)): w.sheet_properties.tabColor=c
    # ── 적용 내역 ──
    has_ver=any(a.get('version') for a in A)
    wa['A1']=T['s_app'];wa['A1'].font=f(size=16,bold=True);wa.row_dimensions[1].height=26
    wa['A2']=T['a_title_sub'];wa['A2'].font=f(color=MUTE)
    AH=[('a_req',11),('a_ref',11),('a_when',16),('a_kind',9),('a_summary',64),('a_areas',16)]+([('a_version',14),('a_official',12)] if has_ver else [])
    for j,(k,w_) in enumerate(AH,1):
        c=wa.cell(4,j,T[k]);c.font=f(bold=True,color=WHITE);c.fill=fl(INK);c.alignment=CEN;wa.column_dimensions[CL(j)].width=w_
    wa.row_dimensions[4].height=30
    for i,a in enumerate(A):
        r=5+i
        vals=[a['req'],a.get('ref') or T['manual'],parse(a['when']),T[a['kind']],a.get('summary',''),a.get('areas','')]
        if has_ver: vals+=[a.get('version') or '',(T['yes'] if a.get('official') else T['noo']) if a.get('version') else '']
        for j,v in enumerate(vals,1):
            c=wa.cell(r,j,v);c.font=f(size=9);c.alignment=TOP if j==5 else CT;c.border=btm
        wa.cell(r,3).number_format=dfmt(a['when'])
        if a.get('url'):
            c=wa.cell(r,2);c.hyperlink=a['url'];c.font=f(size=9,**LINK)
        wa.row_dimensions[r].height=height([(vals[4],64,9),(vals[5],16,9)])
    AE=4+len(A)
    wa.freeze_panes='C5'
    if A: wa.auto_filter.ref=f'A4:{CL(len(AH))}{AE}'
    AA=f"'{T['s_app']}'!$A$5:$A${max(AE,5)}";AC=f"'{T['s_app']}'!$C$5:$C${max(AE,5)}";AB=f"'{T['s_app']}'!$B$5:$B${max(AE,5)}"
    # ── 요청 대장 ── 값이 하나도 없는 칸은 만들지 않는다
    any_=lambda k:any(x.get(k) for x in R)
    G=[('gr_id',[('c_id',9),('stage',9),('orig',15),('type',9),('area',9)],INK,WHITE),
       ('gr_req',[('when',15),('basis',13),('who',11),('route',8),('content',36),('quote',24)],LIME,INK),
       ('gr_now',[('status',11),('now',26),('done',44),('next',30),('turn',8)],AMBER,INK),
       ('gr_app',[('first',11),('last',11),('targets',12),('decision',8),('schema',17),('ids',16)],LIME2,INK),
       ('gr_rel',[('rep',10),('n_ref',6),('first_ver',11),('official',8)],LIME3,INK),
       ('gr_src',[('source',24)],SOFT,INK)]
    drop={k for k,c in (('orig','orig'),('basis','basis'),('route','route'),('quote','quote'),('targets','targets'),('decision','decision'),('schema','schema'),('ids','ids'),('source','source'),('first_ver','first_ver'),('official','official')) if not any_(c)}
    if not has_ver: drop|={'first_ver','official'}
    if not any(a.get('ref') for a in A): drop|={'rep','n_ref'}
    if not A: drop|={'first','last'}
    ws['A1']=T['s_req'];ws['A1'].font=f(size=16,bold=True);ws.row_dimensions[1].height=26
    ws['A2']=T['req_sub'];ws['A2'].font=f(color=MUTE)
    col=1;idx={};W={};edges=[]
    for g,cols,bg,fg in G:
        cols=[c for c in cols if c[0] not in drop]
        if not cols: continue
        if len(cols)>1: ws.merge_cells(start_row=4,start_column=col,end_row=4,end_column=col+len(cols)-1)
        c=ws.cell(4,col,T[g]);c.font=f(bold=True,color=fg);c.alignment=CEN
        if col>1: edges.append(col)
        for k,(n,w_) in enumerate(cols):
            ws.cell(4,col+k).fill=fl(bg)
            c=ws.cell(5,col+k,T[n]);c.font=f(bold=True,size=9);c.fill=fl(CANVAS);c.alignment=CEN;c.border=Border(bottom=Side(style='medium',color=INK))
            ws.column_dimensions[CL(col+k)].width=w_;idx[n]=col+k;W[n]=w_
        col+=len(cols)
    ws.row_dimensions[4].height=20;ws.row_dimensions[5].height=32
    R0=6;RE=5+len(R);NC=col-1
    L=lambda n:CL(idx[n])
    STA=L('status')
    for i,x in enumerate(R):
        r=R0+i;x['row']=r
        rep=x['rep']
        vals={'c_id':x['id'],'orig':x.get('orig') or '','type':x.get('type',''),'area':x.get('area',''),'when':parse(x['when']),'basis':x.get('basis',''),'who':x.get('who',''),'route':x.get('route',''),'content':x['content'],'quote':x.get('quote',''),
              'status':T[x['status']],'now':x['now'],'done':x.get('done',''),'next':x.get('next',''),'turn':T[x['turn']],'targets':x.get('targets',''),'decision':x.get('decision',''),'schema':x.get('schema',''),'ids':x.get('ids',''),
              'rep':rep['ref'] if rep else '','first_ver':x['first_ver'],'official':x['official'],'source':x.get('source','')}
        vals['stage']='=IF(OR('+f'{STA}{r}="{T["live"]}",{STA}{r}="{T["ops"]}"),"{T["st_done"]}",IF({STA}{r}="{T["todo"]}","{T["st_todo"]}",IF({STA}{r}="{T["no"]}","{T["st_no"]}","{T["st_wip"]}")))'
        if A:
            vals['first']=f'=IF(COUNTIF({AA},A{r})=0,"",_xlfn.MINIFS({AC},{AA},A{r}))'
            vals['last']=f'=IF(COUNTIF({AA},A{r})=0,"",_xlfn.MAXIFS({AC},{AA},A{r}))'
            vals['n_ref']=f'=COUNTIFS({AA},A{r},{AB},"<>{T["manual"]}")'
        wrap={'orig','basis','content','quote','now','done','next','schema','ids','source','who','targets'}
        hs=[]
        for n,v in vals.items():
            if n not in idx: continue
            c=ws.cell(r,idx[n],v);c.font=f(size=9);c.border=btm
            c.alignment=TOP if n in wrap-{'who','targets'} else CT
            if n in wrap: hs.append((v,W[n],9))
        ws.cell(r,idx['c_id']).font=f(size=9,bold=True)
        ws.cell(r,idx['when']).number_format=dfmt(x['when'])
        for n in('first','last'):
            if n in idx: ws.cell(r,idx[n]).number_format='yyyy-mm-dd'
        if 'quote' in idx: ws.cell(r,idx['quote']).font=f(size=9,color=MUTE)
        if rep and rep.get('url') and 'rep' in idx:
            c=ws.cell(r,idx['rep']);c.hyperlink=rep['url'];c.font=f(size=9,**LINK)
        ws.row_dimensions[r].height=height(hs)
    for e in edges:
        for r in range(4,RE+1):
            c=ws.cell(r,e);b=c.border;c.border=Border(left=thick,bottom=b.bottom,top=b.top)
    def cf(rng,val,bg,fg): ws.conditional_formatting.add(rng,CellIsRule(operator='equal',formula=[f'"{val}"'],fill=fl(bg),font=Font(name=FN,color=fg,bold=True)))
    STG_RNG=f"{L('stage')}{R0}:{L('stage')}{RE}"
    for n,bg,fg in (('st_done',LIME,INK),('st_wip',AMBER,INK),('st_todo',SOFT,INK),('st_no',WHITE,MUTE)): cf(STG_RNG,T[n],bg,fg)
    STS_RNG=f"{STA}{R0}:{STA}{RE}"
    for n,bg,fg in STATUS: cf(STS_RNG,T[n],bg,fg)
    TRN_RNG=f"{L('turn')}{R0}:{L('turn')}{RE}"
    for n in('owner','both'): ws.conditional_formatting.add(TRN_RNG,CellIsRule(operator='equal',formula=[f'"{T[n]}"'],font=Font(name=FN,color=ALERT,bold=True)))
    ws.freeze_panes=ws.cell(R0,3);ws.auto_filter.ref=f'A5:{CL(NC)}{RE}'
    dv=DataValidation(type='list',formula1='"'+','.join(T[n] for n,_,_ in STATUS)+'"');ws.add_data_validation(dv);dv.add(STS_RNG)
    dv2=DataValidation(type='list',formula1='"'+','.join(T[n] for n in TURNS)+'"');ws.add_data_validation(dv2);dv2.add(TRN_RNG)
    q=f"'{T['s_req']}'!"
    STG=f"{q}${L('stage')}${R0}:${L('stage')}${RE}";TRN=f"{q}${L('turn')}${R0}:${L('turn')}${RE}"
    # ── 묶기 ──
    wip=[x for x in R if x['stage']=='st_wip']
    done=sorted([x for x in R if x['stage']=='st_done'],key=lambda x:(x['end'],x['id']),reverse=True)
    def wgroup(x):
        if x['turn']=='both': return 'g_contact'
        if x['status']=='trial': return 'g_rel'
        if x['turn']=='owner': return 'g_make'
        return 'g_val' if x['status']=='data' else 'g_ans'
    gw={k:[x for x in wip if wgroup(x)==k] for k in('g_make','g_rel','g_contact','g_ans','g_val')}
    tell=[x for x in done if x['turn'] in('owner','both')]
    # ── 한눈에 ──
    # 왼쪽·오른쪽 판의 칸: 번호 | 내용 두 칸 합침 | 현황. 타일이 좌우 같은 폭이 되도록 내용을 둘로 나눈다.
    h.sheet_view.showGridLines=False
    shown=wip+tell+done[:6]
    cw=min(58,max([dw(x['content'],10) for x in shown]+[30])+2.5)
    nw=min(36,max([dw(x['now'],9) for x in shown]+[16])+2.5)
    c1=(cw+nw-9)/2;c2=cw-c1
    for c_,w_ in zip('ABCDEFGHIJK',[3,9,c1,c2,nw,3,9,c1,c2,nw,3]): h.column_dimensions[c_].width=w_
    h.merge_cells('B1:J1');h['B1']=D.get('title') or T['h_title'];h['B1'].font=f(size=20,bold=True);h['B1'].alignment=Alignment(vertical='center');h.row_dimensions[1].height=36
    h.merge_cells('B2:I2');h['B2']=T['h_sub'];h['B2'].font=f(color=MUTE)
    h['J2']=parse(D['as_of']);h['J2'].number_format=f'"{T["as_of"]} "yyyy-mm-dd';h['J2'].font=f(color=MUTE);h['J2'].alignment=Alignment(horizontal='right')
    tiles=[('B','C','st_done',LIME,INK,'sub_done'),('D','E','st_wip',AMBER,INK,'sub_wip'),('G','H','st_todo',SOFT,INK,'sub_todo'),('I','J','st_no',WHITE,MUTE,'sub_no')]
    h.row_dimensions[3].height=8
    for r_,ht in((4,22),(5,48),(6,20)): h.row_dimensions[r_].height=ht
    edge=Side(style='thin',color=LINE)
    for a,b,k,bg,fg,sub in tiles:
        for r_,v,fo in((4,T[k],f(bold=True,color=fg,size=11)),(5,f'=COUNTIF({STG},"{T[k]}")',f(bold=True,color=fg,size=28)),(6,T[sub],f(color=fg,size=9))):
            h.merge_cells(f'{a}{r_}:{b}{r_}')
            c=h[f'{a}{r_}'];c.value=v;c.font=fo;c.alignment=CEN
            for o in range(ord(a),ord(b)+1):
                h[f'{chr(o)}{r_}'].fill=fl(bg)
                if bg==WHITE: h[f'{chr(o)}{r_}'].border=Border(left=edge,right=edge,top=edge if r_==4 else None,bottom=edge if r_==6 else None)
    h.row_dimensions[7].height=10
    pct='B5/MAX(1,B5+D5+G5)'
    h.merge_cells('B8:C8');h['B8']=f'="{T["rate"]} "&ROUND({pct}*100,0)&"%  {T["rate_x"]}"';h['B8'].font=f(bold=True,size=11);h['B8'].alignment=Alignment(vertical='center')
    h.merge_cells('D8:J8');h['D8']=f'=REPT("█",ROUND({pct}*50,0))&REPT("░",50-ROUND({pct}*50,0))';h['D8'].font=f(color=LIME,size=12);h['D8'].alignment=Alignment(vertical='center',shrink_to_fit=True);h.row_dimensions[8].height=24
    h.row_dimensions[9].height=12
    fo=f'COUNTIFS({STG},"{T["st_wip"]}",{TRN},"{T["owner"]}")+COUNTIFS({STG},"{T["st_wip"]}",{TRN},"{T["both"]}")+COUNTIFS({STG},"{T["st_done"]}",{TRN},"{T["owner"]}")+COUNTIFS({STG},"{T["st_done"]}",{TRN},"{T["both"]}")'
    fr=f'COUNTIFS({STG},"{T["st_wip"]}",{TRN},"{T["requester"]}")'
    for a,b,bg,fg,fm in(('B','E',ALERT,WHITE,f'="{T["turn_owner"]}  "&({fo})&"{sfx}"'),('G','J',AMBER,INK,f'="{T["turn_req"]}  "&({fr})&"{sfx}"')):
        h.merge_cells(f'{a}10:{b}10');c=h[f'{a}10'];c.value=fm;c.font=f(bold=True,size=13,color=fg);c.alignment=Alignment(vertical='center',indent=1)
        for o in range(ord(a),ord(b)+1): h[f'{chr(o)}10'].fill=fl(bg)
    h.row_dimensions[10].height=30
    def flat(gs):
        o=[]
        for k,xs in gs:
            if xs:
                o.append(('H',f'{T[k]}  {count_fmt(lang,len(xs))}'));o+=[('I',x) for x in xs]
        return o
    a_=flat([('g_make',gw['g_make']),('g_rel',gw['g_rel']),('g_contact',gw['g_contact']),('g_tell',tell)])
    b_=flat([('g_ans',gw['g_ans']),('g_val',gw['g_val'])])
    y=11
    for i in range(max(len(a_),len(b_),1)):
        ht=18
        for side,(c1_,c2_,c3_,c4_),tone in((a_,('B','C','D','E'),ALERT),(b_,('G','H','I','J'),WARN)):
            if i>=len(side): continue
            k,v=side[i]
            if k=='H':
                # 묶음 제목은 네 칸을 합친다. 좁은 첫 칸에 두면 옆 병합 칸에 막혀 건수가 잘린다.
                h.merge_cells(f'{c1_}{y}:{c4_}{y}')
                c=h[f'{c1_}{y}'];c.value=v;c.font=f(bold=True,color=tone);c.alignment=Alignment(vertical='center',indent=1)
                for z in(c1_,c2_,c3_,c4_): h[f'{z}{y}'].fill=fl(CANVAS)
                ht=max(ht,22)
            else:
                h.merge_cells(f'{c2_}{y}:{c3_}{y}')
                c=h[f'{c1_}{y}'];c.value=v['id'];c.hyperlink=f"#'{T['s_req']}'!A{v['row']}";c.font=f(size=9,**LINK);c.alignment=Alignment(horizontal='center',vertical='top')
                e=h[f'{c2_}{y}'];e.value=v['content'];e.font=f();e.alignment=TOP
                n=h[f'{c4_}{y}'];n.value=v['now'];n.font=f(size=9,color=MUTE);n.alignment=TOP
                for z in(c1_,c2_,c3_,c4_): h[f'{z}{y}'].border=btm
        h.row_dimensions[y].height=ht;y+=1
    y+=1
    h.merge_cells(f'B{y}:J{y}');c=h[f'B{y}'];c.value=T['recent'];c.font=f(bold=True,size=13);c.alignment=Alignment(vertical='center',indent=1);h.row_dimensions[y].height=28
    for z in 'BCDEFGHIJ': h[f'{z}{y}'].fill=fl(LIME)
    y+=1
    for x in done[:6]:
        c=h[f'B{y}'];c.value=x['id'];c.hyperlink=f"#'{T['s_req']}'!A{x['row']}";c.font=f(size=9,**LINK);c.alignment=Alignment(horizontal='center',vertical='top')
        h.merge_cells(f'C{y}:E{y}');t=f"{x['end']:%m-%d}   {x['content']}";c=h[f'C{y}'];c.value=t;c.font=f();c.alignment=TOP
        h.merge_cells(f'G{y}:J{y}');c=h[f'G{y}'];c.value=x['now'];c.font=f(size=9,color=MUTE);c.alignment=TOP
        for z in 'BCDEFGHIJ': h[f'{z}{y}'].border=btm
        h.row_dimensions[y].height=18;y+=1
    y+=1
    h[f'B{y}']=T['tabs'];h[f'B{y}'].font=f(bold=True);y+=1
    for t in [T['tab1'],T['tab2']]+list(D.get('home_notes',[])):
        h.merge_cells(f'B{y}:J{y}');c=h[f'B{y}'];c.value='• '+t;c.font=f(size=9,color=MUTE);c.alignment=TOP;h.row_dimensions[y].height=18;y+=1
    # ── 목록 공통 ──
    def head(w,title,sub,cols):
        w.sheet_view.showGridLines=False
        w['A1']=title;w['A1'].font=f(size=16,bold=True);w.row_dimensions[1].height=26
        w['A2']=sub;w['A2'].font=f(color=MUTE)
        for j,(k,wd) in enumerate(cols,1):
            c=w.cell(4,j,T[k]);c.font=f(bold=True,color=WHITE);c.fill=fl(INK);c.alignment=CEN;w.column_dimensions[CL(j)].width=wd
        w.row_dimensions[4].height=26;w.freeze_panes='B5'
    def band(w,r,t,bg,fg,n):
        w.merge_cells(start_row=r,start_column=1,end_row=r,end_column=n)
        c=w.cell(r,1,t);c.font=f(bold=True,color=fg,size=11);c.alignment=Alignment(vertical='center',indent=1)
        for j in range(1,n+1): w.cell(r,j).fill=fl(bg)
        w.row_dimensions[r].height=24
    def put(w,r,vals,cols,text,x):
        hs=[]
        for j,v in enumerate(vals,1):
            c=w.cell(r,j,v);c.font=f(size=10 if j in text else 9);c.alignment=TOP if j in text else CT;c.border=btm
            if isinstance(v,str) and not v.startswith('='): hs.append((v,cols[j-1][1],10 if j in text else 9))
        c=w.cell(r,1);c.hyperlink=f"#'{T['s_req']}'!A{x['row']}";c.font=f(size=9,**LINK)
        w.row_dimensions[r].height=height(hs)
    def replink(w,r,j,x):
        if x['rep'] and x['rep'].get('url'):
            c=w.cell(r,j);c.hyperlink=x['rep']['url'];c.font=f(size=9,**LINK)
    repk=lambda x:x['rep']['ref'] if x['rep'] else ''
    # 완료
    cols=[('c_id',9),('c_done_at',11),('c_what',40),('c_how',52),('status',10),('c_where',13)]+([('first_ver',10)] if has_ver else [])+([('rep',10)] if 'rep' in idx else [])+[('c_after',26)]
    head(wD,T['s_done'],T['done_sub'],cols)
    r=5;months={}
    for x in done: months.setdefault((x['end'].year,x['end'].month),[]).append(x)
    TX={3,4,len(cols)}
    for (yy,mm),xs in months.items():
        band(wD,r,month_fmt(lang,yy,mm,len(xs)),LIME2,INK,len(cols));r+=1
        for x in xs:
            vals=[x['id'],x['end'],x['content'],x.get('done',''),T[x['status']],x.get('targets','')]+([x['first_ver']] if has_ver else [])+([repk(x)] if 'rep' in idx else [])+[x.get('next','')]
            put(wD,r,vals,cols,TX,x);wD.cell(r,2).number_format='yyyy-mm-dd'
            if 'rep' in idx: replink(wD,r,len(cols)-1,x)
            if x.get('next'): wD.cell(r,len(cols)).font=f(size=9,bold=True,color=ALERT)
            r+=1
    # 진행 중
    cols=[('c_id',9),('c_what',42),('c_sofar',52),('c_next',36),('c_req_at',11),('c_age',8)]+([('rep',10)] if 'rep' in idx else [])
    head(wW,T['s_wip'],T['wip_sub'],cols)
    r=5
    home=f"'{T['s_home']}'!$J$2"
    for k,bg,fg,pre in(('g_make',ALERT,WHITE,'turn_owner'),('g_rel',ALERT,WHITE,'turn_owner'),('g_contact',ALERT,WHITE,'turn_owner'),('g_ans',AMBER,INK,'turn_req'),('g_val',AMBER,INK,'turn_req')):
        xs=sorted(gw[k],key=lambda z:parse(z['when']))
        if not xs: continue
        band(wW,r,f"{T[pre]} · {T[k]}  {count_fmt(lang,len(xs))}",bg,fg,len(cols));r+=1
        for x in xs:
            vals=[x['id'],x['content'],x.get('done',''),x.get('next',''),parse(x['when']),f"=INT({home}-E{r})"]+([repk(x)] if 'rep' in idx else [])
            put(wW,r,vals,cols,{2,3,4},x);wW.cell(r,5).number_format='yyyy-mm-dd';wW.cell(r,6).number_format=f'0"{T["days"]}"'
            if 'rep' in idx: replink(wW,r,7,x)
            r+=1
    # 시작 전·안 함
    cols=[('c_id',9),('c_what',42),('c_why',60),('c_next',30),('c_req_at',11)]
    head(wX,T['s_rest'],T['rest_sub'],cols)
    r=5
    for k,bg,fg in(('st_todo',SOFT,INK),('st_no',WHITE,MUTE)):
        xs=sorted([x for x in R if x['stage']==k],key=lambda z:parse(z['when']))
        if not xs: continue
        band(wX,r,f"{T[k]}  {count_fmt(lang,len(xs))}",bg,fg,len(cols));r+=1
        for x in xs:
            put(wX,r,[x['id'],x['content'],x.get('done',''),x.get('next',''),parse(x['when'])],cols,{2,3,4},x);wX.cell(r,5).number_format='yyyy-mm-dd';r+=1
    # ── 배포 이력 ── 없으면 시트를 만들지 않는다
    rel=D.get('releases') or []
    if rel:
        wr=wb.create_sheet(T['s_rel']);wr.sheet_view.showGridLines=False
        wr['A1']=T['s_rel'];wr['A1'].font=f(size=16,bold=True);wr.row_dimensions[1].height=26
        wr['A2']=T['r_sub'];wr['A2'].font=f(color=MUTE)
        chans=[]
        for v in rel:
            for k in (v.get('channels') or {}):
                if k not in chans: chans.append(k)
        H_=[(T['r_ver'],9),(T['r_code'],7),(T['r_ref'],10),(T['r_when'],16),(T['r_tag'],16)]+[(k,30) for k in chans]+[(T['r_note'],20),(T['r_reqs'],40)]
        for j,(t,w_) in enumerate(H_,1):
            c=wr.cell(4,j,t);c.font=f(bold=True,color=WHITE);c.fill=fl(INK);c.alignment=CEN;wr.column_dimensions[CL(j)].width=w_
        wr.row_dimensions[4].height=26
        firsts={}
        for x in R:
            if x['first_ver']: firsts.setdefault(x['first_ver'],[]).append(x['id'])
        for i,v in enumerate(rel):
            r=5+i;lab=v.get('label') or v.get('version')
            row=[v.get('version',''),v.get('code',''),v.get('ref',''),parse(v.get('when')) if v.get('when') else '',v.get('tag','')]+[(v.get('channels') or {}).get(k,'') for k in chans]+[v.get('note',''),', '.join(firsts.get(lab,[]))]
            hs=[]
            for j,val in enumerate(row,1):
                c=wr.cell(r,j,val);c.font=f(size=9);c.border=btm;c.alignment=TOP if j>=6 else CT
                if j>=6: hs.append((val,H_[j-1][1],9))
            if v.get('when'): wr.cell(r,4).number_format=dfmt(v['when'])
            if v.get('url'):
                c=wr.cell(r,3);c.hyperlink=v['url'];c.font=f(size=9,**LINK)
            wr.row_dimensions[r].height=height(hs)
            if v.get('current'):
                for j in range(1,len(row)+1): wr.cell(r,j).fill=fl(LIME3)
        wr.freeze_panes='D5'
    # ── 문의·회신 ──
    rounds=D.get('rounds') or []
    if rounds:
        wq=wb.create_sheet(T['s_qa']);wq.sheet_view.showGridLines=False
        wq['A1']=T['s_qa'];wq['A1'].font=f(size=16,bold=True);wq.row_dimensions[1].height=26
        wq['A2']=T['q_sub'];wq['A2'].font=f(color=MUTE)
        Q=[('q_round',8,'round'),('q_sent',16,'sent'),('q_dir',18,'dir'),('q_route',10,'route'),('q_body',40,'body'),('q_n',7,'n'),('q_reply',16,'reply'),('q_sum',44,'answer'),('q_state',10,'state'),('q_src',20,'source')]
        for j,(k,w_,_) in enumerate(Q,1):
            c=wq.cell(4,j,T[k]);c.font=f(bold=True,color=WHITE);c.fill=fl(INK);c.alignment=CEN;wq.column_dimensions[CL(j)].width=w_
        for i,q_ in enumerate(rounds):
            r=5+i;hs=[]
            for j,(k,w_,n) in enumerate(Q,1):
                v=q_.get(n,'')
                if n in('sent','reply') and v: nf=dfmt(v);v=parse(v)
                else: nf=None
                c=wq.cell(r,j,v);c.font=f(size=9);c.border=btm;c.alignment=TOP if n in('body','answer','source','dir') else CT
                if nf: c.number_format=nf
                if isinstance(v,str): hs.append((v,w_,9))
            wq.row_dimensions[r].height=height(hs)
            if q_.get('alert'): wq.cell(r,9).font=f(size=9,bold=True,color=ALERT)
        wq.freeze_panes='A5'
    # ── 안내 ──
    g=wb.create_sheet(T['s_guide']);g.sheet_view.showGridLines=False
    for c_,w_ in zip('ABC',[24,60,52]): g.column_dimensions[c_].width=w_
    g['A1']=T['s_guide'];g['A1'].font=f(size=16,bold=True);y=3
    def sec(t):
        nonlocal y
        g.cell(y,1,t).font=f(bold=True,size=11);y+=1
    def line(*v,bg=None,fg=INK):
        nonlocal y
        for j,val in enumerate(v,1):
            c=g.cell(y,j,val);c.font=f(size=9,bold=(j==1),color=fg if j==1 else INK);c.alignment=TOP;c.border=btm
        if bg: g.cell(y,1).fill=fl(bg)
        g.row_dimensions[y].height=height([(val,(24,60,52)[j],9) for j,val in enumerate(v)]);y+=1
    sec(T['g_stage'])
    for k,d in(('st_done','g_stage_done'),('st_wip','g_stage_wip'),('st_todo','g_stage_todo'),('st_no','g_stage_no')): line(T[k],T[d])
    y+=1;sec(T['g_status'])
    for n,bg,fg in STATUS: line(T[n],T['d_'+n],bg=bg,fg=fg)
    for key,title in(('method','g_method'),('scope','g_scope')):
        if D.get(key):
            y+=1;sec(T[title])
            for a_b in D[key]: line(*a_b)
    if D.get('differences'):
        y+=1;sec(T['g_diff'])
        for t in D['differences']: line(*t)
    for w in wb: fit_sheet(w,tune=(w is not h))
    for w in wb:
        w.page_setup.orientation='landscape';w.page_setup.fitToWidth=1;w.page_setup.fitToHeight=0;w.sheet_properties.pageSetUpPr.fitToPage=True
    wb.properties.title=D.get('title') or T['h_title']
    wb.active=0
    wb.save(out)

def recalc(out):
    c=[os.environ['RECALC_PY']] if os.environ.get('RECALC_PY') else glob.glob(os.path.expanduser('~/.claude/plugins/cache/*/*/*/skills/xlsx/scripts/recalc.py'))  # 다른 AI 는 RECALC_PY 로 재계산 도구 자리를 준다
    if not c: print('[모름] 재계산 도구가 없다. 수식 값을 확인하지 못했다'); sys.exit(3)
    p=subprocess.run([sys.executable,'scripts/recalc.py',os.path.abspath(out),'120'],cwd=os.path.dirname(os.path.dirname(c[0])),capture_output=True,text=True)
    tail=p.stdout[p.stdout.find('{'):] if '{' in p.stdout else p.stdout
    info=json.loads(tail) if tail.startswith('{') else {}
    if info.get('status')!='success': print('[실패] 재계산',tail[:400]); sys.exit(1)
    print('재계산 수식',info.get('total_formulas'),'오류 0')

if __name__=='__main__':
    if len(sys.argv)!=3: print(__doc__); sys.exit(2)
    D=json.load(open(sys.argv[1],encoding='utf8'))
    build(D,sys.argv[2]);recalc(sys.argv[2]);print('만듦',sys.argv[2],'요청',len(D['requests']))
