// src/about-info.ts — «더보기» 지원·약관·정보 줄이 쓰는 프로젝트 값 한 곳 (setting-kit 견본)
//
// 화면은 값을 들고 있지 않는다 — 여기만 채우면 줄이 따라 생긴다. 값이 null 이면 그 줄은 보이지 않는다(P6).
// ⚠️ 값은 지어내지 않는다 — 사용자가 준 자료(사업자등록증 등)에서 옮긴다(SKILL.md 1단계).

/** 사업자 정보 — 등록증의 필수 칸만(P8). 주소는 사용자 결정, 주민번호는 싣지 않는다. */
export const BUSINESS = {
  name: '<상호>', // i18n-ok: 상호(고유명)
  owner: '<대표자>', // i18n-ok: 대표자 성명(고유명)
  bizNo: '000-00-00000',
} as const;

/** 문의·의견을 받는 메일 — 없으면 null(문의 줄이 숨는다). */
export const SUPPORT_EMAIL: string | null = null;

/** 공식 SNS — 주소가 있는 것만 줄이 된다. */
export const SNS: { key: 'instagram' | 'tiktok'; label: string; url: string }[] = [
  // { key: 'instagram', label: 'Instagram', url: 'https://www.instagram.com/<계정>' },
  // { key: 'tiktok', label: 'TikTok', url: 'https://www.tiktok.com/@<계정>' },
];

/** 개인정보처리방침 — 스토어 등록정보와 같은 주소. */
export const PRIVACY_URL = 'https://<도메인>/privacy';

/** 서비스 웹 — 사업자 정보 화면의 «웹». */
export const WEB_URL = 'https://<도메인>';

/** 스토어 — 버전 정보 화면의 «최신 버전 확인». iOS 는 App Store Connect 의 앱 id. */
export const STORE_URL = {
  ios: 'https://apps.apple.com/app/id<앱 id>',
  android: 'https://play.google.com/store/apps/details?id=<패키지>',
} as const;
