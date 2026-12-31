// 전달 — 구운 결과를 사용자가 고른 자리(프로젝트 자리 · 다운로드 · 둘 다)로 옮긴다(2026-10-17 사용자 지시).
//
//   node deliver.mjs suggest [프로젝트 폴더]                     # 자리 후보 셋을 JSON 으로 — R4 질문의 선택지
//   node deliver.mjs <이름.manifest.json> --to <폴더> [--to <폴더>]   # 복사 + manifest 에 전달 기록
//   node deliver.mjs <이름.manifest.json> --contents <프로젝트 폴더> --series <시리즈>   # [Contents] 등록 프로젝트 — 그 저장소의 기본 브랜드로 저장
//   node deliver.mjs <이름.manifest.json> --brand <브랜드> --series <시리즈>             # 브랜드를 직접 지정(저장소가 없는 exampled 등)
//
// ★ [Contents] 등록 프로젝트(2026-11-13 사용자 결정: 브랜드 > SNS): 저장 자리는 Brand/<브랜드>/<SNS>/<시리즈>/ 다. 파일은 한 벌만 둔다(2026-12-28 사용자) — 세로 영상은 instagram(없으면 tiktok),
//   가로 영상은 youtube, 그림은 instagram. --sns a,b 는 올릴 SNS 를 정하고(쇼츠로도 올리면 --sns instagram,tiktok,youtube) 기록 sns 에 남는다. 파일은 그중 첫 폴더에만. 기록은 production/<브랜드>/manifests/. 등록표는 production/state/registry.json.
//
// ★ 프로젝트 자리 판정(R_Project_Structure H1.6): ① 전에 만든 영상이 있는 폴더(선례) → ② 루트 `dist/media/`(배포 산출물 H1.6.3).
// ★ 다운로드 자리: ~/Downloads (바로 찾고 바로 올리기 쉬운 자리).
// ⚠️ 프로젝트 자리가 git 이 추적하는 곳이면 경고한다 — 실제 사람 사진이 든 영상이 커밋되면 이력에서 못 지운다.
import { execFileSync } from 'node:child_process';
import { constants as fsc, copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { basename, join, resolve } from 'node:path';

const git = (dir, ...a) => { try { return execFileSync('git', ['-C', dir, ...a], { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim(); } catch { return null; } };

const CONTENTS_ROOT = process.env.CONTENTS_ROOT ?? join(homedir(), 'Library/CloudStorage/GoogleDrive-<계정>/내 드라이브/Contents');   // 2026-11-22 구글 드라이브로 옮김
const SNS = ['instagram', 'tiktok', 'youtube', 'threads', 'linkedin', 'wechat'];
const registry = () => {
  const reg = join(CONTENTS_ROOT, 'production/state/registry.json');
  if (!existsSync(reg)) throw new Error(`[Contents] 등록표가 없다: ${reg} — CONTENTS_ROOT 를 확인한다`);
  return JSON.parse(readFileSync(reg, 'utf8'));
};

/** 등록된 프로젝트면 [Contents] 안의 이름을, 아니면 null 을 준다. 등록표를 못 읽으면 조용히 넘어가지 않고 멈춘다. */
export function contentsSlug(projectDir = process.cwd()) {
  const reg = registry();
  const root = git(projectDir, 'rev-parse', '--show-toplevel') ?? resolve(projectDir);
  return reg.projects[basename(root)] ?? null;
}

/** 그 브랜드가 쓰는 SNS — Metricool 에 연결됐고 「쓰지 않음」으로 정하지 않은 것. */
function brandSns(slug) {
  const reg = registry();
  const live = Object.keys(reg.metricool_live?.[slug]?.networks ?? {});
  return live.filter((n) => reg.sns_scope?.[slug]?.[n]?.use !== false);
}

/** 결과물의 모양으로 저장할 SNS 폴더를 정한다. only 를 주면 그 SNS 만. */
export function contentsSns(slug, m, only = null) {
  if (only) { const bad = only.filter((x) => !SNS.includes(x)); if (bad.length) throw new Error(`모르는 SNS: ${bad.join(', ')} — ${SNS.join('·')}`); return only; }
  const video = m.files.some((f) => /\.(mp4|mov)$/i.test(f));
  if (video && !(m.width > 0 && m.height > 0)) throw new Error('manifest 에 width·height 가 없어 SNS 를 정하지 못했다');
  if (!video) return ['instagram'];
  if (m.width >= m.height) return ['youtube'];
  const v = ['instagram', 'tiktok'].filter((x) => brandSns(slug).includes(x));
  return v.length ? v : ['instagram'];
}
/** 저장할 폴더 — 올릴 SNS 가운데 SNS 순서로 첫 폴더 하나(2026-12-28 사용자: SNS 마다 복사하지 않고 한 벌만).
 *  전에 만든 같은 이름의 사본이 다른 SNS 폴더에 남아 있으면 그것도 함께 새로 쓴다 — 옛 영상이 그대로 올라가지 않게. */
export function contentsDirs(slug, m, series, only = null, episode = null) {   // episode — 시리즈 아래 편 폴더(«EP01 제목», 2026-11-27)
  const dir = (sns) => join(CONTENTS_ROOT, 'Brand', slug, sns, series, ...(episode ? [episode] : []));
  const want = contentsSns(slug, m, only), home = SNS.find((x) => want.includes(x));
  const old = SNS.filter((x) => x !== home && m.files.some((f) => existsSync(join(dir(x), basename(f))) || existsSync(join(dir(x), basename(f).replace(/\.png$/i, '.jpg')))));
  return [home, ...old].map(dir);
}

function existingSeries(slug) {
  const found = new Set();
  for (const sns of SNS) {
    const d = join(CONTENTS_ROOT, 'Brand', slug, sns);
    if (existsSync(d)) for (const e of readdirSync(d, { withFileTypes: true })) if (e.isDirectory()) found.add(e.name);
  }
  return [...found].sort();
}

export function suggest(projectDir = process.cwd()) {
  const slug = contentsSlug(projectDir);
  if (slug) {
    return {
      contents: {
        slug,
        brands: registry().brands,
        series: existingSeries(slug),
        vertical: [join(CONTENTS_ROOT, 'Brand', slug, contentsSns(slug, { files: ['a.mp4'], width: 9, height: 16 })[0], '<시리즈>')],
        horizontal: [join(CONTENTS_ROOT, 'Brand', slug, 'youtube', '<시리즈>')],
        image: [join(CONTENTS_ROOT, 'Brand', slug, 'instagram', '<시리즈>')],
        manifests: join(CONTENTS_ROOT, 'production', slug, 'manifests'),
        why: '[Contents] 등록 프로젝트 — Brand/<브랜드>/<SNS>/<시리즈>/ 에 저장한다',
      },
      downloads: { dir: join(homedir(), 'Downloads'), why: '바로 찾고 바로 올리기 쉬운 자리' },
    };
  }
  const root = git(projectDir, 'rev-parse', '--show-toplevel') ?? resolve(projectDir);
  const isProject = !!git(projectDir, 'rev-parse', '--show-toplevel') || existsSync(join(root, 'CLAUDE.md'));
  // ① 선례 — 깊이 4 안에서 mp4 가 가장 많은 폴더(node_modules·dist/apk·.git 제외)
  let best = null;
  const walk = (d, depth) => {
    if (depth > 4) return;
    let n = 0;
    for (const e of readdirSync(d, { withFileTypes: true })) {
      if (e.name.startsWith('.') || ['node_modules', 'android', 'ios', 'temporary'].includes(e.name)) continue;
      const p = join(d, e.name);
      if (e.isDirectory()) walk(p, depth + 1);
      else if (/\.(mp4|mov)$/i.test(e.name)) n++;
    }
    if (n && (!best || n > best.n)) best = { dir: d, n };
  };
  if (isProject) try { walk(root, 0); } catch {}
  const projectSpot = isProject ? (best?.dir ?? join(root, 'dist/media')) : null;
  // git 이 무시하는 자리인가 — check-ignore 는 무시되면 성공(''), 아니면 실패(null)
  const tracked = projectSpot && git(root, 'rev-parse', '--show-toplevel') ? git(root, 'check-ignore', '-q', projectSpot) === null : null;
  return {
    project: projectSpot && { dir: projectSpot, why: best ? `전에 만든 영상 ${best.n}개가 있는 폴더(선례)` : '선례 없음 — 배포 산출물 자리 dist/media/ (H1.6.3)', gitTracked: tracked },
    downloads: { dir: join(homedir(), 'Downloads'), why: '바로 찾고 바로 올리기 쉬운 자리' },
  };
}

if (process.argv[2] === 'suggest') {
  console.log(JSON.stringify(suggest(process.argv[3]), null, 2));
} else if (process.argv[2]) {
  const mf = resolve(process.argv[2]);
  const m = JSON.parse(readFileSync(mf, 'utf8'));
  // 검증 관문(2026-11-09): verify 가 실패(1)면 어디에도 저장하지 않는다. 모름(3)은 그 줄을 보여 주고 저장한다(사람이 볼 항목이 남았다는 뜻)
  {
    let code = 0, outText = '';
    try { outText = execFileSync(process.execPath, [join(import.meta.dirname, 'verify.mjs'), mf], { encoding: 'utf8' }); }
    catch (e) { code = e.status ?? 1; outText = String(e.stdout ?? '') + String(e.stderr ?? ''); }
    const lines = outText.split('\n').filter((l) => /^[✗?]/.test(l));
    if (code === 1) { console.error('✗ verify 실패 — 저장하지 않는다:\n' + lines.filter((l) => l.startsWith('✗')).join('\n')); process.exit(1); }
    if (code === 3) console.warn('? verify 모름 — 저장하되 사람이 볼 항목:\n' + lines.join('\n'));
    m.verify = { code, at: new Date().toISOString() };
  }
  const tos = process.argv.flatMap((a, i) => (process.argv[i - 1] === '--to' ? [resolve(a.replace(/^~/, homedir()))] : []));
  const ci = process.argv.indexOf('--contents');
  const bi = process.argv.indexOf('--brand');
  let slug = null;
  let series = null, episode = null;
  let only = null;
  if (ci > 0 || bi > 0) {
    const reg = registry();
    if (bi > 0 && !reg.brands.includes(process.argv[bi + 1])) { console.error(`등록되지 않은 브랜드다: ${process.argv[bi + 1]} — 있는 브랜드: ${reg.brands.join(', ')}`); process.exit(1); }
    slug = bi > 0 ? process.argv[bi + 1] : contentsSlug(process.argv[ci + 1]);
    if (!slug) { console.error(`[Contents] 에 등록되지 않은 프로젝트다: ${process.argv[ci + 1]} — production/state/registry.json 에 넣거나 --to 를 쓴다`); process.exit(1); }
    const si = process.argv.indexOf('--series');
    series = si > 0 ? process.argv[si + 1] : null;
    if (!series || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(series)) { console.error(`--series 에 시리즈 이름을 소문자·숫자·하이픈으로 적는다. 있는 시리즈: ${existingSeries(slug).join(', ') || '없음'}`); process.exit(1); }
    // 이름에 다른 브랜드의 표시가 있으면 섞이기 전에 멈춘다(예시앱 저장소에서 만든 눈썹연구소 영상 등).
    for (const f of m.files) {
      const owner = Object.entries(reg.nameMarkers ?? {}).find(([k]) => basename(f).normalize('NFC').includes(k))?.[1];
      if (owner && owner !== slug) { console.error(`${basename(f)} 는 ${owner} 브랜드의 이름이다 — --brand ${owner} 로 저장한다`); process.exit(1); }
    }
    const ni = process.argv.indexOf('--sns');
    only = ni > 0 ? process.argv[ni + 1].split(',').map((x) => x.trim()).filter(Boolean) : null;
    const ei = process.argv.indexOf('--episode');
    episode = ei > 0 ? process.argv[ei + 1] : null;
    if (episode && /[\\/]|^\.+$/.test(episode)) { console.error('--episode 는 폴더 이름 하나다(/ 없이)'); process.exit(1); }
    tos.push(...contentsDirs(slug, m, series, only, episode));
  }
  if (!tos.length) { console.error('쓰는 법: node deliver.mjs <manifest> --to <폴더> [--to <폴더>] | --contents <프로젝트 폴더> --series <시리즈> [--sns instagram,tiktok,youtube] | --brand <브랜드> --series <시리즈> [--sns …]'); process.exit(1); }
  const contentsTos = slug ? new Set(contentsDirs(slug, m, series, only, episode)) : new Set();
  const delivered = [];
  for (const to of tos) {
    mkdirSync(to, { recursive: true });
    for (const f of m.files) {
      const jpg = contentsTos.has(to) && /\.png$/i.test(f);   // 올릴 자리(Brand)의 그림은 JPEG — 인스타그램이 JPEG 만 받는다(2026-12-11)
      const dst = join(to, basename(f).replace(jpg ? /\.png$/i : /$^/, '.jpg'));
      if (jpg && process.platform === 'darwin') execFileSync('sips', ['-s', 'format', 'jpeg', '-s', 'formatOptions', '95', f, '--out', dst], { stdio: 'ignore' });
      else if (jpg) execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-i', f, '-q:v', '2', dst]);   // 맥이 아니면 굽기에 이미 쓰는 ffmpeg 로
      else copyFileSync(f, dst, fsc.COPYFILE_FICLONE);   // 같은 디스크면 복제라 공간을 더 쓰지 않는다
      delivered.push(dst);
      console.log('→', dst, `(${(statSync(dst).size / 1e6).toFixed(1)}MB)`);
    }
    // 기록은 프로젝트 자리에만(다운로드에는 결과물만) — 다운로드 폴더를 기록 파일로 어지럽히지 않는다
    if (!to.startsWith(join(homedir(), 'Downloads')) && !contentsTos.has(to)) copyFileSync(mf, join(to, basename(mf)));
    const root = git(to, 'rev-parse', '--show-toplevel');
    if (root && git(root, 'check-ignore', '-q', to) === null) console.warn(`⚠️ ${to} 는 git 이 추적하는 자리다 — 실제 사람 사진이 들었으면 커밋하지 않는다(.gitignore 에 넣는다)`);
  }
  m.delivered = delivered;
  if (slug) m.sns = contentsSns(slug, m, only);   // 올릴 SNS — 파일은 한 벌이라 폴더로는 알 수 없다
  writeFileSync(mf, JSON.stringify(m, null, 2));
  if (slug) {
    const dir = join(CONTENTS_ROOT, 'production', slug, 'manifests');
    mkdirSync(dir, { recursive: true });
    copyFileSync(mf, join(dir, basename(mf)));
    console.log('기록 →', join(dir, basename(mf)));
  }
}
