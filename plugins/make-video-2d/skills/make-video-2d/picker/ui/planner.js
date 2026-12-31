/* 기획서(planner) 화면 — 컴포넌트마다 그리는 함수 하나(Badge·Button·Option·Question·Group·Card·Proposal·…).
 * ★ 생김새는 planner.css 의 c-* 가 쥔다. 여기서는 클래스 이름만 붙이고 스타일 값을 적지 않는다.
 * ★ 상태: st.ans(답) · st.status(확인: null=가정값 · 'confirmed' · 'asked'=고침) · st.videos(모양 — 시리즈도 한 벌) · st.files(받는 폴더).
 */
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const TOKEN = new URLSearchParams(location.search).get('t') || '';
  const SERVE = location.protocol.startsWith('http') && !!TOKEN;
  const isMulti = (q) => q.type.startsWith('multi');
  const hasText = (q) => q.type === 'text' || q.type.endsWith('+text');

  const st = { ans: JSON.parse(JSON.stringify(D.answers)), status: {}, videos: [], cur: 0, files: [], epCur: {}, tpl: [] };
  for (const q of D.questions) st.status[q.id] = D.lookOnly ? 'confirmed' : null;   // --look-only: 기획 답은 채팅에서 이미 확인받았다
  // 번호표 — 1단계 «1-n»(세트의 동반 칸은 앞 칸 번호) · 2단계 «2-글자». 질문이 숨어도 번호는 그대로다(번호로 말할 수 있게)
  // 세트 목록 = 편 수(2026-10-19 사용자 지시 「1-6 편 수를 없애고 세트 목록에서 체크·해제·수정」) — 체크한 줄이 위에서부터 1편·2편…
  //   st.rows 가 정본이고 st.ans.topic·message·emphasis·episodes 는 syncRows() 가 그 «체크한 줄»로 다시 만든다(apply_plan 이 읽는 모양 그대로)
  st.rows = (D.sets ?? []).map((x) => ({ topic: x.topic, message: x.message, emphasis: x.emphasis ?? '', on: false }));
  { const T = [].concat(st.ans.topic ?? []), M = [].concat(st.ans.message ?? []), E = [].concat(st.ans.emphasis ?? []);
    T.forEach((t, i) => { if (!String(t ?? '').trim()) return; const hit = st.rows.find((r) => r.topic === t && r.message === M[i]);
      if (hit) { hit.on = true; if (String(E[i] ?? '').trim()) hit.emphasis = E[i]; } else st.rows.unshift({ topic: t, message: M[i] ?? '', emphasis: E[i] ?? '', on: true }); }); }
  st.curRow = Math.max(0, st.rows.findIndex((r) => r.on));
  const syncRows = () => { const on = st.rows.filter((r) => r.on); st.ans.episodes = Math.max(1, on.length);
    st.ans.topic = on.map((r) => r.topic); st.ans.message = on.map((r) => r.message); st.ans.emphasis = on.map((r) => r.emphasis); };
  if (D.sets?.length) syncRows();
  const NUM = {}; D.groups.flatMap((g) => D.questions.filter((q) => q.group === g.id && !q.pairOf)).forEach((q, i) => (NUM[q.id] = `1-${i + 1}`));
  for (const q of D.questions) if (q.pairOf) NUM[q.id] = NUM[q.pairOf];
  // 설명 글의 {{id}} 를 실제 번호로 — 글에 숫자를 박으면 질문 순서가 바뀔 때 틀어진다(2026-10-19 실측: 두 개가 틀렸다)
  const fillRefs = (t) => String(t ?? '').replace(/\{\{(\w+)\}\}/g, (_, id) => (NUM[id] ? `${NUM[id]} 「${((q) => q?.pairTitle ?? q?.q ?? '')(D.questions.find((q) => q.id === id))}」` : D.options[id] ? `2-${id} ${D.options[id].name}` : id));

  /* ── 컴포넌트 ─────────────────────────── */
  const Badge = (text, kind = '') => `<span class="c-badge${kind ? ' c-badge--' + kind : ''}">${esc(text)}</span>`;
  const Button = (text, kind, attrs = '') => `<button type="button" class="c-btn c-btn--${kind}" ${attrs}>${esc(text)}</button>`;
  // 선택지 이름을 «이름 + 보조 설명» 둘로 — 「…(불변규약 4)」의 괄호, 「A — B」의 뒤쪽이 보조 설명이다(값은 그대로)
  const split = (o) => { const m = o.match(/^(.+?)\s*\(([^()]+)\)$/) ?? o.match(/^(.+?)\s+—\s+(.+)$/); return m ? [m[1], m[2]] : [o, '']; };
  const Tags = (q, o) => [q.project?.includes(o) ? Badge('프로젝트', 'project') : '', q.recommend === o ? Badge('추천', 'rec') : ''].join('');
  // 선택지 한 행 — 표시(동그라미=하나 · 네모=여럿) · 이름/보조 설명 · 꼬리표. 기획서의 모든 선택지가 이 부품 하나다(2026-10-18 사용자 지시 「통일·깔끔」)
  const Option = (q, o, { on = false, kind = isMulti(q) ? 'multi' : 'single', attrs = '', tail = Tags(q, o) } = {}) => { const [main, sub] = split(o);
    return `<button type="button" class="c-opt c-opt--${kind}${on ? ' is-on' : ''}" ${kind === 'suggest' ? '' : `role="${kind === 'multi' ? 'checkbox' : 'radio'}" aria-checked="${on}"`} data-q="${q.id}" data-v="${esc(o)}" ${attrs}>
      <span class="c-opt__mark" aria-hidden="true"></span><span class="c-opt__text"><span class="c-opt__main">${esc(main)}</span>${sub ? `<span class="c-opt__sub">${esc(sub)}</span>` : ''}</span>
      <span class="c-opt__tail">${tail}</span></button>`; };
  const isOn = (q, o) => { const v = st.ans[q.id]; return Array.isArray(v) ? v.includes(o) : v === o; };
  // 판정은 한 곳 — 선택지가 길면 한 열, 짧으면 격자. 본문을 1200px 로 넓히며 24 → 40자(2026-10-19 — 26자 하나 때문에 목적 8개가 한 열로 길게 늘어섰다)
  const STACK_AT = 40;
  const Options = (q, list, mk) => `<div class="c-opts${list.some((o) => split(o)[0].length > STACK_AT) ? ' c-opts--stack' : ''}" role="${q.type === 'perEpisode' ? 'list' : isMulti(q) ? 'group' : 'radiogroup'}" aria-label="${esc(q.q)}">${list.map(mk).join('')}</div>`;
  // 질문은 한 줄로 접힌다 — 점(확인 상태) · 질문 · 지금 답. 누르면 그 줄만 펼쳐진다(2026-10-18 사용자 지시 「아직도 복잡하고 지저분하다」).
  // 번호 — 1단계는 «1-n»(질문 순서 · 세트의 동반 칸은 앞 칸 번호를 함께 쓴다) · 2단계는 «2-A»(항목 글자). 화면·요약표·막는 것·팝업이 같은 번호를 쓴다(2026-10-19 사용자 지시)
  const Num = (id) => (NUM[id] ? `<span class="c-num" data-mark="${id}">${NUM[id]}</span>` : '');
  // ⓘ — 머리 단추 안에 있으므로 단추가 아닌 «역할 단추»로 둔다(단추 안 단추 금지). 누르면 줄이 펼쳐지지 않고 팝업만 뜬다
  const HelpMark = (key, label) => `<span class="c-help" role="button" tabindex="0" data-help="${key}" aria-label="${esc(label)} — 영상에 어떻게 반영되나">ⓘ</span>`;
  // 한 칸 틀 «번호 | 질문 | 답 | 화살표» — 질문 줄(c-row)과 확인표 줄(c-line)이 같은 칸을 쓴다. 답은 개수와 상관없이 언제나 «답» 칸 한 곳(2026-10-19 사용자 「인스타·쇼츠는 왜 왼쪽 아래 2행인가」)
  const Row = (id, title, body) => `<article class="c-row" id="q-${id}">
      <button type="button" class="c-row__head" data-toggle="${id}" aria-expanded="false">
        <span class="c-row__num">${NUM[id] ? Num(id) : `<span class="c-row__mark" data-mark="${id}" aria-hidden="true"></span>`}</span>
        <span class="c-row__q">${esc(title)}${NUM[id] ? HelpMark('q:' + id, `${NUM[id]} ${title}`) : ''}</span>
        <span class="c-row__a" data-a="${id}"></span><span class="c-row__chev" aria-hidden="true"></span></button>
      <div class="c-row__body" hidden>${body}</div></article>`;
  const Line = (num, title, lines) => `<div class="c-line"><span class="c-row__num">${num ? `<span class="c-num">${esc(num)}</span>` : ''}</span><span class="c-row__q">${esc(title)}</span>
      <span class="c-row__a c-row__a--full">${[].concat(lines).map((t) => `<span class="c-row__line">${esc(t)}</span>`).join('')}</span><span></span></div>`;
  const LineHead = (title) => `<div class="c-line c-line--head">${esc(title)}</div>`;
  const TextInput = (q) => { const key = q.type === 'text' ? q.id : q.id + '_text', val = esc(st.ans[key] ?? ''), ph = esc(q.hint ?? '직접 적기');
    return q.type === 'text' || q.textarea ? `<textarea class="c-field" rows="${q.textarea ? 4 : 2}" data-text="${key}" data-q="${q.id}" placeholder="${ph}">${val}</textarea>`
      : `<input class="c-field" data-text="${key}" data-q="${q.id}" placeholder="${ph}" value="${val}">`; };
  const Stepper = (q) => { const v = +st.ans[q.id] || q.min || 1;
    return `<div class="c-stepper" data-q="${q.id}">${Button('−', 'secondary', `data-step="-1" aria-label="한 편 줄이기"`)}<output class="c-stepper__n">${v}편</output>${Button('+', 'secondary', `data-step="1" aria-label="한 편 늘리기"`)}</div>`; };
  // 편마다 칸 — 편 수만큼 입력 행. 아래 제안을 누르면 «지금 고른 편» 칸에 들어간다(2026-10-18 사용자 지시 「4편이면 4행」)
  const perEp = (q) => { const v = [].concat(st.ans[q.id] ?? []); return Array.from({ length: nEpisodes() }, (_, i) => String(v[i] ?? '')); };
  // 입력 행과 제안을 따로 그린다 — 글을 칠 때는 제안만 다시 그린다(입력 행을 다시 그리면 다음 칸으로 옮길 때 친 글이 사라졌다 · 2026-10-18 실측)
  // 세트 질문(주제 · 한 문장 · 강점) — 한 줄에 편마다 세 칸, 제안 하나 = 한 세트(2026-10-19 사용자 지시 「따로 뗄 수 없다 · 하나의 세트」 · 「강점도 주제와 통합」)
  //   동반 칸 중 required 인 것(한 문장)은 비면 그 편이 덜 찬 것이고, 아닌 것(강점)은 비어도 된다(«주제만»)
  const partners = (q) => [].concat(q.pairWith ?? []).map((id) => D.questions.find((x) => x.id === id)).filter(Boolean);
  const rowDone = (q, i) => !!perEp(q)[i].trim() && partners(q).every((m) => !m.required || !!perEp(m)[i].trim());
  const nSets = (q) => Math.min(D.sets.length, nEpisodes() + (q.setsExtra ?? 0));
  const epField = (q, i, t) => `<input class="c-field" data-ep="${i}" data-q="${q.id}" placeholder="${esc(q.hint ?? '직접 적기')}" aria-label="${i + 1}편 ${esc(q.q)}" value="${esc(t)}">`;
  const epInputs = (q) => { const v = perEp(q), cur = st.epCur[q.id] ?? 0, ms = partners(q);
    const head = ms.length ? `<div class="c-ep c-ep--head" aria-hidden="true"><span class="c-ep__n"></span><span class="c-ep__pair">${[q, ...ms].map((x) => `<span class="c-row__label">${esc(x.q)}</span>`).join('')}</span></div>` : '';
    return `<div class="c-eps${v.length === 1 ? ' c-eps--one' : ''}">${head}${v.map((t, i) => `<label class="c-ep${i === cur ? ' is-cur' : ''}"><span class="c-ep__n">${i + 1}편</span>
        ${ms.length ? `<span class="c-ep__pair">${epField(q, i, t)}${ms.map((m) => epField(m, i, perEp(m)[i])).join('')}</span>` : epField(q, i, t)}</label>`).join('')}</div>`; };
  const SetOption = (q, s, k, tail) => `<button type="button" class="c-opt c-opt--suggest${tail ? ' is-on' : ''}" data-set="${k}">
      <span class="c-opt__mark" aria-hidden="true"></span><span class="c-opt__text"><span class="c-opt__main">${esc(s.topic)}</span><span class="c-opt__sub">${esc(s.message)}</span>${s.emphasis ? `<span class="c-opt__sub">강점 · ${esc(s.emphasis)}</span>` : ''}</span>
      <span class="c-opt__tail">${tail}${D.isProject ? Badge('프로젝트', 'project') : ''}</span></button>`;
  // 세트 목록 — 줄마다 «체크 · 편 · 주제 · 한 문장 · 강점». 체크 = 이 세트를 만든다(체크 수 = 편 수). 칸은 그 자리에서 고친다
  const SetList = (q) => { const ms = partners(q), cols = [q, ...ms]; let ep = 0;
    return `<div class="c-sets" role="list" aria-label="${esc(q.pairTitle ?? q.q)}">
      <div class="c-set c-set--head" aria-hidden="true"><span></span><span></span>${cols.map((x) => `<span class="c-row__label">${esc(x.q)}</span>`).join('')}</div>
      ${st.rows.map((r, k) => { const n = r.on ? ++ep : 0;
        return `<div class="c-set${r.on ? ' is-on' : ''}${k === st.curRow ? ' is-cur' : ''}" role="listitem" data-row="${k}">
          <button type="button" class="c-check${r.on ? ' is-on' : ''}" role="checkbox" aria-checked="${r.on}" data-pick="${k}" aria-label="이 세트 만들기"><span class="c-check__mark" aria-hidden="true"></span></button>
          <span class="c-set__n">${n ? `${n}편` : ''}</span>
          ${cols.map((x) => `<input class="c-field" data-row="${k}" data-f="${x.id}" placeholder="${esc(x.hint ?? '직접 적기')}" aria-label="${esc(x.q)}" value="${esc(r[x.id] ?? '')}">`).join('')}</div>`; }).join('')}
    </div><div class="c-sets__add">${Button('＋ 세트 직접 추가', 'secondary', 'data-addset')}</div>`; };
  const setVals = (q, s) => [[q.id, s.topic], ...partners(q).map((m) => [m.id, s[m.id] ?? ''])];
  const epSuggest = (q) => { const v = perEp(q), cur = st.epCur[q.id] ?? 0, n = v.length;
    if (partners(q).length) { const list = D.sets.slice(0, nSets(q)); if (!list.length) return '';
      const k = 1 + partners(q).length;
      return `<p class="c-row__label">세트 제안 ${list.length}개(편 수 + ${q.setsExtra ?? 0})${n > 1 ? ` — 누르면 ${cur + 1}편의 ${k}칸에 함께 들어갑니다` : ` — 누르면 ${k}칸에 함께 들어갑니다`}</p>`
        + `<div class="c-opts c-opts--stack" role="list" aria-label="${esc(q.pairTitle ?? q.q)}">${list.map((s, j) => { const used = v.flatMap((t, i) => (t === s.topic && perEp(partners(q)[0])[i] === s.message ? [`${i + 1}편`] : []));
          return SetOption(q, s, j, used.length && n > 1 ? Badge(used.join('·'), 'ep') : used.length ? ' ' : ''); }).join('')}</div>`; }
    if (!q.options.length) return '';
    return `<p class="c-row__label">제안${n > 1 ? ` — 누르면 ${cur + 1}편 칸에 들어갑니다` : ''}</p>` + Options(q, q.options, (o) => {
      const used = v.flatMap((t, i) => (t === o ? [`${i + 1}편`] : []));
      return Option(q, o, { kind: 'suggest', on: !!used.length, tail: (used.length && n > 1 ? Badge(used.join('·'), 'ep') : '') + Tags(q, o) }); }); };
  const epBody = (q) => `${epInputs(q)}<div data-sugg="${q.id}">${epSuggest(q)}</div>`;
  // 펼친 질문의 위아래 — 위는 «고르는 법» 한 줄, 아래는 «확인하고 다음»(2026-10-18 사용자 지시 「선택하는 방법을 직관적으로」)
  const howTo = (q) => q.type === 'number' ? '− · + 로 편 수를 정하세요' : q.type === 'perEpisode' && partners(q).length ? `만들 세트를 체크하세요 — 체크한 수가 편 수입니다(지금 ${st.rows.filter((r) => r.on).length}편) · 칸을 눌러 글을 고칠 수 있어요` : q.type === 'perEpisode' ? (nEpisodes() > 1 ? '편마다 직접 적거나, 아래 제안을 누르세요' : '직접 적거나, 아래 제안을 누르세요')
    : q.type === 'text' ? '' : isMulti(q) ? '여러 개 고를 수 있어요' + (hasText(q) ? ' · 맨 아래에 직접 적어도 돼요' : '') : hasText(q) ? '맨 아래에 직접 적어도 돼요' : '';
  const Ask = (q, body) => Row(q.id, q.pairTitle ?? q.q,`<p class="c-row__how" data-how="${q.id}">${esc(howTo(q))}</p>${body}<div class="c-row__foot">${Button('확인하고 다음', 'next', `data-next="${q.id}"`)}</div>`);
  // 숫자 질문(편 수)은 펼치지 않는다 — 답 칸에 바로 «− n편 + · 확인»(2026-10-19 사용자 「접힘 풀림 필요 없이 바로」). 머리 단추 안에 단추를 둘 수 없어 고정 줄(c-row--inline)로 둔다 · 칸 틀은 같다
  const InlineRow = (q) => `<article class="c-row c-row--inline" id="q-${q.id}"><div class="c-row__head c-row__head--static">
      <span class="c-row__num">${Num(q.id)}</span><span class="c-row__q">${esc(q.q)}${HelpMark('q:' + q.id, `${NUM[q.id]} ${q.q}`)}</span>
      <span class="c-row__ctl">${Stepper(q)}${Button('확인', 'next', `data-next="${q.id}"`)}</span><span></span></div></article>`;
  const Question = (q) => (q.type === 'number' ? InlineRow(q) : Ask(q, Question0(q)));
  const Where = () => '';   // 「영상에 — …」 줄은 제목 옆 ⓘ 팝업으로 옮겼다(2026-10-19 사용자 「너무 복잡해 보인다」)
  const Question0 = (q) => q.type === 'number' ? Stepper(q) + Where(q)
    : q.type === 'perEpisode' && partners(q).length ? `<div data-setbox="${q.id}">${SetList(q)}</div>`   // 강점 칩은 없앴다 — 목록의 줄마다 강점이 이미 제안돼 있고 그 자리에서 고친다(2026-10-19 사용자 지시)
    : q.type === 'perEpisode' ? `<div data-epbox="${q.id}">${epBody(q)}</div>${Where(q)}`
    : (
      (q.options.length ? Options(q, q.options, (o) => Option(q, o, { on: isOn(q, o) })) : '')
      + (hasText(q) ? TextInput(q) : '') + (q.followsA ? `<p class="c-row__note" data-needs></p>` : '')
      + Where(q));
  const Drop = () => !D.inbox ? '' : Row('inbox', '내 로고·사진·영상 넣기', SERVE
    ? `<div class="c-drop" id="drop">
        <div class="c-drop__row"><label class="c-btn c-btn--secondary">파일 고르기<input type="file" id="pick" multiple accept="image/*,video/*,audio/*" hidden></label>
          <input class="c-field c-drop__grow" id="pathin" placeholder="파일 경로 붙여 넣기">${Button('가져오기', 'secondary', 'id="pathgo"')}</div>
        <p class="c-row__note">⌘V 로 캡처를 붙여 넣거나 여기로 끌어다 놓아도 됩니다</p>
        <div class="c-files" id="files"></div></div><p class="c-row__note">${esc(D.inbox)}</p>`
    : `<p class="c-row__note">이 폴더에 넣어 주세요 — ${esc(D.inbox)}</p>`);
  const Group = (g) => `<section class="c-group" id="g-${g.id}">
      <header class="c-group__head"><h2 class="c-group__title">${esc(g.title)}</h2>${Button('모두 맞아요', 'all', `data-all="${g.id}"`)}</header>
      <div class="c-group__body">${D.questions.filter((q) => q.group === g.id && !q.pairOf).map(Question).join('')}${g.id === 'look' && !D.lookOnly ? Drop() : ''}</div></section>`;
  // 카드 — 그림이 곧 카드. 글은 그림 아래 한 줄(번호 · 이름 · 추천/과금 표시)뿐, 설명은 마우스를 올리면(title) · ⓘ 팝업(2026-10-19 「촌스럽고 형식적」)
  // 사용자 자료가 있으면 카드 그림을 서버가 그 자료로 굽는다(/opt · 처음 볼 때 한 장씩) — 실패하면 기본 견본(PICS)으로
  let optCode = null;
  const optSrc = (key) => (SERVE && D.userPreview && optCode ? `/opt?key=${key}&code=${encodeURIComponent(optCode)}&t=${TOKEN}` : null);
  window.__PICS = PICS;
  const Card = (sec, o) => { const tip = [o.desc, o.needs?.length ? `필요: ${o.needs.join(', ')}` : '', o.paid ? `과금 ${o.paid}` : ''].filter(Boolean).join('\n');
    return `<button type="button" class="c-card" data-sec="${sec}" data-key="${o.key}"${o.off ? ' disabled' : ''} title="${esc(tip)}" aria-label="${o.key} ${esc(o.label)}">
      <span class="c-card__pic">${optSrc(o.key) ? `<img src="${optSrc(o.key)}" data-opt="${o.key}" alt="" loading="lazy" onerror="if(this.dataset.fb!=='1'){this.dataset.fb='1';this.src=window.__PICS[this.dataset.opt]||''}">` : PICS[o.key] ? `<img src="${PICS[o.key]}" alt="" loading="lazy">` : ''}</span>
      <span class="c-card__cap"><span class="c-card__key">${o.key}</span><span class="c-card__name">${esc(o.label)}</span>${D.rec?.[sec] === o.key ? Badge('추천', 'rec') : ''}${o.paid ? Badge('과금', 'paid') : ''}${o.off ? Badge('불가') : ''}</span></button>`; };
  // 항목 하나 = 가로 한 줄(2026-10-19 사용자 「각 단계를 1행에」) — 머리는 1단계 줄과 같은 칸 틀(번호 · 이름 · 답 · 좌우 단추), 몸은 옆으로 미는 카드 띠
  const Strip = (sec) => { const d = D.options[sec]; const kind = 'AJK'.includes(sec) ? ' c-strip--wide' : 'EHI'.includes(sec) ? ' c-strip--text' : '';   // A 형식도 세 장 띠(2026-10-19)
    return `<section class="c-row c-row--strip" id="sec-${sec}">
      <div class="c-row__head c-row__head--static"><span class="c-row__num"><span class="c-num">2-${sec}</span></span>
        <span class="c-row__q">${esc(d.name)}<span class="c-row__pick" data-sec-a="${sec}"></span>${HelpMark('s:' + sec, `2-${sec} ${d.name}`)}</span>
        <span class="c-strip__nav">${Button('‹', 'secondary', `data-strip="${sec}" data-dir="-1" aria-label="${esc(d.name)} 앞으로"`)}${Button('›', 'secondary', `data-strip="${sec}" data-dir="1" aria-label="${esc(d.name)} 뒤로"`)}</span></div>
      <div class="c-strip${kind}" data-strip-box="${sec}" tabindex="0" aria-label="${esc(d.name)} 선택지 ${d.items.length}개">${d.items.map((o) => Card(sec, o)).join('')}</div></section>`; };
  // 묶음 — 1단계의 묶음(c-group)과 같은 부품. 어느 항목이 어느 묶음인지 options.json 의 _groups 가 정한다
  const LookGroup = (g) => `<section class="c-group c-group--look" id="lg-${g.id}"><header class="c-group__head"><h2 class="c-group__title">${esc(g.title)}</h2><p class="c-group__desc">${esc(g.desc ?? '')}</p></header>
      <div class="c-group__body">${g.secs.filter((s) => D.show.includes(s)).map(Strip).join('')}</div></section>`;
  const Proposal = (p, i) => `<article class="c-proposal" data-prop="${i}">
      <div class="c-proposal__shot">${p.shot ? `<img src="${p.shot}" alt="">` : ''}<span class="c-proposal__tag">${p.template ? `템플릿 ${esc(p.template)}` : `제안 ${i + 1}`}</span>${p.needsClip ? '<span class="c-proposal__tag c-proposal__tag--note" title="실사 영상이 있어야 제 힘이 난다 — 없으면 사진으로 대신한다">실사 영상 필요</span>' : ''}</div>
      <div class="c-proposal__body"><h3 class="c-proposal__title">${esc(p.name.replace(/^제안 \d+\s*[—-]\s*/, ''))}</h3><p class="c-proposal__why" title="${esc(p.why)}">${esc(p.why)}</p>${p.flow ? `<ol class="c-proposal__flow">${p.flow.map((x) => `<li>${esc(x)}</li>`).join('')}</ol>` : ''}
        <div class="c-proposal__foot">${Button('이 제안으로 확정', 'next', `data-use="${i}"`)}${p.refs?.length ? `<details class="c-proposal__refs"><summary>근거 ${p.refs.length}건</summary>${p.refs.map((r) => `<p><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a> ${esc(r.date)}<br>${esc(r.pattern)}</p>`).join('')}</details>` : ''}</div></div></article>`;

  /* ── 모양 코드 ───────────────────────────── */
  const decode = (c) => { const o = { A: 'A1', C: 'C1' }; for (const m of c.match(/[A-L]\d+/g) ?? []) o[m[0]] = m; return { ...(D.defaults[o.C] ?? {}), ...o }; };   // C 분위기 → 나머지 기본값(2026-10-19 글자 재배열)
  const base = D.rec ? { ...D.rec } : decode('A1-B1');
  const code = (v) => D.order.filter((k) => v[k] && !(k === 'I' && v.H === 'H4')).map((k) => v[k]).join('-');
  const label = (s, k) => D.options[s]?.items.find((o) => o.key === k)?.label ?? '';
  // 만드는 방식 → 편 수(2026-10-18 사용자 지시) — 시리즈물 = 같은 틀(모양 한 벌) · 주제만 다르게 / 다른 형식 = 편마다 모양을 따로
  const isSeries = () => String(st.ans.mode ?? '').startsWith('시리즈');
  const nEpisodes = () => Math.max(1, +st.ans.episodes || 1);
  const nVideos = () => (isSeries() ? 1 : nEpisodes());
  const syncVideos = () => { const n = nVideos(); while (st.videos.length < n) { const p = D.proposals[st.videos.length]; st.videos.push(p ? decode(p.code) : { ...base }); } st.videos.length = n; if (st.cur >= n) st.cur = 0; };

  /* ── 조건·상태 ───────────────────────────── */
  const applies = (q) => { if (q.projectOnly && !D.isProject) return false;
    for (const [k, c] of Object.entries(q.if ?? {})) { const v = [].concat(st.ans[k] ?? []);
      if (typeof c === 'string' && c.startsWith('!')) { if (v.length && v.every((x) => x === c.slice(1))) return false; }
      else if (![].concat(c).some((x) => v.includes(x))) return false; }
    return true; };
  const empty = (q) => { if (q.type === 'perEpisode') return !perEp(q).some((t, i) => rowDone(q, i)); const v = st.ans[q.id]; return (v == null || v === '' || (Array.isArray(v) && !v.length)) && !st.ans[q.id + '_text']; };
  // 답 = 줄 목록 하나 — 접힌 줄은 « · »로 이어 한 줄(넘치면 말줄임), 확인표는 한 줄씩. 두 곳이 같은 함수를 쓴다
  const answerLines = (q) => { if (q.type === 'number') return [`${nEpisodes()}편`];
    if (q.type === 'perEpisode') { const ms = partners(q);
      return perEp(q).map((t, i) => [nEpisodes() > 1 ? `${i + 1}편` : '', t.trim() || '—', ...ms.map((m) => { const x = perEp(m)[i].trim(); return m.id === 'message' ? `「${x || '—'}」` : x ? `강점 ${x}` : ''; })].filter(Boolean).join(' ')); }
    return [...[].concat(st.ans[q.id] ?? []), st.ans[q.id + '_text']].map((x) => String(x ?? '').trim()).filter(Boolean); };
  // 복사를 막는 것 — 질문마다 «왜»를 한 마디로(2026-10-18 사용자 지시 「활성화되지 않는 원인을 화면에」)
  // 짝의 뒤쪽(한 문장)은 앞쪽(주제) 줄이 함께 막는다 — 따로 세면 같은 빈칸이 두 번 뜬다
  const blockers = () => D.questions.filter((q) => q.required && applies(q) && !q.pairOf).flatMap((q) => {
    if (empty(q)) return [{ q, why: '답이 필요' }];
    if (q.type === 'perEpisode') { const miss = perEp(q).flatMap((t, i) => (rowDone(q, i) ? [] : [i + 1])); if (miss.length) return [{ q, why: `${miss.join('·')}편이 비어 있음` }]; }
    return st.status[q.id] ? [] : [{ q, why: '확인 전' }]; });
  const Blocker = (b) => `<button type="button" class="c-block" data-jump="${b.q.id}"><span class="c-block__q">${NUM[b.q.id] ? NUM[b.q.id] + ' ' : ''}${esc(b.q.pairTitle ?? b.q.q)}</span><span class="c-block__why">${esc(b.why)}</span></button>`;
  const jump = (id) => { go(1); const row = $('#q-' + id); if (!row) return; if (!row.classList.contains('is-open')) $('.c-row__head', row).click(); row.scrollIntoView({ block: 'center' }); ($$('[data-ep]', row).find((x) => !x.value.trim()) ?? $('input, textarea, .c-opt', row))?.focus({ preventScroll: true }); };
  function paintStatus() {
    let need = 0, req = 0;
    for (const q of D.questions) for (const m of partners(q)) st.status[m.id] = st.status[q.id];   // 세트는 함께 확인된다
    for (const q of D.questions) {
      const el = $('#q-' + q.id), ap = applies(q); el?.classList.toggle('is-hidden', !ap); if (!ap) continue;
      const filled = q.type === 'perEpisode' ? perEp(q).filter((t, i) => rowDone(q, i)).length : 0;
      const ok = !!st.status[q.id] && !(q.required && empty(q)) && !(q.type === 'perEpisode' && filled < nEpisodes());
      if (q.required) { req++; if (!ok) need++; }
      const mark = $(`[data-mark="${q.id}"]`);
      mark?.classList.toggle('is-need', q.required && !ok); mark?.classList.toggle('is-ok', ok);
      const state = $(`[data-state="${q.id}"]`); if (state) state.textContent = ok ? '' : !q.required ? '선택' : empty(q) || (q.type === 'perEpisode' && filled < nEpisodes()) ? '답이 필요' : '확인 필요';
      state?.classList.toggle('is-need', q.required && !ok);
      // 단추 이름은 «확인하고 다음» 하나 — 상태에 따라 «다음 질문»으로 바뀌던 것을 없앴다(하는 일이 같은데 이름이 둘이라 헷갈렸다 · 2026-10-19 사용자 지시)
      $(`[data-how="${q.id}"]`) && ($(`[data-how="${q.id}"]`).textContent = howTo(q));
      // 첫째로 고른 것 = 주 목적(primaryFirst) — 끝화면을 정하는 쪽이라 화면에 «주» 표시를 붙인다(2026-10-19 · verify ⑨ 「주 목적 ↔ 끝화면」)
      if (q.primaryFirst) { const first = [].concat(st.ans[q.id] ?? [])[0];
        $$(`.c-opt[data-q="${q.id}"]`).forEach((x) => { x.querySelector('[data-main]')?.remove(); if (x.dataset.v === first) $('.c-opt__tail', x).insertAdjacentHTML('afterbegin', `<span class="c-badge c-badge--main" data-main>주 목적</span>`); }); }
      const a = $(`[data-a="${q.id}"]`); if (a) { const L = answerLines(q); a.textContent = L.length ? L.join(' · ') : q.required ? '답이 필요' : '—'; a.title = L.join('\n'); }
    }
    for (const g of D.groups) $(`[data-all="${g.id}"]`)?.classList.toggle('is-hidden', D.questions.every((q) => q.group !== g.id || !applies(q) || st.status[q.id]));
    return { need, req };
  }
  const shown = (q) => answerLines(q).join(' · ') || '—';

  function paint() {
    syncVideos();
    const { need, req } = paintStatus();
    const v = st.videos[st.cur];
    $$('[data-tab]').forEach((b) => b.classList.toggle('is-on', +b.dataset.tab === st.cur));
    $$('[data-use]').forEach((b) => (b.textContent = st.videos.length > 1 ? `이 제안으로 ${st.cur + 1}편 확정` : '이 제안으로 확정'));   // 단추 글(2026-10-19 사용자 지시)
    $$('.c-card').forEach((c) => c.classList.toggle('is-on', v[c.dataset.sec] === c.dataset.key));
    // 머리의 답 칸 = 지금 고른 것(1단계 줄의 답 칸과 같은 자리) · 고른 카드가 띠 밖이면 보이게 민다
    for (const sec of D.show) { const a = $(`[data-sec-a="${sec}"]`); if (a) a.textContent = `${v[sec] ?? ''} ${label(sec, v[sec])}`.trim();
      const box = $(`[data-strip-box="${sec}"]`), on = box?.querySelector('.c-card.is-on'); if (!box || !on) continue;
      const l = on.offsetLeft - box.offsetLeft, r = l + on.offsetWidth; if (l < box.scrollLeft || r > box.scrollLeft + box.clientWidth) box.scrollTo({ left: Math.max(0, l - box.clientWidth / 2 + on.offsetWidth / 2) }); }
    $$('[data-prop]').forEach((p) => p.classList.toggle('is-on', code(decode(D.proposals[+p.dataset.prop].code)) === code(v)));
    $('#sec-I')?.classList.toggle('is-off', v.H === 'H4');
    $$('[data-needs]').forEach((el) => { const need = [...new Set(st.videos.flatMap((x) => D.needsA[x.A] ?? []))]; el.innerHTML = need.length ? `<b>고른 형식이 요구하는 자료:</b> ${need.map(esc).join(', ')}` : ''; });
    // 「지금 고른 모양」 패널은 없앴다(2026-10-19) — 고른 상태는 띠의 카드 테두리 + 줄 머리의 답 칸
    // 확인표 — 1단계와 같은 칸 틀(c-line). 답은 한 줄씩 다 보인다
    $('#summary').innerHTML = D.groups.map((g) => LineHead(g.title) + D.questions.filter((q) => q.group === g.id && applies(q) && !q.pairOf).map((q) => Line(NUM[q.id], q.pairTitle ?? q.q, answerLines(q).length ? answerLines(q) : ['—'])).join('')).join('')
      + (st.files.length ? LineHead('받는 폴더의 파일') + st.files.map((f) => Line('', f.role || '역할 미정', f.name)).join('') : '')
      + LineHead(`모양${isSeries() ? ` — 시리즈 ${nEpisodes()}편이 함께 쓴다` : ''}`) + st.videos.map((x, i) => Line('2', `${st.videos.length > 1 ? i + 1 + '편 ' : ''}모양 코드`, [code(x), D.show.filter((k) => !(k === 'I' && x.H === 'H4')).map((k) => label(k, x[k])).join(', ')])).join('');
    const bl = blockers(); $('#copy').disabled = bl.length > 0;
    // 아래 막대 — 막는 것 두 개까지 이름과 까닭을, 나머지는 개수로. 3단계에는 전부
    msg(bl.length ? `<span class="c-bar__lead">복사하려면 ${bl.length}가지가 남았습니다</span>${bl.slice(0, 2).map(Blocker).join('')}<button type="button" class="c-btn c-btn--quiet" data-go="3">남은 것 모두 보기</button>` : '모두 확인했습니다 — 복사할 수 있습니다');
    $('#blockers').innerHTML = bl.length ? `<p class="c-blocks__title">복사하려면 남은 것 ${bl.length}가지 — 누르면 그 질문으로 갑니다</p>${bl.map(Blocker).join('')}` : '';
  }
  const msg = (h) => { $('#msg').innerHTML = h; };

  /* ── 받는 폴더(서버) ─────────────────────── */
  const ROLES = ['사진', '로고', '영상', '음악', '쓰지 않음'];
  async function api(path, opt = {}) { const r = await fetch(path + (path.includes('?') ? '&' : '?') + 't=' + TOKEN, opt); if (!r.ok) throw new Error(await r.text()); return r.headers.get('content-type')?.includes('json') ? r.json() : r.text(); }
  async function refreshFiles() {
    if (!SERVE || !$('#files')) return;
    const list = await api('/files'); st.files = list;
    $('#files').innerHTML = list.map((f) => `<figure class="c-file">${f.type === 'image' ? `<img class="c-file__thumb" src="/inbox/${encodeURIComponent(f.name)}?t=${TOKEN}" alt="">` : `<div class="c-file__thumb">${f.type === 'video' ? '🎬' : f.type === 'audio' ? '🎵' : '📄'}</div>`}
      <figcaption class="c-file__name" title="${esc(f.name)}">${esc(f.name)}</figcaption><select class="c-field" data-role="${esc(f.name)}">${ROLES.map((r) => `<option${f.role === r ? ' selected' : ''}>${r}</option>`).join('')}</select></figure>`).join('') || '';
    $$('[data-role]').forEach((s) => (s.onchange = async () => { await api('/role', { method: 'POST', body: JSON.stringify({ name: s.dataset.role, role: s.value }) }); refreshFiles(); }));
    // 넣은 파일의 역할에 맞춰 기획 답을 바꾼다 — 로고를 넣었는데 «프로젝트 로고»로 남아 있으면 내 로고가 안 쓰인다
    const setAns = (id, prefix) => { const q = D.questions.find((x) => x.id === id); const opt = q?.options.find((o) => o.startsWith(prefix)); if (!opt) return;
      if (isMulti(q)) { const cur = [].concat(st.ans[id] ?? []); if (!cur.includes(opt)) { st.ans[id] = [...cur.filter((x) => !/사진 없이/.test(x)), opt]; st.status[id] = 'asked'; } }
      else if (st.ans[id] !== opt) { st.ans[id] = opt; st.status[id] = 'asked'; }
      $$(`.c-opt[data-q="${id}"]`).forEach((x) => { const on = [].concat(st.ans[id]).includes(x.dataset.v); x.classList.toggle('is-on', on); x.setAttribute('aria-checked', on); }); };
    if (list.some((f) => f.role === '로고')) setAns('logoSource', '내 로고');
    if (list.some((f) => f.role === '사진' || f.role === '영상')) setAns('photoSource', '내 사진');
    if (list.some((f) => f.role === '음악')) setAns('music', '내 음악');
    const a = $('[data-a="inbox"]'); if (a) a.textContent = list.length ? `파일 ${list.length}개` : '';
    paint();
  }
  async function upload(file, name) { msg(`저장 중 — ${esc(name || file.name)}`); await api('/upload?name=' + encodeURIComponent(name || file.name), { method: 'POST', body: file }); await refreshFiles(); msg(`<strong>저장했습니다</strong> — ${esc(name || file.name)}`); }
  async function copyText(t) { try { await navigator.clipboard.writeText(t); } catch { const a = document.createElement('textarea'); a.value = t; document.body.append(a); a.select(); document.execCommand('copy'); a.remove(); } }

  /* ── 그리기·잇기 ─────────────────────────── */
  function go(n) { $$('.l-page').forEach((p, i) => p.classList.toggle('is-on', i === n - 1)); $$('#steps .c-steps__btn').forEach((b, i) => b.classList.toggle('is-on', i === n - 1)); scrollTo({ top: 0 }); }
  function renderPlan() {
    $('#groups').innerHTML = D.groups.map(Group).join('');
    $$('.c-opt:not(.c-opt--suggest)').forEach((c) => (c.onclick = () => {
      const q = D.questions.find((x) => x.id === c.dataset.q); let v = st.ans[q.id];
      if (isMulti(q)) { v = [].concat(v ?? []); const i = v.indexOf(c.dataset.v); i < 0 ? v.push(c.dataset.v) : v.splice(i, 1); } else v = c.dataset.v;
      st.ans[q.id] = v; st.status[q.id] = 'asked';
      if (q.id === 'mode') { syncVideos(); renderLook(); }
      $$(`.c-opt[data-q="${q.id}"]`).forEach((x) => { const on = [].concat(v).includes(x.dataset.v); x.classList.toggle('is-on', on); x.setAttribute('aria-checked', on); });
      paint();
    }));
    $$('[data-toggle]').forEach((h) => (h.onclick = (e) => { if (e.target.closest('[data-help]')) return; const row = h.closest('.c-row'), open = !row.classList.contains('is-open');
      row.classList.toggle('is-open', open); $('.c-row__body', row).hidden = !open; h.setAttribute('aria-expanded', String(open)); }));
    $$('[data-text]').forEach((t) => (t.oninput = () => { st.ans[t.dataset.text] = t.value; st.status[t.dataset.q] = 'asked'; paint(); }));
    // 세트 목록 잇기 — 체크·추가는 목록을 다시 그리고(편 번호가 바뀐다), 글 고치기는 다시 그리지 않는다(입력 중 글이 사라지지 않게)
    const bindSets = () => { for (const q of D.questions.filter((x) => x.type === 'perEpisode' && partners(x).length)) { const box = $(`[data-setbox="${q.id}"]`); if (!box) continue;
      const redraw = () => { box.innerHTML = SetList(q); bind(); };
      const bind = () => {
        $$('[data-pick]', box).forEach((b) => (b.onclick = () => { const r = st.rows[+b.dataset.pick];
          if (!r.on && st.rows.filter((x) => x.on).length >= (q.maxSets ?? 10)) { msg(`<strong>${q.maxSets ?? 10}편까지</strong> 만들 수 있습니다 — 다른 세트를 먼저 해제하세요`); return; }
          r.on = !r.on; st.curRow = +b.dataset.pick; syncRows(); st.status[q.id] = 'asked'; redraw(); syncVideos(); renderLook(); paint(); }));
        $$('input[data-f]', box).forEach((t) => { t.onfocus = () => { st.curRow = +t.dataset.row; $$('.c-set', box).forEach((x) => x.classList.toggle('is-cur', x.dataset.row === t.dataset.row)); };
          t.oninput = () => { st.rows[+t.dataset.row][t.dataset.f] = t.value; syncRows(); st.status[q.id] = 'asked'; paint(); }; });
        const add = $('[data-addset]', box.parentElement); if (add) add.onclick = () => { if (st.rows.filter((x) => x.on).length >= (q.maxSets ?? 10)) { msg(`<strong>${q.maxSets ?? 10}편까지</strong> 만들 수 있습니다 — 다른 세트를 먼저 해제하세요`); return; } st.rows.push({ topic: '', message: '', emphasis: '', on: true }); st.curRow = st.rows.length - 1; syncRows(); st.status[q.id] = 'asked'; redraw(); syncVideos(); renderLook(); paint(); $(`[data-row="${st.curRow}"][data-f="${q.id}"]`, box)?.focus(); };
      };
      bind(); } };
    const renderLists = () => { for (const q of D.questions.filter((x) => x.type === 'perEpisode' && !x.pairOf)) { const box = $(`[data-epbox="${q.id}"]`); if (!box) continue;
      if ((st.epCur[q.id] ?? 0) >= nEpisodes()) st.epCur[q.id] = 0;
      box.innerHTML = epBody(q);
      const set = (id, i, val) => { const arr = perEp(D.questions.find((x) => x.id === id)); arr[i] = val; st.ans[id] = arr; st.status[q.id] = 'asked'; };
      const field = (id, i) => $(`[data-ep="${i}"][data-q="${id}"]`, box);
      const pick = (i) => { st.epCur[q.id] = i; $$('.c-ep:not(.c-ep--head)', box).forEach((l, k) => l.classList.toggle('is-cur', k === i)); sugg(); };
      // 제안을 누르면 지금 편 칸(세트면 세 칸 함께)을 채우고 다음 빈 편으로 간다
      const fill = (i, vals) => { for (const [id, val] of vals) { set(id, i, val); field(id, i).value = val; }
        const next = perEp(q).findIndex((t, k) => k > i && !rowDone(q, k)); pick(next >= 0 ? next : i); if (next >= 0) field(q.id, next).focus(); paint(); };
      const sugg = () => { const el = $(`[data-sugg="${q.id}"]`, box); el.innerHTML = epSuggest(q);
        $$('.c-opt--suggest', el).forEach((b) => (b.onclick = () => { const i = st.epCur[q.id] ?? 0;
          if (partners(q).length) fill(i, setVals(q, D.sets[+b.dataset.set])); else fill(i, [[q.id, b.dataset.v]]); })); };
      $$('[data-ep]', box).forEach((t) => { t.onfocus = () => pick(+t.dataset.ep); t.oninput = () => { set(t.dataset.q, +t.dataset.ep, t.value); sugg(); paint(); }; });
      sugg(); } };
    $$('.c-stepper').forEach((box) => $$('[data-step]', box).forEach((b) => (b.onclick = () => { const q = D.questions.find((x) => x.id === box.dataset.q);
      st.ans[q.id] = Math.min(q.max ?? 10, Math.max(q.min ?? 1, nEpisodes() + +b.dataset.step)); st.status[q.id] = 'asked';
      $('.c-stepper__n', box).textContent = `${st.ans[q.id]}편`; renderLists(); syncVideos(); renderLook(); paint(); })));
    renderLists(); bindSets();
    const openRow = (row, on) => { if (!$('.c-row__body', row)) return; row.classList.toggle('is-open', on); $('.c-row__body', row).hidden = !on; $('.c-row__head', row).setAttribute('aria-expanded', String(on)); };   // 고정 줄(편 수)은 펼칠 몸이 없다
    $$('[data-next]').forEach((b) => (b.onclick = () => { const q = D.questions.find((x) => x.id === b.dataset.next);
      const blocked = q.required && (empty(q) || (q.type === 'perEpisode' && perEp(q).some((t, i) => !rowDone(q, i))));
      if (blocked) { const f = $$('[data-ep]', $('#q-' + q.id)).find((x) => !x.value.trim()) ?? $('input, textarea, .c-opt', $('#q-' + q.id)); f?.focus(); return; }   // 답이 비면 넘어가지 않고 빈 칸으로
      st.status[q.id] ??= 'confirmed'; openRow($('#q-' + q.id), false); paint();
      const i = D.questions.indexOf(q), next = [...D.questions.slice(i + 1), ...D.questions.slice(0, i)].find((x) => x.required && applies(x) && !st.status[x.id]);
      if (next) { const row = $('#q-' + next.id); openRow(row, true); row.scrollIntoView({ block: 'start', behavior: 'smooth' }); } else showPlanSummary(); }));   // 기획이 다 끝나면 요약하고 모양으로 갈지 묻는다(2026-10-19)
    $$('[data-all]').forEach((b) => (b.onclick = () => { for (const q of D.questions.filter((x) => x.group === b.dataset.all && applies(x))) st.status[q.id] ??= 'confirmed'; paint(); if (!blockers().length) showPlanSummary(); }));
    bindDrop();
  }
  // 받는 폴더 칸 — 1단계(자료 묶음)에, 모양만 볼 때는 2단계 맨 아래에 놓인다(2026-10-29 — 모양만 볼 때 숨어서 자료를 더 넣을 곳이 없었다)
  function bindDrop() {
    const drop = $('#drop'); if (!drop) return;
    $('#pick').onchange = async (e) => { for (const f of e.target.files) await upload(f); e.target.value = ''; };
    $('#pathgo').onclick = async () => { const v = $('#pathin').value.trim().replace(/^['"]|['"]$/g, ''); if (!v) return;
      try { const r = await api('/copy', { method: 'POST', body: JSON.stringify({ path: v }) }); $('#pathin').value = ''; await refreshFiles(); msg(`<strong>가져왔습니다</strong> — ${esc(r.name)}`); } catch (err) { msg(`<strong>가져오지 못했습니다</strong> — ${esc(err.message)}`); } };
    $('#pathin').onkeydown = (e) => { if (e.key === 'Enter') $('#pathgo').click(); };
    drop.ondragover = (e) => { e.preventDefault(); drop.classList.add('is-drag'); }; drop.ondragleave = () => drop.classList.remove('is-drag');
    drop.ondrop = async (e) => { e.preventDefault(); drop.classList.remove('is-drag'); for (const f of e.dataTransfer.files) await upload(f); };
    refreshFiles();
  }
  function renderLook() {
    optCode ??= st.videos[st.cur] ? code(st.videos[st.cur]) : null;
    $('#tabs').innerHTML = st.videos.length > 1 ? st.videos.map((_, i) => `<button type="button" class="c-tabs__btn" data-tab="${i}">${i + 1}편</button>`).join('') : '';
    $$('[data-tab]').forEach((b) => (b.onclick = () => { st.cur = +b.dataset.tab; paint(); }));
    $('#proposals').innerHTML = D.proposals.map(Proposal).join('');
    if ($('#heroTitle')) $('#heroTitle').textContent = D.proposals.some((p) => p.template) ? `목적에 맞는 템플릿 ${D.proposals.length}가지 — 전개와 모양이 한 벌` : `조사에서 고른 ${['', '한', '두', '세', '네', '다섯', '여섯', '일곱', '여덟'][D.proposals.length] ?? D.proposals.length} 가지 조합`;   // 제안 수를 글에 박지 않는다(2026-10-29 — 4개인데 «여섯»으로 떴다)
    $$('[data-use]').forEach((b) => (b.onclick = () => { const p = D.proposals[+b.dataset.use]; st.videos[st.cur] = decode(p.code); st.tpl[st.cur] = p.template ?? null; paint(); }));
    $('#jump').innerHTML = D.lookGroups.map((g) => `<a class="c-jump__link" href="#lg-${g.id}">${esc(g.title)}</a>`).join('');
    if (SERVE && D.userPreview) { $('#jump').insertAdjacentHTML('beforeend', Button('지금 고른 모양으로 견본 다시 굽기', 'secondary', 'id="rebake" title="카드 그림을 내 자료 + 지금 고른 모양으로 다시 굽는다(보이는 카드부터 한 장씩)"'));
      $('#rebake').onclick = () => { optCode = code(st.videos[st.cur]); $$('img[data-opt]').forEach((im) => { im.dataset.fb = ''; im.src = optSrc(im.dataset.opt); }); }; }
    const grouped = new Set(D.lookGroups.flatMap((g) => g.secs));
    $('#sections').innerHTML = D.lookGroups.map(LookGroup).join('') + (D.show.some((s) => !grouped.has(s)) ? LookGroup({ id: 'etc', title: '그 밖에', desc: '', secs: D.show.filter((s) => !grouped.has(s)) }) : '');
    if (D.lookOnly && D.inbox) { $('#sections').insertAdjacentHTML('beforeend', `<section class="c-group c-group--look" id="lg-inbox"><header class="c-group__head"><h2 class="c-group__title">자료 더 넣기</h2><p class="c-group__desc">로고·사진·영상을 끌어 놓거나 ⌘V 로 붙여 넣으면 받는 폴더에 저장된다</p></header><div class="c-group__body">${Drop()}</div></section>`);
      const row = $('#lg-inbox .c-row'), body = row && $('.c-row__body', row), head = row && $('.c-row__head', row);   // 펼친 채로 둔다 — 1단계의 펼치기 단추는 여기 묶이지 않는다
      if (body) { const set = (on) => { row.classList.toggle('is-open', on); body.hidden = !on; head.setAttribute('aria-expanded', String(on)); }; set(true); head.onclick = () => set(body.hidden); }
      bindDrop(); }
    // 띠 좌우 단추 — 보이는 폭의 80% 씩 민다. 키보드는 띠에 초점을 두고 ← → 로
    $$('[data-strip]').forEach((b) => (b.onclick = () => { const box = $(`[data-strip-box="${b.dataset.strip}"]`); box.scrollBy({ left: box.clientWidth * 0.8 * +b.dataset.dir, behavior: 'smooth' }); }));
    $$('[data-strip-box]').forEach((box) => (box.onkeydown = (e) => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); box.scrollBy({ left: box.clientWidth * 0.8 * (e.key === 'ArrowRight' ? 1 : -1), behavior: 'smooth' }); } }));
    $$('.c-card').forEach((c) => (c.onclick = () => { const v = st.videos[st.cur], s = c.dataset.sec, k = c.dataset.key; v[s] = k;
      if (s === 'C') { const d = D.defaults[k]; for (const x of Object.keys(d)) if (!v['_t' + x]) v[x] = d[x]; } else v['_t' + s] = 1; paint(); }));   // C 분위기를 고르면 손대지 않은 항목이 기본값으로
  }

  $('#title').textContent = D.title;
  $('#steps').innerHTML = ['기획', '모양', '확인'].map((t, i) => `<button type="button" class="c-steps__btn${D.lookOnly && i === 0 ? ' is-hidden' : ''}" data-go="${i + 1}"><span class="c-steps__num">${i + 1}</span>${t}</button>`).join('');
  document.addEventListener('click', (e) => { const g = e.target.closest('[data-go]'); if (g) go(+g.dataset.go); const j = e.target.closest('[data-jump]'); if (j) jump(j.dataset.jump); });
  document.addEventListener('paste', async (e) => { if (!SERVE) return; const items = [...(e.clipboardData?.items ?? [])].filter((i) => i.kind === 'file'); if (!items.length) return;
    e.preventDefault(); for (const it of items) { const f = it.getAsFile(); const ext = (f.type.split('/')[1] || 'png').replace('jpeg', 'jpg'); const d = new Date(), z = (n) => String(n).padStart(2, '0');
      const stamp = '' + d.getFullYear() + z(d.getMonth() + 1) + z(d.getDate()) + '-' + z(d.getHours()) + z(d.getMinutes()) + z(d.getSeconds());   // 맥의 현지 시각
      await upload(f, f.name && f.name !== 'image.png' ? f.name : `붙여넣기-${stamp}.${ext}`); }
    go(D.lookOnly ? 2 : 1); $('#drop')?.scrollIntoView({ block: 'center' }); });
  $('#copy').onclick = async () => {
    const out = { v: 2, answers: st.ans, series: isSeries() ? perEp(D.questions.find((q) => q.id === 'topic')) : null, episodes: nEpisodes(), status: Object.fromEntries(D.questions.map((q) => [q.id, applies(q) ? st.status[q.id] : 'n/a'])), visual: st.videos.map(code), templates: st.videos.map((_, i) => st.tpl[i] ?? null), files: st.files, at: new Date().toISOString() };
    const text = '영상기획 ' + JSON.stringify(out); await copyText(text);
    if (SERVE) { try { await api('/plan', { method: 'POST', body: text }); msg('<strong>기획을 저장했습니다</strong> — 채팅에 «완료» 라고만 알려 주세요'); return; } catch {} }
    msg('<strong>복사했습니다</strong> — 채팅에 붙여 넣어 주세요');
  };
  /* ── 반영 설명 팝업(2026-10-19 사용자 지시) — ⓘ·«자세히»를 누르면 «영상에 어떻게 들어가나»를 같은 틀로 보인다.
     닫기는 셋: ✕ 단추 · Esc(dialog 기본) · 바깥(배경) 누르기. 내용은 questions.json·options.json 의 help 가 정본이다 ── */
  const dlg = document.createElement('dialog'); dlg.className = 'c-dialog'; dlg.setAttribute('aria-labelledby', 'help-title'); document.body.append(dlg);
  const HelpRow = (k, v) => (v ? `<div class="c-dialog__row"><dt>${esc(k)}</dt><dd>${esc(fillRefs(v))}</dd></div>` : '');
  function openHelp(key) {
    const [kind, id] = key.split(':'), q = kind === 'q' ? D.questions.find((x) => x.id === id) : null, sec = kind === 's' ? D.options[id] : null, h = (q ?? sec)?.help;
    if (!h) return;
    const num = q ? NUM[q.id] : `2-${id}`, title = q ? q.pairTitle ?? q.q : sec.name;
    const now = q ? shown(q) : label(id, st.videos[st.cur]?.[id]) + (st.videos.length > 1 ? ` (${st.cur + 1}편)` : '');
    dlg.innerHTML = `<div class="c-dialog__box"><header class="c-dialog__head"><h2 class="c-dialog__title" id="help-title"><span class="c-num">${num}</span>${esc(title)}</h2>
        ${Button('✕', 'quiet', 'data-close aria-label="닫기"')}</header>
      <p class="c-dialog__lead">이 항목이 영상에 어떻게 반영되나</p>
      <dl class="c-dialog__list">${HelpRow('영상의 어디에', h.where)}${HelpRow('어떻게', h.how)}${HelpRow('누가 반영하나', h.who ?? '도구가 자동으로')}${HelpRow('무엇으로 확인하나', h.check)}${HelpRow('여러 개 고르면', h.multi)}${HelpRow('지금 답', now)}</dl>
      <footer class="c-dialog__foot">${Button('닫기', 'primary', 'data-close')}</footer></div>`;
    dlg.showModal(); $('[data-close]', dlg).focus();
  }
  dlg.addEventListener('click', (e) => { if (e.target === dlg || e.target.closest('[data-close]')) dlg.close(); });   // 바깥(배경)은 dialog 자신이다

  /* ── 단계 끝 요약(2026-10-19 사용자 지시 「모든 항목이 끝나면 요약하고 다음으로 갈지 묻는다」) ── */
  const Sum = (k, v) => (v ? `<div class="c-sum__row"><dt>${esc(k)}</dt><dd>${v}</dd></div>` : '');
  const picked = (q) => answerLines(q).join(' · ');
  const Q = (id) => D.questions.find((x) => x.id === id);
  // 1단계 — 핵심만: 어디에·얼마나·몇 편·무엇을(세트)·누구에게·어떻게(말투)·끝에 무엇을·언어·돈·어디에 저장
  function showPlanSummary() {
    dlg.classList.add('c-dialog--wide');
    const sets = st.rows.filter((r) => r.on).map((r, i) => `<div class="c-sum__set"><b>${i + 1}편</b> ${esc(r.topic)} <span class="c-sum__msg">「${esc(r.message)}」</span>${r.emphasis ? `<span class="c-sum__emph">강점 · ${esc(r.emphasis)}</span>` : ''}</div>`).join('');
    dlg.innerHTML = `<div class="c-dialog__box"><header class="c-dialog__head"><h2 class="c-dialog__title" id="help-title">기획이 끝났습니다</h2>${Button('✕', 'quiet', 'data-close aria-label="닫기"')}</header>
      <p class="c-dialog__lead">이 내용으로 모양을 고릅니다 — 맞으면 「모양 고르러 가기」, 아니면 「더 고치기」</p>
      <dl class="c-sum">${Sum('어디에 · 얼마나', esc([picked(Q('channels')), picked(Q('length'))].filter(Boolean).join(' · ')))}${Sum('방식 · 편 수', esc(`${picked(Q('mode'))} · ${st.rows.filter((r) => r.on).length}편`))}
        ${Sum('편마다 세트', sets)}${Sum('누구에게 · 말투', esc([picked(Q('audience')), picked(Q('tone'))].filter(Boolean).join(' · ')))}${Sum('주 목적 → 보고 나서', esc([[].concat(st.ans.purpose ?? [])[0], picked(Q('cta')), st.ans.contact].filter(Boolean).join(' → ')))}
        ${Sum('언어 · AI · 음악', esc([picked(Q('language')), picked(Q('aiAssets')), picked(Q('music'))].filter(Boolean).join(' · ')))}${Sum('저장', esc(picked(Q('saveTo'))))}</dl>
      <footer class="c-dialog__foot">${Button('더 고치기', 'secondary', 'data-close')}${Button('모양 고르러 가기', 'next', 'data-close data-go="2"')}</footer></div>`;
    dlg.showModal();
  }
  // 2단계 — 편마다 12항목 한 줄씩 + «실제로 구운» 첫 장면·끝 장면(서버가 그 자리에서 굽는다 · 파일로 열면 분위기 견본으로 대신)
  function showLookSummary() {
    dlg.classList.add('c-dialog--wide');
    const vids = st.videos.map((v, i) => { const c = code(v);
      const picks = D.show.filter((k) => !(k === 'I' && v.H === 'H4')).map((k) => `<span class="c-sum__pick"><span class="c-num">${k}</span>${esc(D.options[k].name)} <b>${esc(label(k, v[k]))}</b></span>`).join('');
      const pics = SERVE ? `<img class="c-sum__pic" src="/shot?code=${encodeURIComponent(c)}&at=first&t=${TOKEN}" alt="첫 장면"><img class="c-sum__pic" src="/shot?code=${encodeURIComponent(c)}&at=last&t=${TOKEN}" alt="끝 장면">` : (PICS[v.C] ? `<img class="c-sum__pic" src="${PICS[v.C]}" alt="">` : '');
      return `<section class="c-sum__video">${st.videos.length > 1 ? `<h3 class="c-sum__h">${i + 1}편${isSeries() ? ' (시리즈 — 모든 편이 같은 모양)' : ''}</h3>` : ''}
        <div class="c-sum__pics">${pics}<p class="c-sum__note">${SERVE ? '실제로 구운 첫 장면 · 끝 장면 — 몇 초 걸립니다' : '파일로 열어 실제 그림 대신 분위기 견본입니다'}</p></div>
        <div class="c-sum__picks">${picks}</div><p class="c-sum__code">${esc(c)}</p></section>`; }).join('');
    dlg.innerHTML = `<div class="c-dialog__box"><header class="c-dialog__head"><h2 class="c-dialog__title" id="help-title">모양이 정해졌습니다</h2>${Button('✕', 'quiet', 'data-close aria-label="닫기"')}</header>
      <p class="c-dialog__lead">이 모양으로 구웠을 때의 실제 첫 장면과 끝 장면입니다 — 맞으면 「이 모양으로 확정」, 아니면 「더 고치기」</p>
      ${vids}<footer class="c-dialog__foot">${Button('더 고치기', 'secondary', 'data-close')}${Button('이 모양으로 확정 — 확인 단계로', 'next', 'data-close data-go="3"')}</footer></div>`;
    dlg.showModal();
  }
  dlg.addEventListener('close', () => dlg.classList.remove('c-dialog--wide'));
  document.addEventListener('click', (e) => { if (e.target.closest('[data-look-done]')) showLookSummary(); });
  document.addEventListener('click', (e) => { const h = e.target.closest('[data-help]'); if (h) { e.preventDefault(); e.stopPropagation(); openHelp(h.dataset.help); } }, true);
  document.addEventListener('keydown', (e) => { const h = e.target.closest?.('.c-help'); if (h && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); e.stopPropagation(); openHelp(h.dataset.help); } }, true);

  syncVideos(); renderPlan(); renderLook(); paint(); go(D.lookOnly ? 2 : 1);
})();
