/**
 * login-kit 하한선 계약 도우미 — 소스를 읽어 «지키려는 것»을 묻는 계약에 쓰는 작은 함수들.
 * 프로젝트 `tests/contract/` 로 복사해 쓴다(의존 0 · node:test 만).
 *
 * 왜 이 함수들인가 — T 에서 거짓 통과·거짓 경보가 가장 자주 난 자리 다섯을 막는다:
 *   ① 주석의 낱말이 검사에 잡힌다 → strip()
 *   ② 블록을 «글자 수»로 자른다(너무 짧거나 길다) → block() 은 중괄호를 센다
 *   ③ 줄바꿈·포맷에 기댄다 → flat()
 *   ④ «하나라도 있나»만 본다(한 곳만 고쳐도 통과) → count()
 *   ⑤ 닻을 조건문에 맨다 → 닻은 늘 있는 구조(함수 이름·부품 이름)에
 */
import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';

export const ROOT = process.env.FLOOR_ROOT ?? process.cwd();

/** 파일을 읽어 주석을 걷은 글을 돌려준다. 없으면 null(호출부가 skip → «모름»). */
export function src(rel) {
  const p = resolve(ROOT, rel);
  if (!existsSync(p)) return null;
  return strip(readFileSync(p, 'utf8'));
}

/** // 줄 주석과 블록 주석을 걷는다(문자열 안의 // 는 남긴다 — URL 을 지우지 않게). */
export function strip(t) {
  return t
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/(^|[^:'"`\\])\/\/[^\n]*/g, '$1');
}

/** 공백을 한 칸으로 — 포맷터가 줄을 어디서 끊든 같은 글이 된다. */
export const flat = (t) => t.replace(/\s+/g, ' ');

/** anchor(문자열·정규식) 다음 첫 `{` 부터 짝이 맞는 `}` 까지. 못 찾으면 null. */
export function block(t, anchor) {
  const at = typeof anchor === 'string' ? t.indexOf(anchor) : t.search(anchor);
  if (at < 0) return null;
  const open = t.indexOf('{', at);
  if (open < 0) return null;
  let depth = 0;
  for (let i = open; i < t.length; i += 1) {
    if (t[i] === '{') depth += 1;
    else if (t[i] === '}' && --depth === 0) return t.slice(at, i + 1);
  }
  return null;
}

/** 정규식이 몇 번 나오나 — «모든 자리»를 셀 때(`count(a) === count(b)`). */
export const count = (t, re) => (t.match(new RegExp(re.source, re.flags.includes('g') ? re.flags : `${re.flags}g`)) ?? []).length;
