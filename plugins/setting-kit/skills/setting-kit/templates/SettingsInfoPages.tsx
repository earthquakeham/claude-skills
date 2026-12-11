// apps/activity-app/src/components/SettingsInfoPages.tsx — 설정 «지원·약관·정보»의 작은 화면 넷 [2026-11-17 사용자 지시]
//
// 공지사항 · 오픈소스 라이선스 · 사업자 정보 · 버전 정보. 값은 about-info.ts · oss-licenses.generated.ts 가 쥔다.
import { useEffect, useState } from 'react';
import { Linking, Platform, StyleSheet, View } from 'react-native';
import { CONSENT_ITEMS } from '@exampleb/shared/consent';
import { disclosureRows, retentionRows } from '@exampleb/shared/retention';
import { BUSINESS, STORE_URL, SUPPORT_EMAIL, WEB_URL } from '../about-info';
import { getCommunityPost, listCommunity, type CommunityPost } from '../community-api';
import { useLocale, useT } from '../i18n';
import { OSS_LICENSES } from '../oss-licenses.generated';
import { theme } from '../theme';
import { appVersionParts, RELEASE_DATE } from './AppVersion';
import { BodyText, ItemTitle, NavRow, Row, SettingsGroup, SubText } from './ui';

/**
 * 공지사항 — 커뮤니티 게시판의 «공지» 글(관리자만 쓴다 · DB 제약 community_post_notice_admin)만 읽기 전용으로.
 * 쓰기는 관제 웹 커뮤니티에서 한다(앱의 게시판 탭은 2026-10-11 사용자 지시로 웹 전용이 됐다).
 * shortcut: 첫 쪽(목록 한 번)에서 공지만 거른다 — 서버가 공지를 맨 앞에 정렬하므로 충분하다.
 *           공지가 한 쪽을 넘게 쌓이면 서버에 «공지만» 조건을 둔다.
 */
/**
 * 앱 공지에 싣는 글인가 [2026-11-17 사용자 지시 — 「테스터 안내는 공식 문서로서 자격이 없다 · 정식 출시 기준」].
 * 웹 커뮤니티의 공지 표시는 그대로 두고 앱에서만 거른다: 테스터 안내는 누구에게도, 업체용 설명서는 운영자·관리자에게만.
 * shortcut: 제목 머리말로 가른다 — 공지에 «대상» 칸이 생기면 그 칸으로 바꾼다.
 */
export function noticeForApp(title: string, operator: boolean): boolean {
  const t = title.trimStart();
  if (t.startsWith('[테스터')) return false; // i18n-ok: 제목 머리말 판정용(화면에 안 나간다)
  if (t.startsWith('[설명서')) return operator; // i18n-ok: 제목 머리말 판정용(화면에 안 나간다)
  return true;
}

export function NoticesPage({ operator }: { operator: boolean }) {
  const tr = useT();
  const [list, setList] = useState<CommunityPost[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [open, setOpen] = useState<CommunityPost | null>(null);
  useEffect(() => {
    void listCommunity(0).then((r) => {
      if (r.ok)
        setList(
          r.posts.filter((p) => p.isNotice && !p.isDeleted && noticeForApp(p.title, operator)),
        );
      else setErr(r.error);
    });
  }, [operator]);
  const show = async (p: CommunityPost) => {
    const r = await getCommunityPost(p.id);
    setOpen(r.ok ? r.post : p);
  };
  if (open)
    return (
      // [2026-11-18 사용자 지시 «보여주기 형식 일치»] 본문도 같은 묶음 — 제목은 카드 밖 · 날짜는 카드 아래.
      <>
        <SettingsGroup
          // i18n-ok: 사용자 입력(공지 제목)
          title={splitNoticeTitle(open.title).title}
          note={`${open.badge} · ${open.createdAt.slice(0, 10)}`}
        >
          {/* i18n-ok: 사용자 입력(공지 본문) */}
          <BodyText>{open.body}</BodyText>
        </SettingsGroup>
        <SettingsGroup>
          <NavRow label={tr('목록으로')} onPress={() => setOpen(null)} />
        </SettingsGroup>
      </>
    );
  return (
    <SettingsGroup>
      {err ? (
        <BodyText>{tr('공지를 불러오지 못했습니다 — 연결을 확인하고 다시 열어 주세요.')}</BodyText>
      ) : list == null ? (
        <BodyText>{tr('확인 중…')}</BodyText>
      ) : list.length === 0 ? (
        <BodyText>{tr('아직 공지가 없습니다.')}</BodyText>
      ) : (
        // 참고 앱 News 처럼 날짜 · 제목 · 본문 두 줄 미리보기 — 줄 사이 실선은 SettingsGroup 이 긋는다.
        list.map((p) => (
          <NavRow
            key={p.id}
            // i18n-ok: 사용자 입력(공지 제목)
            label={splitNoticeTitle(p.title).title}
            hint={[p.createdAt.slice(0, 10), splitNoticeTitle(p.title).tag]
              .filter(Boolean)
              .join(' · ')}
            // i18n-ok: 사용자 입력(공지 본문)
            note={preview(p.body)}
            onPress={() => void show(p)}
          />
        ))
      )}
    </SettingsGroup>
  );
}

/**
 * 제목 앞 대괄호 꼬리표(「[설명서_서비스운영자1] …」)를 떼어 «무엇에 대한 글인가»만 남긴다 [2026-11-17 점검].
 * 꼬리표는 웹 게시판이 분류에 쓰는 표시라 손님 화면에서는 내부 표기로 읽힌다 — 날짜 곁에 작게 옮긴다.
 */
export function splitNoticeTitle(title: string): { title: string; tag: string | null } {
  const m = /^\s*\[([^\]]+)\]\s*/.exec(title);
  if (!m || !title.slice(m[0].length).trim()) return { title, tag: null };
  return { title: title.slice(m[0].length), tag: (m[1] ?? '').replace(/_/g, ' ') };
}

