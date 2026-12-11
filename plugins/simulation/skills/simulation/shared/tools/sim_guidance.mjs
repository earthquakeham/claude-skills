#!/usr/bin/env node
/**
 * /simulation 항목 U «안내·순서 대조» — 화면 글이 가리키는 자리와 일의 순서가 실제 배치와 맞는가를 기계로 잰다.
 *
 * 왜(2026-12-03 Web_Example): 소싱 비교 화면의 안내가 «위 버튼으로 연 검색 결과…»인데 검색 단추는 칸 아래에 있었다.
 * 시뮬 3회가 단추마다 «눌리는가»만 보고 통과시켰고, 사람이 처음 눌러 보고 찾았다. 단추 하나하나의 동작과
 * 화면 전체의 순서는 다른 검사다 — 이 도구가 후자를 맡는다.
 *
 * 쓰임
 *   node sim_guidance.mjs --snippet                       # 브라우저에서 돌릴 수집 함수(문자열)를 찍는다
 *       → agent-browser eval / playwright evaluate 로 화면마다 돌려 결과 JSON 을 파일로 저장
 *   node sim_guidance.mjs --runner <base> <경로...> [--inject 글] > run.js
 *       → Playwright MCP browser_run_code_unsafe(filename=run.js) 가 화면을 차례로 열어 수집·판정한 결과를 돌려준다
 *   node sim_guidance.mjs judge <dump.json> --page <경로>  # 판정 → coverage.json 의 items.U 에 넣을 줄(JSON)을 stdout 으로
 *   node sim_guidance.mjs --selftest
 *
 * 판정
 *   ① 자리 말 — «위·아래·왼쪽·오른쪽 + 「이름」/«이름»/단추·칸·표…» 가 가리킨 것이 그 방향에 실제로 있는가.
 *      이름이 있으면 그 이름의 요소, 없으면 같은 상자(details·section·form·dialog) 안의 그 종류 요소로 본다.
 *   ② 번호 순서 — 같은 상자 안 ①②③… 이 위→아래(같은 줄이면 왼쪽→오른쪽) 순서인가.
 *   ③ 가리킨 이름 — «…을 누르세요·고르세요·붙여 넣으세요» 가 가리킨 «이름»이 이 화면에 있는가.
 *      없으면 판정을 비워 둔다(다른 화면을 가리킬 수 있다 — 사람이 판정; sim_coverage 가 빈 판정을 막는다).
 *
 * 종료코드  0 어긋남 없음 · 1 어긋남 있음(defect 줄) · 3 모름(수집 결과가 비었거나 형식이 다름)
 */
import { readFileSync } from "node:fs";

const DIR = { 위: "up", 위쪽: "up", 아래: "down", 아래쪽: "down", 왼쪽: "left", 오른쪽: "right", 상단: "up", 하단: "down" };
const DIR_KO = { up: "위", down: "아래", left: "왼쪽", right: "오른쪽" };
const KIND = { 버튼: "button", 단추: "button", 칸: "field", 입력: "field", 드롭다운: "select", 표: "table", 목록: "list", 창: "any", 영역: "any", 탭: "any", 메뉴: "any", 링크: "link" };
const POS = /(맨 ?)?(위쪽|아래쪽|위|아래|왼쪽|오른쪽|상단|하단)(의)? ?(?:[「«]([^」»]{1,40})[」»]|(버튼|단추|칸|입력|드롭다운|표|목록|창|영역|탭|메뉴|링크))/g;
const ASK = /[「«]([^」»]{1,40})[」»]\s*(?:을|를|에|에서|으로|로)?\s*(?:누르|눌러|고르|골라|붙여 ?넣|넣으)/g;
const CIRCLED = "①②③④⑤⑥⑦⑧⑨";
const norm = (s) => s.replace(/[↗→←✓\s]/g, "").toLowerCase();

const fits = (dir, el, t, slack = 2) =>
  dir === "up" ? el.b <= t.t + slack
  : dir === "down" ? el.t >= t.b - slack
  : dir === "left" ? el.r <= t.l + slack && el.b > t.t && el.t < t.b
  : el.l >= t.r - slack && el.b > t.t && el.t < t.b;

