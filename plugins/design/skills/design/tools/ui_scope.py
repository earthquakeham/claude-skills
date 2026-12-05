#!/usr/bin/env python3
# ui_scope.py — choose 고르기 화면 개선판: 메뉴 계층 범위 × 기능 (2026-12-01 사용자)
#   «내가 어떤 화면의 어떤 기능을 바꾸는지 눈으로 알아야 한다 · 상위에서 고르면 하위는 따라 바뀌고 그렇게 표시한다»
# 입력
#   pos.json  {vw:[W,H], S:[모양 지문…], O:{화면 경로: [[기능, 지문 번호, 개수, x, y, w, h, 예시 글], …]}}
#             (ui_inventory 의 수집기를 첫 화면 안 요소 위치(at)와 함께 돌린 결과 — 첫 화면에 보이는 요소만)
#   shots/    화면 경로마다 첫 화면 사진 + map.json {경로: 파일 이름}
#   설정      프로젝트 ui_design.json 의 "scope" — zones·menus(범위 나무) · fn_map(조사 기능 → 후보 묶음) · catalog(후보 CSS, 토큰만) · tokens(CSS 변수)
# 출력: 한 장 HTML — 범위 단계를 차례로: 1단계 사이트 전체(기능마다 하나씩, 다 골라야 마침) → 2단계 메뉴별 예외 → 3단계 화면별 예외 → 확정
#   (2026-12-01 사용자: 범위 나무부터 고르게 하니 직관적이지 않다 · 1단계를 마친 뒤 2·3단계로 가는 방식)
#   단계마다 «확정»·«건너뛰기», 기능마다 Claude 에게 줄 의견 칸 — 고른 것·의견이 쌓여 4 «모아 보기»에서 최종 확정(같은 날 사용자)
#   저장: picks/all {map, notes:{'단계|기능'|'all': 글}, done:{단계: ok|skip}} · 확정: final/now {at, picks, notes, stages, sent}
#   고른 것은 db picks/all {범위 키: {기능: 후보}}, 확정은 final/now {at, picks, sent}.
#   범위 키: "*" 사이트 전체 › "z:<구역>" › "m:<구역>/<메뉴>" › "s:<화면 경로>" — 같은 기능은 가장 가까운 위 범위에서 고른 것을 따른다.
# 사용: python3 ui_scope.py pos.json shots/ ui_design.json out.html [제목]   |   --selftest
import sys, os, json, re, html

E = html.escape

def tree(cfg, paths):
    """화면 경로 → (구역, 메뉴) 와 범위 나무. 설정 순서가 곧 우선순위다."""
    zones, menus = cfg['zones'], cfg.get('menus', [])
    def zone_of(p): return next(z for z in zones if any(p == x or p.startswith(x.rstrip('/') + '/') or x == '/' for x in z['prefix']))
    def menu_of(p, z): return next((m for m in menus if m['zone'] == z['key'] and re.search(m['match'], p)), {'key': '_etc', 'name': '그 밖 화면'})
    where = {}
    for p in paths:
        z = zone_of(p); m = menu_of(p, z); where[p] = (z['key'], m['key'])
    nodes = [{'k': '*', 'name': '사이트 전체', 'd': 0, 'up': None}]
    for z in zones:
        zp = [p for p in paths if where[p][0] == z['key']]
        if not zp: continue
        zk = 'z:' + z['key']; nodes.append({'k': zk, 'name': z['name'], 'd': 1, 'up': '*'})
        for m in menus + [{'zone': z['key'], 'key': '_etc', 'name': '그 밖 화면'}]:
            if m['zone'] != z['key']: continue
            mp = [p for p in zp if where[p][1] == m['key']]
            if not mp: continue
            mk = f"m:{z['key']}/{m['key']}"; nodes.append({'k': mk, 'name': m['name'], 'd': 2, 'up': zk})
            for p in mp: nodes.append({'k': 's:' + p, 'name': p, 'd': 3, 'up': mk, 'p': p})
    return nodes

def fn_of(f, sig, fmap):
    tag = sig.split('|')[0]
    return fmap.get(f + '@' + tag) or fmap.get(f)