/** 공지 미리보기 — 줄을 한 칸으로 눌러 앞부분만(NavRow 덧말은 글자 안이라 줄 수 제한이 먹지 않는다 · 2026-11-17 실측). */
const PREVIEW_AT = 80;
function preview(body: string): string | undefined {
  const one = body.replace(/\s+/g, ' ').trim();
  if (!one) return undefined;
  return one.length > PREVIEW_AT ? `${one.slice(0, PREVIEW_AT)}…` : one;
}

/** 오픈소스 라이선스 — 앱에 실린 공개 소프트웨어와 그 라이선스(생성물 · scripts/gen-app-licenses.mjs). */
export function LicensesPage() {
  const tr = useT();
  return (
    <SettingsGroup
      title={tr('이 앱은 아래 공개 소프트웨어를 사용합니다 — {n}개', { n: OSS_LICENSES.length })}
    >
      {/* [2026-11-18] 제 나름의 줄 대신 공용 줄 — 주소가 있으면 이동 줄, 없으면 이름·값 줄. */}
      {OSS_LICENSES.map((x) =>
        x.url ? (
          <NavRow
            key={`${x.name}@${x.version}`}
            label={`${x.name} ${x.version}`}
            hint={x.license}
            onPress={() => void Linking.openURL(x.url!)}
          />
        ) : (
          <Row key={`${x.name}@${x.version}`} label={`${x.name} ${x.version}`} value={x.license} />
        ),
      )}
    </SettingsGroup>
  );
}

/** 사업자 정보 — 사업자등록증의 필수 칸(사용자 지시로 주소 제외). */
export function BusinessPage() {
  const tr = useT();
  return (
    <>
      <SettingsGroup>
        <Row label={tr('상호')} value={BUSINESS.name} />
        <Row label={tr('대표자')} value={BUSINESS.owner} />
        <Row label={tr('사업자등록번호')} value={BUSINESS.bizNo} />
      </SettingsGroup>
      {/* 참고 앱 Imprint 처럼 연락처를 함께 — 누르면 메일·웹으로 */}
      <SettingsGroup>
        {SUPPORT_EMAIL ? (
          <NavRow
            label={tr('문의 메일')}
            hint={SUPPORT_EMAIL}
            onPress={() => void Linking.openURL(`mailto:${SUPPORT_EMAIL}`)}
          />
        ) : null}
        <NavRow
          label={tr('웹사이트')}
          hint={WEB_URL.replace('https://', '')}
          onPress={() => void Linking.openURL(WEB_URL)}
        />
      </SettingsGroup>
    </>
  );
}

/** 버전 정보 — 설치된 앱의 판·빌드(expo-application)와 스토어로 가는 길. */
export function VersionPage() {
  const tr = useT();
  const v = appVersionParts();
  return (
    <>
      <SettingsGroup>
        <Row label={tr('버전')} value={v?.v ?? '—'} />
        <Row label={tr('빌드')} value={v?.b ?? '—'} />
        {/* 배포일 — 판을 낸 날. 값은 AppVersion 옆 상수 한 곳(RELEASE_DATE)이고, 변경 기록 맨 위 날짜와 계약이 묶는다(F19). */}
        <Row label={tr('배포일')} value={RELEASE_DATE} />
      </SettingsGroup>
      <SettingsGroup>
        <NavRow
          label={tr('스토어에서 최신 버전 확인')}
          onPress={() =>
            void Linking.openURL(Platform.OS === 'ios' ? STORE_URL.ios : STORE_URL.android)
          }
        />
      </SettingsGroup>
    </>
  );
}

/**
 * 개인정보·위치정보 처리방침 — 웹 /privacy 와 «같은 원본»을 앱 안에서 그린다 [2026-11-18 사용자 지시 — 「웹을 띄우지 말고 앱 자체 창」].
 * 문장을 새로 짓지 않는다: 동의 항목은 shared/consent, 보관·공개 표는 shared/retention(웹 처리방침·법정 고지와 같은 원본).
 * ⚠️ 웹 페이지(apps/admin-web/app/privacy)는 그대로 둔다 — 위치정보법의 «상시 공개» 자리이고 가입 전 사람도 본다.
 */
