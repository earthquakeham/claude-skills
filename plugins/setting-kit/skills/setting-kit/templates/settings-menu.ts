// apps/activity-app/src/settings-menu.ts — 설정 첫 화면의 «목록» 한 벌 [2026-11-17 사용자 지시]
//
// 「이 페이지를 (참고 앱 More 처럼) 기능으로 세분화하고 디자인과 방식도 유사하게」 — 구조만 따르고 색은 우리 것.
// 첫 화면 = 묶음(띠로 가른다) × 줄(아이콘 + 이름 + 아래 한 마디 + ›). 줄을 누르면 그 기능 «한 화면»으로 간다.
// ⚠️ 어떤 줄이 어느 묶음에 있고 누구에게 보이나는 «여기 한 곳»이 정한다 — 화면은 이 표를 그리기만 한다
//    (setting-kit 으로 옮길 때 이 파일이 «기준 목록»이 된다 · 프로젝트 값은 about-info.ts).
import { accountItem } from '@exampleb/shared/account-menu';

/** 아이콘 이름 — 그리는 쪽(SettingsMenu)이 @tabler 아이콘에 대응시킨다. */
export type MenuIcon =
  | 'trophy'
  | 'user'
  | 'shield'
  | 'file'
  | 'building'
  | 'help'
  | 'speaker'
  | 'mail'
  | 'instagram'
  | 'tiktok'
  | 'scale'
  | 'lock'
  | 'check'
  | 'id'
  | 'code'
  | 'info'
  | 'version'
  | 'tool'
  | 'withdraw'
  | 'practice';

/**
 * 줄의 성격 — 그리는 모양은 같고(›) 누른 뒤가 다르다.
 * page = 설정 안의 한 화면 · action = 다른 화면을 연다(앱이 넘겨준 함수) · link = 앱 밖(브라우저·메일·SNS 앱).
 */
export type MenuKind = 'page' | 'action' | 'link';

export type MenuKey =
  | 'contest'
  | 'account'
  | 'ready'
  | 'practice'
  | 'papers'
  | 'ops'
  | 'help'
  | 'notices'
  | 'contact'
  | 'instagram'
  | 'tiktok'
  | 'legal'
  | 'privacy'
  | 'consent'
  | 'licenses'
  | 'business'
  | 'version'
  | 'advanced'
  | 'quit';

export type MenuRow = {
  key: MenuKey;
  /** 번역 키(한국어 원문). 운영 줄처럼 서비스마다 이름이 다르면 화면이 덮어쓴다. */
  label: string;
  icon: MenuIcon;
  kind: MenuKind;
  /** 되돌릴 수 없는 일 — 빨간 글자. */
  danger?: boolean;
};

export type MenuGroup = { key: string; rows: MenuRow[] };

/** 기준 목록 — 자주 보는 것이 위, 되돌릴 수 없는 것은 맨 끝(참고 앱과 같은 순서 원칙). */
export const SETTINGS_MENU: MenuGroup[] = [
  {
    key: 'me',
    rows: [
      { key: 'contest', label: '내 대회 결과', icon: 'trophy', kind: 'action' },
      { key: 'account', label: '계정', icon: 'user', kind: 'page' },
      // [2026-11-17 점검] 내가 «바꾸는» 두 줄은 계정 곁에 — 읽기만 하는 약관 묶음(9줄) 사이에 섞여 있었다.
      { key: 'consent', label: accountItem('consent').label, icon: 'check', kind: 'page' },
      // [2026-11-18 사용자 결정] «내 정보»를 «활동 자격» 하나로 합쳐 이 자리로 — 두 화면이 같은 «내가 낸 서류»를 따로 보였다.
      { key: 'papers', label: '활동 자격', icon: 'file', kind: 'page' },
    ],
  },
  {
    key: 'safety',
    rows: [
      // [D-1109] 안전 준비 = 단계형 «이 폰 준비»를 바로 연다(action) · 연습하기는 제 줄을 갖는다.
      { key: 'ready', label: '안전 준비', icon: 'shield', kind: 'action' },
      { key: 'practice', label: '연습하기', icon: 'practice', kind: 'action' },
    ],
  },
  { key: 'ops', rows: [{ key: 'ops', label: '업체 운영', icon: 'building', kind: 'page' }] },
  {
    key: 'support',
    rows: [
      { key: 'help', label: '도움말', icon: 'help', kind: 'page' },
      { key: 'notices', label: '공지사항', icon: 'speaker', kind: 'page' },
      { key: 'contact', label: '문의·의견 보내기', icon: 'mail', kind: 'link' },
    ],
  },
  {
    key: 'sns',
    rows: [
      { key: 'instagram', label: 'Instagram', icon: 'instagram', kind: 'link' },
      { key: 'tiktok', label: 'TikTok', icon: 'tiktok', kind: 'link' },
    ],
  },
  {
    key: 'about',
    rows: [
      // [2026-11-18 사용자 지시] 이름 «법정 고지» · 다른 정보 화면과 같은 하위 화면 틀(page).
      { key: 'legal', label: '법정 고지', icon: 'scale', kind: 'page' },
      // [2026-11-18 사용자 지시] 웹을 띄우지 않고 앱 안 화면으로(같은 원본 · SettingsInfoPages PrivacyPage).
      { key: 'privacy', label: '개인정보처리방침', icon: 'lock', kind: 'page' },
      // ~~가입 안내 다시 보기~~ — 2026-11-18 사용자 지시로 걷었다(가입 때 한 번이면 된다).
      { key: 'licenses', label: '오픈소스 라이선스', icon: 'code', kind: 'page' },
      { key: 'business', label: '사업자 정보', icon: 'info', kind: 'page' },
      { key: 'version', label: '버전 정보', icon: 'version', kind: 'page' },
    ],
  },
  {
    key: 'advanced',
    rows: [{ key: 'advanced', label: '고급 · 현장 점검', icon: 'tool', kind: 'page' }],
  },
  {
    key: 'quit',
    rows: [
      {
        key: 'quit',
        label: accountItem('quit').label,
        icon: 'withdraw',
        kind: 'action',
        danger: true,
      },
    ],
  },
];

/** 누구에게 무엇이 보이나 — 계정·참가 이력·프로젝트 값에 따라. 모르면(확인 전) 보이는 쪽이 아니라 숨기는 쪽이다. */
export type MenuContext = {
  /** 대회에 참가한 적이 있다(D-850). */
  contest: boolean;
  /** 서비스 운영자이거나, 샵을 고른 관리자다(D-505 · D-904). */
  ops: boolean;
  /** 문의 메일이 정해져 있다. */
  contact: boolean;
  /** 주소가 있는 SNS. */
  sns: ReadonlySet<string>;
};

export function visibleMenu(ctx: MenuContext): MenuGroup[] {
  const show = (r: MenuRow): boolean => {
    if (r.key === 'contest') return ctx.contest;
    if (r.key === 'ops') return ctx.ops;
    if (r.key === 'contact') return ctx.contact;
    if (r.key === 'instagram' || r.key === 'tiktok') return ctx.sns.has(r.key);
    return true;
  };
  return SETTINGS_MENU.map((g) => ({ ...g, rows: g.rows.filter(show) })).filter(
    (g) => g.rows.length > 0,
  );
}