/** dump = { texts:[{s, box:{t,b,l,r}, c}], named:[{s, kind, box, c}] } → 줄 목록 */
export function judge(dump, page = "?") {
  const rows = [];
  const named = dump.named ?? [];
  const seen = new Set();
  const add = (row) => {
    if (seen.has(row.id)) return;
    seen.add(row.id);
    rows.push(row);
  };
  for (const t of dump.texts ?? []) {
    for (const m of t.s.matchAll(POS)) {
      const dir = DIR[m[2]];
      const name = m[4];
      const kind = name ? null : KIND[m[5]];
      const id = `${page}#안내:${t.s.slice(0, 24)}|${m[0]}`;
      let cands = name
        ? named.filter((n) => norm(n.s).includes(norm(name)) || (norm(n.s) && norm(name).includes(norm(n.s))))
        : named.filter((n) => n.c === t.c && (kind === "any" || n.kind === kind));
      if (!name && !cands.length) cands = named.filter((n) => kind === "any" || n.kind === kind);
      if (!cands.length) {
        add({ id, what: `«${m[0]}» — 가리킨 것을 이 화면에서 못 찾음`, verdict: "", evidence: "", detail: t.s.slice(0, 120) });
        continue;
      }
      const ok = cands.some((n) => fits(dir, n.box, t.box));
      add({
        id,
        what: `«${m[0]}» 가 실제 배치와 맞는가`,
        verdict: ok ? "pass" : "defect",
        evidence: ok ? `${DIR_KO[dir]} 에 있음: ${cands.find((n) => fits(dir, n.box, t.box)).s}` : `${DIR_KO[dir]} 에 없음 — 실제: ${cands.map((n) => `${n.s}@${Math.round(n.box.t)}`).join(", ")} · 글@${Math.round(t.box.t)}`,
        detail: t.s.slice(0, 120),
      });
    }
    for (const m of t.s.matchAll(ASK)) {
      const name = m[1];
      if (named.some((n) => norm(n.s).includes(norm(name)))) continue;
      add({ id: `${page}#안내:${t.s.slice(0, 24)}|«${name}»`, what: `«${name}» 을(를) 하라는 안내 — 이 화면에 그 이름이 없음(다른 화면을 가리키면 pass + 그 화면)`, verdict: "", evidence: "", detail: t.s.slice(0, 120) });
    }
  }
  // ② 번호 순서
  const steps = [...(dump.texts ?? []), ...named].filter((x) => CIRCLED.includes(x.s.trim()[0]));
  const byBox = new Map();
  for (const x of steps) {
    const k = `${x.c}|${x.s.trim()[0]}`;
    if (!byBox.has(k)) byBox.set(k, x); // 같은 번호가 여럿이면 처음 것
  }
  const groups = new Map();
  for (const [k, x] of byBox) {
    const c = k.split("|")[0];
    if (!groups.has(c)) groups.set(c, []);
    groups.get(c).push(x);
  }
  for (const [c, xs] of groups) {
    if (xs.length < 2) continue;
    xs.sort((a, b) => CIRCLED.indexOf(a.s.trim()[0]) - CIRCLED.indexOf(b.s.trim()[0]));
    const bad = xs.slice(1).filter((x, i) => {
      const p = xs[i].box;
      return x.box.t < p.t - 2 || (Math.abs(x.box.t - p.t) <= 2 && x.box.l < p.l);
    });
    add({
      id: `${page}#순서:${c}`,
      what: `번호 ${xs.map((x) => x.s.trim()[0]).join("")} 가 위→아래 순서인가`,
      verdict: bad.length ? "defect" : "pass",
      evidence: xs.map((x) => `${x.s.trim().slice(0, 12)}@${Math.round(x.box.t)}`).join(" · "),
      detail: "",
    });
  }
  return rows;
}