def build(pos, shots, cfg, title):
    sc = cfg['scope']; fmap = sc['fn_map']; S = pos['S']
    mp = json.load(open(os.path.join(shots, 'map.json')))
    paths = [p for p in pos['O'] if p in mp and p not in sc.get('skip', [])]
    screens = {}
    for p in paths:
        els = []; h1 = ''
        for f, si, n, x, y, w, h, s in pos['O'][p]:
            if f == '제목' and S[si].startswith('H1') and not h1: h1 = s
            k = fn_of(f, S[si], fmap)
            if k: els.append([k, x, y, w, h, n, s, si])   # si = 지금 모양 묶기용 지문 번호
        screens[p] = {'img': 'shots/' + mp[p], 'label': sc.get('labels', {}).get(p) or h1 or p, 'els': els}
    nodes = tree(sc, paths)
    for nd in nodes:
        if 'p' in nd: nd['name'] = screens[nd['p']]['label']
    data = {'vw': pos['vw'], 'nodes': nodes, 'screens': screens, 'cat': sc['catalog']}
    J = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    return PAGE.replace('__TITLE__', E(title)).replace('__TOK__', sc.get('tokens', '')).replace('__DATA__', J)

PAGE = r"""<title>__TITLE__</title>
<style>
:root{__TOK__}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 "IBM Plex Sans","Noto Sans KR",sans-serif;background:var(--colors-canvas);color:var(--colors-ink)}
.steps{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:2px;padding:10px 24px;background:var(--colors-surface-card);border-bottom:1px solid var(--colors-hairline)}
main{max-width:1180px;margin:0 auto;padding:20px 24px 120px}
h2{font-size:22px;margin:0 0 4px}.inh{margin:0 0 6px;padding:8px 10px;background:var(--colors-surface-elevated);box-shadow:inset 3px 0 var(--colors-brand-purple);font-size:14px}.inh b{color:var(--colors-brand-purple);margin-right:8px;font-size:13px}
.runbar{padding:8px 24px;background:var(--colors-surface-elevated);font-size:13px;color:var(--colors-body);text-align:center}.runbar b{color:var(--colors-brand-purple);margin-right:8px}.runbar span{margin-left:14px;color:var(--colors-muted)}
.kick{margin:0 0 6px;font-size:13px;font-weight:700;color:var(--colors-brand-purple)}
.inrow{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:4px;margin:0 0 18px;padding:8px 10px;background:var(--colors-surface-card);border:1px solid var(--colors-hairline)}.inrow span{width:100%;text-align:center;font-size:12px;font-weight:700;color:var(--colors-muted);margin-right:6px}.inrow i{font-style:normal;color:var(--colors-hairline-strong)}
button.tb{border:0;background:none;padding:6px 10px;font:inherit;font-size:14px;cursor:pointer;color:var(--colors-muted)}button.tb:hover{color:var(--colors-ink)}button.tb.done{color:var(--colors-ink)}button.tb.done::before{content:'✓ ';color:var(--colors-brand-purple)}
button.tb.on{color:var(--colors-ink);font-weight:700;background:var(--colors-surface-elevated);box-shadow:inset 0 -3px var(--colors-brand-purple)}button.tb:disabled{opacity:.35;cursor:default}.steps i,.inrow i{font-style:normal;color:var(--colors-hairline-strong)}.lead{color:var(--colors-muted);margin:0 0 18px}
h3{font-size:16px;margin:26px 0 4px}h3 small{font-weight:400;color:var(--colors-muted);font-size:13px;margin-left:6px}
.looks{display:flex;flex-wrap:wrap;gap:10px}
.look{width:260px;border:1px solid var(--colors-hairline);background:var(--colors-surface-card);font-size:12px;color:var(--colors-muted)}
.look span{display:block;padding:5px 8px}
.mag{background-repeat:no-repeat;background-color:#fff;display:block}
.opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px;margin-top:8px}
.opt{border:1px solid var(--colors-hairline);background:var(--colors-surface-card);padding:10px;cursor:pointer;display:flex;flex-direction:column;gap:6px}
.opt:hover{border-color:var(--colors-ink)}.opt.sel{border:4px solid #39ff14;box-shadow:0 0 0 2px #1b1726,0 0 18px 4px rgba(57,255,20,.75);padding:7px;position:relative;z-index:1}.opt.sel .mk{color:#0a7a00;font-size:13px}
.opt .stg{min-height:70px;display:flex;align-items:center;gap:8px;padding:8px;background:var(--colors-canvas);overflow:hidden}
.opt b{font-size:14px}.opt small{color:var(--colors-muted);font-size:12px}.opt .mk{font-size:12px;font-weight:600;color:var(--colors-brand-purple);min-height:18px}
table{width:100%;border-collapse:collapse;background:var(--colors-surface-card);border:1px solid var(--colors-hairline);margin-top:8px}
td{border-top:1px solid var(--colors-hairline);padding:6px 10px;vertical-align:middle;font-size:13px}
tr.z td{background:var(--colors-surface-elevated);font-weight:700}tr.s td:first-child{padding-left:34px;color:var(--colors-muted)}
td.nm{width:200px}td.mg{width:240px}td.mg .mag{width:220px;height:56px;border:1px solid var(--colors-hairline)}
textarea{width:100%;font:inherit;font-size:14px;padding:8px 10px;border:1px solid var(--colors-hairline-strong);background:var(--colors-surface-card);border-radius:0;resize:vertical}
main ul{margin:6px 0;padding-left:20px}main li{margin:3px 0}
select{font:inherit;font-size:13px;padding:4px 6px;border:1px solid var(--colors-hairline-strong);background:var(--colors-surface-card);border-radius:0;max-width:260px}
.st{font-size:12px;padding:1px 6px;border:1px solid;white-space:nowrap}.st.up{border-color:#a66a00;color:#a66a00}.st.own{border-color:var(--colors-brand-purple);color:var(--colors-brand-purple)}.st.keep{border-color:var(--colors-hairline-strong);color:var(--colors-muted)}
td button.lk{border:0;background:none;color:var(--colors-link);text-decoration:underline;cursor:pointer;font:inherit;font-size:12px;padding:0}
tr.pv td{background:var(--colors-canvas)}.shot{position:relative;display:inline-block;border:1px solid var(--colors-hairline)}.shot img{display:block;width:100%}
.box{position:absolute;outline:2px solid #d0342c;outline-offset:1px}
.bar{position:fixed;left:0;right:0;bottom:0;background:var(--colors-surface-card);border-top:1px solid var(--colors-hairline-strong);padding:10px 24px;display:flex;gap:10px;align-items:center}
.bar button{border:1px solid var(--colors-hairline-strong);background:var(--colors-surface-card);padding:7px 18px;font:inherit;cursor:pointer}
.steps em{font-style:normal;font-size:12px;font-weight:700;color:var(--colors-muted);align-self:center;min-width:86px}
.bar #go,.bar #fin{background:var(--colors-ink);color:var(--colors-canvas);border-color:var(--colors-ink)}.bar button:disabled{opacity:.35;cursor:default}
.bar span{font-size:13px;color:var(--colors-muted)}
</style>
<div id=run></div><div class=steps id=stages></div>
<main id=main></main>
<div class=bar><button id=pv>← 이전 것</button><button id=nx>다음 것 →</button><span id=cnt></span><button id=skip style="margin-left:auto">건너뛰기</button><button id=go>다음 단계</button><button id=fin style="margin-left:auto">최종 확정</button></div>
<script>
const D=__DATA__;const VW=D.vw[0];const N=Object.fromEntries(D.nodes.map(n=>[n.k,n]));const CAT=Object.fromEntries(D.cat.map(c=>[c.id,c]));
let RUN=null,P={},NOTES={},DONE={},FIN=null,DBX=null,stage=1,step=0,open=null;const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const chain=k=>{const o=[];for(let n=N[k];n;n=N[n.up])o.unshift(n.k);return o};
const under=k=>D.nodes.filter(n=>n.p&&chain(n.k).includes(k)).map(n=>n.p);
const has=(p,f)=>D.screens[p].els.some(e=>e[0]==f);
const FNS=D.cat.filter(c=>Object.keys(D.screens).some(p=>has(p,c.id)));
function eff(k,f){const c=chain(k);for(let i=c.length-1;i>=0;i--){const v=P[c[i]]&&P[c[i]][f];if(v)return{o:v,from:c[i]}}return null}
const lab=(f,o)=>(CAT[f].opts.find(x=>x.id==o)||{label:o}).label;
function mag(p,e,w,h){const s=D.screens[p],[,x,y,ew,eh]=e;const R=Math.min(Math.max(ew*1.5,w*0.9,200),600),z=w/R,cx=ew>R*0.8?x+R*0.45:x+ew/2,cy=y+eh/2;/* 아주 넓은 요소는 왼쪽 앞부분을 크게 */
 return `background-image:url('${s.img}');background-size:${VW*z}px auto;background-position:${-(cx*z-w/2)}px ${-(cy*z-h/2)}px`}
function shot(p,f,W){const s=D.screens[p],k=W/VW;return `<div class=shot style="width:${W}px"><img src="${esc(s.img)}" alt="">${s.els.filter(e=>e[0]==f).map(e=>`<i class=box style="left:${e[1]*k}px;top:${e[2]*k}px;width:${e[3]*k}px;height:${e[4]*k}px"></i>`).join('')}</div>`}
function sample(f,o,txt){const st=(o.css||'')+';border-radius:0';const on=st+';'+(o.on||'');const t=esc(txt||'예시');
 if(f=='input')return `<span style="display:inline-block;width:180px;padding:8px 12px;font-size:14px;color:var(--colors-muted);background:var(--colors-surface-card);border:1px solid var(--colors-hairline);${st}">${t}</span>`;
 if(f=='dropdown')return `<span style="display:inline-flex;justify-content:space-between;width:180px;padding:8px 12px;font-size:14px;background:var(--colors-surface-card);border:1px solid var(--colors-hairline);${st}">${t}<span>⌄</span></span>`;
 if(f=='multi')return `<label style="display:flex;gap:6px;align-items:center"><input type=checkbox checked style="${st}">${t}</label><label style="display:flex;gap:6px;align-items:center"><input type=checkbox style="${st}">다른 항목</label>`;
 if(f=='link')return `<a href="#" onclick="return false" style="${st}">${t}</a>`;
 if(f=='single'||f=='nav'||f=='tabs')return `<span style="display:inline-block;padding:6px 12px;font-size:14px;${on}">${t}</span><span style="display:inline-block;padding:6px 12px;font-size:14px;${st}">다른 항목</span>`;
 if(f=='status'||f=='tag')return `<span style="display:inline-block;font-size:13px;color:#1e7d45;${st}">${t}</span>`;
 if(f=='fold')return `<span style="display:block;width:100%;padding:8px 10px;font-size:14px;${st}">▸ ${t}</span>`;
 return `<span style="display:inline-block;padding:7px 16px;font-size:14px;${st}">${t}</span>`}
function firstIn(k,f){for(const p of under(k)){const e=D.screens[p].els.find(e=>e[0]==f);if(e)return[p,e]}return null}
function row(n,f,hdr){const fi=firstIn(n.k,f);if(!fi)return '';const [p,e]=fi;const x=eff(n.k,f),own=P[n.k]&&P[n.k][f];const upE=eff(n.up,f);
 const st=own?`<span class="st own">따로 정함</span>`:x?`<span class="st up">↑ ${esc(N[x.from].name)} 따라감</span>`:`<span class="st keep">지금 그대로</span>`;
 const sel=hdr?'':`<select data-k="${esc(n.k)}"><option value="">위를 따름 → ${esc(upE?lab(f,upE.o):'지금 그대로')}</option>${CAT[f].opts.map(o=>`<option value="${o.id}"${own==o.id?' selected':''}>따로: ${esc(o.label)}</option>`).join('')}</select>`;
 const nsc=under(n.k).filter(q=>has(q,f)).length;
 let h=`<tr class="${hdr?'z':n.d==3?'s':''}"><td class=nm>${esc(n.name)}${n.d<3?` <small>· ${nsc}화면</small>`:''}</td><td class=mg><span class=mag style="${mag(p,e,220,56)}"></span></td><td>${st} ${x?'«'+esc(lab(f,x.o))+'»':''}</td><td>${sel}</td><td>${n.d==3?`<button class=lk data-v="${esc(n.k)}">${open==n.k?'사진 닫기':'사진 보기'}</button>`:''}</td></tr>`;
 if(n.d==3&&open==n.k)h+=`<tr class=pv><td colspan=5>${shot(p,f,900)}</td></tr>`;return h}
const S1n=()=>FNS.filter(c=>P['*']&&P['*'][c.id]).length;
const STG=['','1단계 · 사이트 전체','2단계 · 메뉴별 예외','3단계 · 화면별 예외','4 · 모아 보기 · 최종 확정'];
const DL={ok:'✓ 확정',skip:'건너뜀'};
const noteBox=(k,ph)=>{const [st,f]=k.split('|'),up=f?upNote(+st,f):null;return `<h3>Claude 에게 바라는 점<small>선택만으로 부족하면 적어 주세요 — 고른 것과 함께 모여 최종 확정 때 전달됩니다</small></h3>${up?`<div class=inh><b>↑ ${up[0]}단계 의견 따라감</b> ${esc(up[1])}</div>`:''}<textarea data-n="${esc(k)}" rows=3 placeholder="${esc(up?'위 의견은 이 단계에도 그대로 적용됩니다 — 더하거나 바꿀 것만 적으세요':ph)}">${esc(NOTES[k]||'')}</textarea>`};
const upNote=(st,f)=>{for(let u=st-1;u>=1;u--){const v=NOTES[u+'|'+f];if(v&&v.trim())return [u,v]}return null};
function pickList(){const out=[];for(const n of D.nodes){const v=P[n.k];if(!v)continue;out.push(`<li><b>${esc(chain(n.k).slice(n.d?1:0).map(c=>N[c].name).join(' › '))}</b> — ${Object.entries(v).map(([f,o])=>esc(CAT[f].label.split('(')[0])+' → «'+esc(lab(f,o))+'»').join(' · ')}</li>`)}return out.join('')}
function noteList(){return Object.entries(NOTES).filter(([k,v])=>v.trim()&&k!='all').map(([k,v])=>{const [s,f]=k.split('|');return `<li><b>${esc(STG[s])} · ${esc(CAT[f]?CAT[f].label.split('(')[0]:f)}</b> — ${esc(v)}</li>`}).join('')}
function render(){const F=FNS[step],f=F.id;
 $('#stages').innerHTML=[1,2,3,4].map(s=>`<button data-g="${s}" class="tb${s==stage?' on':''}${DONE[s]?' done':''}"${s==1||DONE[s-1]?'':' disabled'}>${STG[s]}${DONE[s]?' — '+(DONE[s]=='ok'?'확정':'건너뜀'):''}${s==1?` · 고른 기능 ${S1n()}/${FNS.length}`:''}</button>`).join('<i>›</i>');
 const chips=`<div class=inrow><span>이 단계에서 정할 것 ${step+1} / ${FNS.length}</span>${FNS.map((c,i)=>{const d=stage==1?P['*']&&P['*'][c.id]:D.nodes.some(n=>n.d==(stage==2?2:3)&&P[n.k]&&P[n.k][c.id]);const m=NOTES[stage+'|'+c.id]&&NOTES[stage+'|'+c.id].trim();return `<button data-s="${i}" class="tb${i==step?' on':''}${d?' done':''}">${esc(c.label.split('(')[0])}${m?' ✎':''}</button>`}).join('<i>›</i>')}</div>`;
 const all=Object.keys(D.screens).filter(p=>has(p,f));const s0=firstIn('*',f);let h;
 if(stage==4){const pl=pickList(),nl=noteList();
  h=`<h2>모아 보기 · 최종 확정</h2><p class=lead>지금까지 고른 것과 적은 의견입니다. 고칠 것이 있으면 위 단계 단추로 돌아가 고치세요. «최종 확정»을 누르면 이 내용 그대로 Claude 가 반영합니다.</p>`;
  h+=`<h3>단계</h3><ul>${[1,2,3].map(s=>`<li>${STG[s]} — ${DONE[s]?DL[DONE[s]]:'아직'}</li>`).join('')}</ul>`;
  h+=`<h3>고른 것<small>범위 › 기능 → 모양 · 고르지 않은 것은 지금 그대로</small></h3>${pl?`<ul>${pl}</ul>`:'<p class=lead>고른 것이 없습니다.</p>'}`;
  h+=`<h3>적은 의견</h3>${nl?`<ul>${nl}</ul>`:'<p class=lead>적은 의견이 없습니다.</p>'}`;
  h+=noteBox('all','전체에 대한 요청 — 예: «작업실은 전체적으로 더 촘촘하게», «보라색은 아껴 써 줘»');
  $('#main').innerHTML=h;paint();return}
 if(stage==1){const looks={};for(const p of all)for(const e of D.screens[p].els)if(e[0]==f){const L=looks[e[7]]||(looks[e[7]]={p,e,ps:new Set});L.ps.add(p)}
  const site=P['*']&&P['*'][f];const top=Object.values(looks).sort((a,b)=>b.ps.size-a.ps.size)[0];const k0=top?[top.p,top.e]:s0;
  h=`<p class=kick>${STG[1]}</p>${chips}<h2>${esc(F.label)}</h2><p class=lead>${esc(F.what)} — 사이트 화면 ${all.length}곳에서 씁니다. 마음에 드는 것을 누르고 필요하면 아래에 의견을 적은 뒤 «다음 것 →». 고르지 않고 넘어가면 그대로 둡니다.</p>`;
  h+=`<h3>지금은 이렇게 ${Object.keys(looks).length}가지 모양입니다<small>실제 화면에서 잘라 낸 것 · 많이 쓰는 순</small></h3><div class=looks>${Object.values(looks).sort((a,b)=>b.ps.size-a.ps.size).slice(0,8).map(L=>`<div class=look><span class=mag style="width:258px;height:64px;${mag(L.p,L.e,258,64)}"></span><span>${L.ps.size}화면 · 예: ${esc(D.screens[L.p].label)}</span></div>`).join('')}</div>`;
  h+=`<h3>사이트 전체를 어떤 모양으로 할까요?<small>모든 화면이 이것을 따릅니다 · 다시 누르면 고름 취소</small></h3><div class=opts>${F.opts.map(o=>{const on=site==o.id;return `<div class="opt${on?' sel':''}" data-o="${o.id}"><div class=mk>${on?'✓ 고름':''}</div>${o.id=='keep'?`<span class=mag style="height:70px;${mag(k0[0],k0[1],210,70)}"></span>`:`<div class=stg>${sample(f,o,s0[1][6])}</div>`}<b>${esc(o.label)}</b><small>${esc(o.desc)}</small></div>`}).join('')}</div>`;
  h+=noteBox('1|'+f,'예: «짙은 칠이 좋은데 글자를 조금 더 굵게», «보라는 결제 단추에만»')}
 else{const site=eff('*',f);
  h=`<p class=kick>${STG[stage]}</p>${chips}<h2>${esc(F.label)}</h2><p class=lead>사이트 전체는 «${esc(site?lab(f,site.o):'지금 그대로')}»${upNote(stage,f)?' + 1단계 의견':''}입니다. ${stage==2?'메뉴':'화면'}마다 다르게 할 것만 오른쪽에서 «따로»를 고르세요. 없으면 다음으로 넘어가거나 이 단계를 건너뛰면 됩니다.</p>`;
  const rows=stage==2?D.nodes.filter(n=>n.d==1||n.d==2).map(n=>row(n,f,false).replace('<tr class=""','<tr class="'+(n.d==1?'z':'')+'"')).join(''):D.nodes.filter(n=>n.d==2).map(m=>{const r=D.nodes.filter(n=>n.up==m.k).map(n=>row(n,f)).join('');return r?row(m,f,true)+r:''}).join('');
  h+=`<table>${rows}</table>`+noteBox(stage+'|'+f,stage==2?'예: «구매대행은 단추를 더 크게»':'예: «결제 화면만 보라 칠»')}
 $('#main').innerHTML=h;paint()}
function runBar(){const el=$('#run');if(!RUN||!RUN.request){el.innerHTML='';return}const m=(RUN.modes||[]),i=m.indexOf('choose'),nx=i>=0?m.slice(i+1):[];el.innerHTML=`<div class=runbar><b>처음 요청</b> ${esc(RUN.request)}<span>지금: 부품 모양 고르기${nx.length?' · 확정하면 이어서: '+esc(nx.join(' → ')):''}</span></div>`}
function paint(){runBar();const n=Object.values(P).reduce((a,v)=>a+Object.keys(v).length,0),nn=Object.values(NOTES).filter(v=>v.trim()).length,done=FIN&&FIN.done,sent=FIN&&FIN.sent&&!done;const s4=stage==4;
 $('#pv').style.display=$('#nx').style.display=s4?'none':'';$('#pv').disabled=step==0;$('#nx').disabled=step==FNS.length-1;
 $('#go').style.display=$('#skip').style.display=s4?'none':'';$('#go').textContent=`${STG[stage].split(' ·')[0]} 확정 → 다음 단계`;$('#skip').textContent=`${STG[stage].split(' ·')[0]} 건너뛰기`;
 const k=$('#fin');k.style.display=s4?'':'none';k.disabled=!DBX||sent;k.textContent=done?'✓ 반영됨 — 다시 보내기':sent?'⏳ Claude 가 반영 중':`최종 확정 — Claude 에게 보내기`;
 $('#cnt').textContent=(DBX?'':'⚠️ 저장 연결 안 됨 · ')+`모인 것: 고른 것 ${n}개 · 의견 ${nn}개`}
function set(k,f,o){P[k]=P[k]||{};if(o)P[k][f]=o;else delete P[k][f];if(!Object.keys(P[k]).length)delete P[k];render();save()}
let T=null;async function save(){if(!DBX)return;try{await DBX.doc('picks/all').set({map:P,notes:NOTES,done:DONE,at:new Date().toISOString()})}catch(e){$('#cnt').textContent='저장 실패: '+(e.code||e.message)}}
async function wake(text){try{const cm=await window.claude.use('comments');if(cm&&await cm.canSendToClaude()==='available'){await cm.sendToClaude({anchor:await cm.anchorFor(document.body),text});return true}}catch(e){}return false}
const go=(s,i)=>{stage=s;step=i;open=null;render();scrollTo(0,0)};
document.addEventListener('input',e=>{const t=e.target;if(t.matches('textarea[data-n]')){NOTES[t.dataset.n]=t.value;clearTimeout(T);T=setTimeout(()=>{save();paint()},600)}});
document.addEventListener('change',e=>{const t=e.target;if(t.matches('select[data-k]'))set(t.dataset.k,FNS[step].id,t.value)});
const keep=()=>document.querySelectorAll('textarea[data-n]').forEach(x=>{if((NOTES[x.dataset.n]||'')!=x.value){NOTES[x.dataset.n]=x.value;clearTimeout(T);T=setTimeout(()=>{save();paint()},300)}});
document.addEventListener('compositionend',keep);document.addEventListener('focusout',keep);
document.addEventListener('pointerdown',keep,true);
document.addEventListener('click',async e=>{keep();const t=e.target.closest('[data-g],[data-s],[data-o],[data-v],#pv,#nx,#go,#skip,#fin');if(!t||t.disabled)return;const f=FNS[step].id;
 if(t.id=='pv')go(stage,step-1);else if(t.id=='nx')go(stage,step+1);
 else if(t.dataset.g)go(+t.dataset.g,0);else if(t.dataset.s)go(stage,+t.dataset.s);
 else if(t.id=='go'||t.id=='skip'){DONE[stage]=t.id=='go'?'ok':'skip';save();go(stage+1,0)}
 else if(t.dataset.o){const was=P['*']&&P['*'][f]==t.dataset.o;set('*',f,was?'':t.dataset.o)}   /* 고른 뒤 의견을 적을 수 있게 저절로 넘기지 않는다 */
 else if(t.dataset.v){open=open==t.dataset.v?null:t.dataset.v;render()}
 else if(t.id=='fin'){FIN={at:new Date().toISOString(),picks:P,notes:NOTES,stages:DONE,sent:true};paint();try{await DBX.doc('final/now').set(FIN)}catch(er){$('#cnt').textContent='저장 실패: '+(er.code||er.message);return}
  if(!await wake('[디자인 최종 확정 · 단계별] db final/now 의 picks(범위 키 → 기능 → 후보, keep=그대로)와 notes(단계|기능 → 의견, all=전체 요청)를 반영 — 가장 가까운 위 범위를 따른다 → 그다음 db meta/run 의 modes 에 남은 모드(apply → check 등)를 묻지 않고 끝까지 이어 가고 → final/now 에 done·result')){FIN.sent=false;paint();$('#cnt').textContent='Claude 를 깨우지 못했습니다 — 채팅에 «확정했다»라고 알려 주세요(모은 것은 저장됨).'}}});
render();
(async()=>{try{const db=await window.claude?.use?.('db');if(!db)return;   /* DBX 는 불러온 뒤에 켠다 — 그 전에 저장하면 내 것만으로 저장값을 덮는다 */
 try{const d=await db.doc('picks/all').get();const v=d&&d.data?JSON.parse(JSON.stringify(d.data()||null)):null;if(v&&v.map){   /* 저장소 값은 얼어 있어 고쳐 쓰면 조용히 무시된다 — 복사해서 쓴다(2026-12-01 실측: 눌러도 안 골라짐) */
 const lp=P,ln=NOTES,ld=DONE,dirty=Object.keys(lp).length||Object.keys(ln).length||Object.keys(ld).length;P=v.map;for(const k in lp)P[k]={...(P[k]||{}),...lp[k]};NOTES={...(v.notes||{}),...ln};DONE={...(v.done||{}),...ld};render()}}catch(e){}DBX=db;if(Object.keys(P).length||Object.keys(NOTES).length)save();   /* 불러오기 전에 고른 것은 저장값 위에 합친다 — 늦게 온 저장값이 방금 고른 것을 지우던 문제(2026-12-01) */   /* 처음 한 번만 읽는다 — 늦게 온 예전 값이 방금 누른 «단계 확정»을 덮던 문제(2026-12-01) */
 try{const r=await db.doc('meta/run').get();RUN=r&&r.data?JSON.parse(JSON.stringify(r.data()||null)):null}catch(e){}
 db.doc('final/now').onSnapshot(d=>{FIN=d&&d.data?d.data():FIN;paint()},()=>{});paint()}catch(e){paint()}})();
</script>"""




