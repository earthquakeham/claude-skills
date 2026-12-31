#!/usr/bin/env python3
"""기존 추적 대장 xlsx 에서 데이터 JSON 을 되읽는다. 갱신은 이 JSON 을 고쳐 다시 build 한다.
  extract_tracker.py <대장.xlsx> <데이터.json>
사람이 엑셀에서 고친 상태·차례·내용도 함께 읽힌다. 파일 이름의 _Kor/_Jpn/_Eng/_Chn 으로 언어를 정한다."""
import sys, os, re, json, warnings, datetime as dt
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labels import labels, read_roles
from openpyxl import load_workbook
STAT=('live','ops','trial','data','answer','build','todo','check','no');TURNS=('owner','requester','both','none');KINDS=('feature','fix','dataop','doc','release','account')
def s(v):
    if v is None: return ''
    if isinstance(v,dt.datetime): return v.strftime('%Y-%m-%d') if v.hour==0 and v.minute==0 else v.strftime('%Y-%m-%d %H:%M')
    return str(v).strip()
def table(ws,hr,start):
    H=[c.value for c in ws[hr]]
    for r in range(start,ws.max_row+1):
        v={h:ws.cell(r,j+1) for j,h in enumerate(H) if h}
        yield v
def main(src,out):
    m=re.search(r'_(Kor|Jpn|Eng|Chn)\.xlsx$',src)
    if not m: print('파일 이름에 언어 표시(_Kor 등)가 없다'); sys.exit(1)
    lang=m.group(1);T=labels(lang)
    wb=load_workbook(src,data_only=True);fx=load_workbook(src)
    hx=fx[T['s_home']];roles=read_roles(lang,hx['B10'].value,hx['G10'].value)
    if roles: T=labels(lang,roles)
    rs={T[k]:k for k in STAT};rt={T[k]:k for k in TURNS};rk={T[k]:k for k in KINDS}
    D={'lang':lang,'as_of':'','requests':[],'applied':[],'releases':[],'rounds':[]}
    if roles: D['roles']=roles
    h=wb[T['s_home']];D['as_of']=s(h['J2'].value or h['H2'].value);tt=h['B1'].value
    if tt and tt!=T['h_title']: D['title']=tt
    ws=wb[T['s_req']];F=fx[T['s_req']];H=[c.value for c in ws[5]]
    col={n:H.index(T[n])+1 for n in('c_id','orig','type','area','when','basis','who','route','content','quote','status','now','done','next','turn','targets','decision','schema','ids','source') if T[n] in H}
    for r in range(6,ws.max_row+1):
        if not ws.cell(r,1).value: continue
        g=lambda n:s(ws.cell(r,col[n]).value) if n in col else ''
        x={'id':g('c_id'),'orig':g('orig'),'type':g('type'),'area':g('area'),'when':g('when'),'basis':g('basis'),'who':g('who'),'route':g('route'),'content':g('content'),'quote':g('quote'),'status':rs[g('status')],'now':g('now'),'done':g('done'),'next':g('next'),'turn':rt[g('turn')],'targets':g('targets'),'decision':g('decision'),'schema':g('schema'),'ids':g('ids'),'source':g('source')}
        D['requests'].append({k:v for k,v in x.items() if v})
    wa=wb[T['s_app']];Fa=fx[T['s_app']];H=[c.value for c in wa[4]];c={k:(H.index(T[k])+1 if T[k] in H else None) for k in('a_req','a_ref','a_when','a_kind','a_summary','a_areas','a_version','a_official')}
    for r in range(5,wa.max_row+1):
        if not wa.cell(r,1).value: continue
        ref=s(wa.cell(r,c['a_ref']).value);ln=Fa.cell(r,c['a_ref']).hyperlink
        a={'req':s(wa.cell(r,1).value),'ref':'' if ref==T['manual'] else ref,'when':s(wa.cell(r,c['a_when']).value),'kind':rk[s(wa.cell(r,c['a_kind']).value)],'summary':s(wa.cell(r,c['a_summary']).value),'areas':s(wa.cell(r,c['a_areas']).value)}
        if ln and ln.target: a['url']=ln.target
        if c['a_version'] and wa.cell(r,c['a_version']).value:
            a['version']=s(wa.cell(r,c['a_version']).value);a['official']=s(wa.cell(r,c['a_official']).value)==T['yes']
        D['applied'].append({k:v for k,v in a.items() if v not in('',None)})
    if T['s_rel'] in wb.sheetnames:
        wr=wb[T['s_rel']];Fr=fx[T['s_rel']];H=[c_.value for c_ in wr[4]];fixed={T['r_ver'],T['r_code'],T['r_ref'],T['r_when'],T['r_tag'],T['r_note'],T['r_reqs']}
        for r in range(5,wr.max_row+1):
            if not wr.cell(r,1).value and not wr.cell(r,3).value: continue
            g=lambda t:s(wr.cell(r,H.index(t)+1).value)
            v={'version':g(T['r_ver']),'code':g(T['r_code']),'ref':g(T['r_ref']),'when':g(T['r_when']),'tag':g(T['r_tag']),'note':g(T['r_note']),'channels':{k:s(wr.cell(r,j+1).value) for j,k in enumerate(H) if k not in fixed and wr.cell(r,j+1).value}}
            ln=Fr.cell(r,H.index(T['r_ref'])+1).hyperlink
            if ln and ln.target: v['url']=ln.target
            if wr.cell(r,1).fill.start_color.rgb and str(wr.cell(r,1).fill.start_color.rgb).upper().endswith('D1DE78'): v['current']=True
            v['label']=f"{v['version']}({v['code']})" if v['code'] else v['version']
            D['releases'].append({k:a for k,a in v.items() if a not in('',None,{})})
    if T['s_qa'] in wb.sheetnames:
        wq=wb[T['s_qa']];H=[c_.value for c_ in wq[4]];m_=dict(q_round='round',q_sent='sent',q_dir='dir',q_route='route',q_body='body',q_n='n',q_reply='reply',q_sum='answer',q_state='state',q_src='source')
        for r in range(5,wq.max_row+1):
            if not any(wq.cell(r,j).value for j in range(1,len(H)+1)): continue
            q={n:s(wq.cell(r,H.index(T[k])+1).value) for k,n in m_.items()}
            q={k:v for k,v in q.items() if v}
            if wq.cell(r,H.index(T['q_state'])+1).font.b: q['alert']=True
            D['rounds'].append(q)
    g=wb[T['s_guide']];sec=None;bucket={T['g_method']:'method',T['g_scope']:'scope',T['g_diff']:'differences'}
    known={T['g_stage'],T['g_status']}
    for r in range(3,g.max_row+1):
        a,b,c_=(s(g.cell(r,j).value) for j in(1,2,3))
        if a in bucket: sec=bucket[a];D[sec]=[];continue
        if a in known: sec=None;continue
        if sec and a: D[sec].append([x for x in(a,b,c_) if x])
    for r in range(11,h.max_row+1):
        if h.cell(r,2).value==T['tabs']:
            notes=[str(h.cell(i,2).value)[2:] for i in range(r+3,h.max_row+1) if h.cell(i,2).value]
            if notes: D['home_notes']=notes
    json.dump(D,open(out,'w',encoding='utf8'),ensure_ascii=False,indent=1)
    print('읽음 요청',len(D['requests']),'적용',len(D['applied']),'버전',len(D['releases']),'문의',len(D['rounds']))
if __name__=='__main__':
    if len(sys.argv)!=3: print(__doc__); sys.exit(2)
    main(sys.argv[1],sys.argv[2])