/** 브라우저에서 돌릴 수집 함수 — () => dump */
export function collect() {
  const vis = (e) => {
    const r = e.getBoundingClientRect();
    const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
  };
  const box = (r) => ({ t: r.top + scrollY, b: r.bottom + scrollY, l: r.left + scrollX, r: r.right + scrollX });
  const ids = new Map();
  const cid = (e) => {
    const c = e.closest("details,section,form,dialog,[role=dialog],main") || document.body;
    if (!ids.has(c)) ids.set(c, ids.size);
    return ids.get(c);
  };
  const texts = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const s = n.textContent.replace(/\s+/g, " ").trim();
    const p = n.parentElement;
    if (s.length < 3 || !p || !vis(p) || p.closest("script,style,noscript")) continue;
    const rg = document.createRange();
    rg.selectNodeContents(n);
    texts.push({ s, box: box(rg.getBoundingClientRect()), c: cid(p) });
  }
  for (const e of document.querySelectorAll("[placeholder],[aria-description],[title]")) {
    if (!vis(e)) continue;
    for (const a of ["placeholder", "aria-description", "title"]) {
      const s = (e.getAttribute(a) || "").trim();
      if (s.length >= 3) texts.push({ s, box: box(e.getBoundingClientRect()), c: cid(e) });
    }
  }
  const kindOf = (e) => {
    const tag = e.tagName.toLowerCase();
    const role = e.getAttribute("role");
    if (tag === "select" || role === "combobox" || role === "listbox") return "select";
    if (tag === "textarea" || (tag === "input" && !/^(button|submit|reset|checkbox|radio)$/i.test(e.type))) return "field";
    if (tag === "table" || role === "table" || role === "grid") return "table";
    if (tag === "ul" || tag === "ol" || role === "list") return "list";
    if (tag === "a" && !/\bbtn|button\b/.test(e.className)) return e.matches("a[class*=border],a[class*=bg-]") ? "button" : "link";
    return "button";
  };
  const named = [];
  for (const e of document.querySelectorAll("button,a[href],input,select,textarea,summary,table,ul,ol,[role=button],[role=tab],[role=combobox],[role=table],[role=list],label")) {
    if (!vis(e)) continue;
    const s = (e.getAttribute("aria-label") || e.innerText || e.value || e.getAttribute("placeholder") || e.name || "").replace(/\s+/g, " ").trim().slice(0, 80);
    named.push({ s, kind: kindOf(e), box: box(e.getBoundingClientRect()), c: cid(e) });
  }
  return { url: location.pathname + location.search, texts, named };
}

function selftest() {
  const B = (t, l = 0, h = 30, w = 100) => ({ t, b: t + h, l, r: l + w });
  const cases = [
    ["옛 소싱 비교 — «위 버튼으로 연» 인데 단추는 아래", { texts: [{ s: "위 버튼으로 연 1688 검색 결과 → ⌘V", box: B(300, 0, 120, 900), c: 1 }], named: [{ s: "읽기", kind: "button", box: B(450), c: 1 }, { s: "1688 검색 ↗", kind: "button", box: B(800), c: 2 }] }, "defect"],
    ["고친 소싱 비교 — 단추가 위", { texts: [{ s: "위 버튼으로 연 검색 결과", box: B(300, 0, 120, 900), c: 1 }], named: [{ s: "1688 검색 ↗", kind: "button", box: B(250), c: 1 }, { s: "읽기", kind: "button", box: B(450), c: 1 }] }, "pass"],
    ["이름으로 가리킴 — 「저장」 이 위에 있어야 하는데 아래", { texts: [{ s: "사진을 올린 뒤 위의 「저장」을 눌러야 반영됩니다.", box: B(900), c: 3 }], named: [{ s: "저장", kind: "button", box: B(1000), c: 4 }] }, "defect"],
    ["아래 버튼으로 저장 — 맞음", { texts: [{ s: "변환이 끝났습니다. 아래 버튼으로 저장하세요.", box: B(100), c: 1 }], named: [{ s: "PDF 받기", kind: "button", box: B(140), c: 1 }] }, "pass"],
    ["번호 순서 거꾸로", { texts: [{ s: "② 붙여 넣기", box: B(100), c: 1 }, { s: "① 검색 열기", box: B(300), c: 1 }], named: [] }, "defect"],
    ["번호 순서 맞음", { texts: [{ s: "① 검색 열기", box: B(100), c: 1 }, { s: "② 붙여 넣기", box: B(300), c: 1 }], named: [] }, "pass"],
    ["안내가 가리킨 이름이 화면에 없음 → 판정 비움(사람)", { texts: [{ s: "«소싱처 검색어 만들기»를 누르세요", box: B(100), c: 1 }], named: [{ s: "읽기", kind: "button", box: B(200), c: 1 }] }, ""],
  ];
  let bad = 0;
  for (const [name, dump, want] of cases) {
    const rows = judge(dump, "/t");
    const got = rows.length ? rows.map((r) => r.verdict).find((v) => v !== "pass") ?? "pass" : "(줄 없음)";
    const ok = got === want;
    bad += !ok;
    console.log(ok ? "✓" : "✗", name, `(기대 ${want || "빈 판정"} · 실제 ${got || "빈 판정"})`);
  }
  // 수집 함수가 문자열로 실릴 수 있어야 한다(브라우저 eval 용)
  const src = String(collect);
  if (!src.startsWith("function collect")) { console.log("✗ 수집 함수 문자열"); bad++; } else console.log("✓ 수집 함수 문자열");
  return bad ? 1 : 0;
}