def selftest():
    import tempfile
    d = tempfile.mkdtemp(); os.makedirs(d + '/shots')
    json.dump({'/a': 'a.jpg', '/w/m/x': 'x.jpg'}, open(d + '/shots/map.json', 'w'))
    pos = {'vw': [1000, 500], 'S': ['BUTTON|x', 'H1|y'], 'O': {'/a': [['그 밖 단추', 0, 2, 1, 2, 3, 4, '열기'], ['제목', 1, 1, 0, 0, 9, 9, '홈']],
                                                             '/w/m/x': [['그 밖 단추', 0, 1, 1, 2, 3, 4, '추가']]}}
    cfg = {'scope': {'zones': [{'key': 'work', 'name': '작업실', 'prefix': ['/w']}, {'key': 'pub', 'name': '공개', 'prefix': ['/']}],
                     'menus': [{'zone': 'work', 'key': 'm', 'name': '메뉴엠', 'match': '^/w/m'}],
                     'fn_map': {'그 밖 단추': 'secondary'}, 'catalog': [{'id': 'secondary', 'label': '보조', 'what': '', 'opts': [{'id': 'keep', 'label': '그대로', 'desc': '', 'css': ''}]}]}}
    n = 0
    def ok(c, m):
        nonlocal n; assert c, m; n += 1
    nodes = tree(cfg['scope'], ['/a', '/w/m/x'])
    ok([x['k'] for x in nodes] == ['*', 'z:work', 'm:work/m', 's:/w/m/x', 'z:pub', 'm:pub/_etc', 's:/a'], f'범위 나무 순서: {[x["k"] for x in nodes]}')
    ok(fn_of('하나 고르기', 'SELECT|z', {'하나 고르기@SELECT': 'dropdown', '하나 고르기': 'single'}) == 'dropdown', '태그별 기능 나눔')
    h = build(pos, d + '/shots', cfg, 'T')
    ok("doc('final/now')" in h and 'picks/all' in h and 'sendToClaude' in h, '저장·확정·깨우기')
    ok('"label": "홈"' in h, 'H1 글이 화면 이름')
    ok('JSON.parse(JSON.stringify(d.data()' in h and 'for(const k in lp)' in h and 'picks/all\').get()' in h and 'onSnapshot(d=>{const v' not in h, '저장값은 처음 한 번만 읽음(덮어쓰기 방지)')
    ok('compositionend' in h and 'button.tb.on' in h, '의견 칸 지킴 · 두 줄 같은 탭 모양')
    ok("meta/run" in h and 'runbar' in h and '남은 모드' in h, '진행 장부 띠 · 확정 뒤 남은 모드 이어 가기')
    ok('upNote(+st,f)' in h and '의견 따라감' in h, '위 단계 의견을 아래 단계가 물려받음')
    ok('따라감' in h and '건너뛰기' in h and '3단계 · 화면별' in h and 'textarea data-n' in h and 'notes:NOTES' in h, '단계 차례·확정/건너뛰기·의견 칸·의견 저장')
    print(f'ui_scope selftest: {n} passed'); return 0

if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']: sys.exit(selftest())
    a = sys.argv[1:]
    if len(a) < 4: sys.exit(__doc__ or 'usage: ui_scope.py pos.json shots/ ui_design.json out.html [제목]')
    cfg = json.load(open(a[2]))
    open(a[3], 'w').write(build(json.load(open(a[0])), a[1], cfg, a[4] if len(a) > 4 else '기능 모양 고르기 — 범위별'))
    print('wrote', a[3])