export function PrivacyPage() {
  const tr = useT();
  const locale = useLocale();
  return (
    <>
      <SettingsGroup
        title={tr('개인정보·위치정보 처리방침')}
        note={
          locale !== 'ko'
            ? tr('번역본은 참고용이며 법적 효력은 한국어 원문에 있습니다.')
            : undefined
        }
      >
        <BodyText>
          {tr(
            '개정일 {date} · 이 문서는 앱과 웹의 동의 항목과 같은 원본에서 만들어집니다. 동의할 때 본 문장과 여기 적힌 문장은 같습니다.',
            { date: PRIVACY_REVISED },
          )}
        </BodyText>
      </SettingsGroup>
      <SettingsGroup
        title={tr('1. 무엇을 왜 수집하고, 누가 보며, 얼마나 두는가')}
        note={tr(
          '가입·활동 시작 때 동의를 받는 항목 전문입니다. 「필수」는 동의하지 않으면 그 기능을 쓸 수 없는 항목입니다.',
        )}
      >
        {CONSENT_ITEMS.map((c) => (
          <View key={c.key} style={s.block}>
            <ItemTitle>{`${tr(c.label)} · ${c.required ? tr('필수') : tr('선택')}`}</ItemTitle>
            <BodyText>{tr(c.summary)}</BodyText>
            {c.body.map((p) => (
              // 원문의 강조 표시(**…**)는 웹 문서용 — 앱 글에는 기호가 그대로 찍힌다.
              <SubText key={p}>{tr(p).replace(/\*\*/g, '')}</SubText>
            ))}
          </View>
        ))}
      </SettingsGroup>
      <SettingsGroup
        title={tr('2. 보관 기간과 그 뒤')}
        note={tr(
          '기간이 지나면 시스템이 매일 자동으로 익명화·삭제합니다. 사람이 잊어도 규칙은 돕니다. 사고·신고가 있었던 기록은 분쟁 대응을 위해 더 오래 두되, 누구인지는 지우고 무슨 일이 있었는지만 남깁니다.',
        )}
      >
        {retentionRows().map((r) => (
          <View key={r.data} style={s.block}>
            <ItemTitle>{tr(r.data)}</ItemTitle>
            <BodyText>{`${tr(r.keep)} → ${tr(r.then)}`}</BodyText>
            <SubText>{tr(r.why)}</SubText>
          </View>
        ))}
      </SettingsGroup>
      <SettingsGroup
        title={tr('3. 누가 무엇을 언제 볼 수 있는가')}
        note={tr(
          '지금 시스템이 실제로 지키는 경계를 그대로 적은 표입니다. 표에 없는 사람은 볼 수 없습니다.',
        )}
      >
        {disclosureRows().map((r) => (
          <View key={r.who} style={s.block}>
            <ItemTitle>{tr(r.who)}</ItemTitle>
            <BodyText>{tr(r.what)}</BodyText>
            <SubText>{tr(r.when)}</SubText>
          </View>
        ))}
      </SettingsGroup>
      <SettingsGroup
        title={tr('4. 이용자의 권리')}
        note={tr(
          '이 방침은 위치정보의 보호 및 이용 등에 관한 법률과 개인정보 보호법을 따릅니다. 문의는 앱 「더보기 › 문의·의견 보내기」 또는 운영 업체를 통해 할 수 있습니다.',
        )}
      >
        <BodyText>
          {tr(
            '언제든 내 정보의 열람·정정·삭제·처리정지를 요구할 수 있습니다. 앱 「MY › 내 정보·열람 이력」에서 내 증빙과 「누가 내 정보를 봤는지」를 직접 확인할 수 있습니다.',
          )}
        </BodyText>
        <BodyText>
          {tr(
            '탈퇴는 앱 「더보기 › 탈퇴」에서 요청합니다. 활동 중에는 안전을 위해 활동을 끝낸 뒤 처리하며, 요청 후 유예 기간 안에는 취소할 수 있습니다. 남는 것과 지워지는 것은 요청 화면에서 미리 보여 줍니다.',
          )}
        </BodyText>
        <BodyText>
          {tr(
            '제3자(보험사·수사기관 등)에 대한 제공은 법적 근거를 기록한 뒤에만 이루어지며, 그 발급·열람은 전량 기록됩니다.',
          )}
        </BodyText>
      </SettingsGroup>
    </>
  );
}

/** 웹 /privacy 의 REVISED 와 같은 날 — 둘 중 하나를 고치면 함께 고친다(계약 privacy-app-same). */
export const PRIVACY_REVISED = '2026-09-18';

const s = StyleSheet.create({
  block: { paddingVertical: theme.spacing * 2, gap: theme.spacing * 0.5 },
});