/** Playwright MCP «browser_run_code_unsafe(filename)» 로 돌릴 함수 글 — 화면을 차례로 열어 수집·판정까지 한 번에(로그인 세션은 그 브라우저 것) */
export function runner(base, paths, inject = null) {
  const src = readFileSync(new URL(import.meta.url), "utf8");
  const consts = src.slice(src.indexOf("const DIR ="), src.indexOf("/** dump ="));
  return `async (page) => {
${consts}
const judge = ${String(judge)};
const collect = ${JSON.stringify(`(${String(collect)})()`)};
const out = [];
for (const p of ${JSON.stringify(paths)}) {
  await page.goto(${JSON.stringify(base)} + p);
  await page.waitForLoadState("networkidle").catch(() => {});
  ${inject ? `await page.evaluate((s) => { const l = document.querySelector("label"); const e = document.createElement("p"); e.textContent = s; (l?.parentElement ?? document.body).before(e); }, ${JSON.stringify(inject)});` : ""}
  const d = await page.evaluate(collect);
  const rows = judge(d, p);
  out.push({ page: p, texts: d.texts.length, rows: rows.length, bad: rows.filter((r) => r.verdict === "defect").map((r) => r.what + " — " + r.evidence), open: rows.filter((r) => !r.verdict).map((r) => r.what), all: rows });
}
return JSON.stringify(out.map(({ all, ...o }) => o), null, 1);
}`;
}

const [cmd, file, ...rest] = process.argv.slice(2);
if (import.meta.url === `file://${process.argv[1]}`) {
  if (cmd === "--selftest") process.exit(selftest());
  if (cmd === "--snippet") {
    console.log(String(collect));
    process.exit(0);
  }
  if (cmd === "--runner" && file) {
    // node sim_guidance.mjs --runner <base> <경로...> [--inject 글]  → stdout 에 함수 글
    const ii = rest.indexOf("--inject");
    const inject = ii >= 0 ? rest[ii + 1] : null;
    const paths = ii >= 0 ? rest.slice(0, ii) : rest;
    console.log(runner(file, paths, inject));
    process.exit(0);
  }
  if (cmd === "judge" && file) {
    let dump;
    try {
      dump = JSON.parse(readFileSync(file, "utf8"));
    } catch (e) {
      console.error(`모름 — ${file} 를 못 읽었다: ${e instanceof Error ? e.message : e}`);
      process.exit(3);
    }
    if (!dump?.texts?.length) {
      console.error("모름 — 수집 결과에 글이 없다(화면이 안 떴거나 로그인 화면)");
      process.exit(3);
    }
    const pi = rest.indexOf("--page");
    const rows = judge(dump, pi >= 0 ? rest[pi + 1] : dump.url ?? "?");
    console.log(JSON.stringify(rows, null, 1));
    const d = rows.filter((r) => r.verdict === "defect");
    const open = rows.filter((r) => !r.verdict);
    console.error(`안내·순서 ${rows.length}줄 · 어긋남 ${d.length} · 사람 판정 필요 ${open.length}`);
    for (const r of d) console.error(`✗ ${r.what} — ${r.evidence}`);
    process.exit(d.length ? 1 : 0);
  }
  console.log("쓰임: --snippet | judge <dump.json> [--page 경로] | --selftest");
  process.exit(3);
}
