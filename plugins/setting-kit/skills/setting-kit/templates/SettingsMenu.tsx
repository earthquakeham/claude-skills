// apps/activity-app/src/components/SettingsMenu.tsx — 설정 첫 화면의 목록 [2026-11-17 사용자 지시]
//
// 참고 앱(More)의 «구조»만 따른다 — 묶음마다 한 카드 · 줄 = 아이콘 + 이름(+ 아래 한 마디) + › · 묶음 사이는 빈 자리.
// 색·글자·모서리는 우리 토큰 그대로(사용자 결정 «구조만 모방»). 무엇을 그리나는 settings-menu.ts 가 정한다.
import {
  IconBrandInstagram,
  IconBrandTiktok,
  IconBuildingStore,
  IconChecklist,
  IconChevronLeft,
  IconChevronRight,
  IconCode,
  IconDeviceMobile,
  IconFileCertificate,
  IconHelpCircle,
  IconId,
  IconInfoCircle,
  IconLock,
  IconMail,
  IconScale,
  IconSchool,
  IconShieldCheck,
  IconSpeakerphone,
  IconTool,
  IconTrophy,
  IconUser,
  IconUserX,
} from '@tabler/icons-react-native';
import type { ComponentType } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useT } from '../i18n';
import type { MenuGroup, MenuIcon, MenuKey, MenuRow } from '../settings-menu';
import { theme } from '../theme';
import { BodyText, Card, SettingSep } from './ui';

const ICON: Record<MenuIcon, ComponentType<{ size?: number; color?: string }>> = {
  trophy: IconTrophy,
  user: IconUser,
  shield: IconShieldCheck,
  file: IconFileCertificate,
  building: IconBuildingStore,
  help: IconHelpCircle,
  speaker: IconSpeakerphone,
  mail: IconMail,
  instagram: IconBrandInstagram,
  tiktok: IconBrandTiktok,
  scale: IconScale,
  lock: IconLock,
  check: IconChecklist,
  id: IconId,
  code: IconCode,
  info: IconInfoCircle,
  // [2026-11-17 점검] 버전 = «이 앱(폰)» · 탈퇴 = «계정 지우기» — 종전 겹친 네모·나가기 모양은 뜻이 안 읽히거나 로그아웃과 헷갈렸다.
  version: IconDeviceMobile,
  tool: IconTool,
  withdraw: IconUserX,
  practice: IconSchool,
};

const ICON_SIZE = theme.fontSize.cardTitle + 4;

export function SettingsMenu({
  groups,
  sub,
  alert,
  labelOf,
  onPress,
}: {
  groups: MenuGroup[];
  /** 줄 아래 한 마디(지금 상태) — 없으면 줄이 한 줄이다. 이미 번역된 말. */
  sub: Partial<Record<MenuKey, string | null>>;
  /** 손볼 것이 있는 줄 — 한 마디를 경고색으로. */
  alert: Partial<Record<MenuKey, boolean>>;
  /** 이름을 서비스마다 바꿔야 하는 줄(업체 운영 등). 없으면 표의 이름. */
  labelOf?: (r: MenuRow) => string | null;
  onPress: (r: MenuRow) => void;
}) {
  const tr = useT();
  return (
    <View style={s.groups}>
      {groups.map((g) => (
        <Card key={g.key} style={s.card}>
          {g.rows.map((r, i) => {
            const Icon = ICON[r.icon];
            const label = labelOf?.(r) ?? tr(r.label);
            const note = sub[r.key] ?? null;
            const color = r.danger ? theme.colors.danger : theme.mode.text;
            return (
              <View key={r.key}>
                {i > 0 ? <SettingSep /> : null}
                <Pressable
                  onPress={() => onPress(r)}
                  accessibilityRole={r.kind === 'link' ? 'link' : 'button'}
                  accessibilityLabel={[label, note].filter(Boolean).join(' · ')}
                  style={({ pressed }) => [s.row, pressed ? s.pressed : null]}
                >
                  <Icon
                    size={ICON_SIZE}
                    color={r.danger ? theme.colors.danger : theme.mode.textMuted}
                  />
                  <View style={s.body}>
                    <Text style={[s.label, { color }]}>{label}</Text>
                    {note && alert[r.key] ? (
                      <Text style={s.noteAlert} numberOfLines={1}>
                        {note}
                      </Text>
                    ) : note ? (
                      <BodyText lines={1}>{note}</BodyText>
                    ) : null}
                  </View>
                  <IconChevronRight size={ICON_SIZE - 6} color={theme.mode.textMuted} />
                </Pressable>
              </View>
            );
          })}
        </Card>
      ))}
    </View>
  );
}

/** 하위 화면 맨 위 «‹ 더보기» — 안드로이드 뒤로 단추와 같은 일을 한다(SettingsScreen 이 BackHandler 를 함께 단다). */
/**
 * 하위 화면 머리 — «‹ 계정» 한 줄이 곧 페이지 제목이다 [2026-11-17 사용자 지적 「정돈되지 않고 한눈에 보기 어렵다」].
 * 종전엔 「‹ 더보기」 아래 카드 머리(∨ 계정 · 요약)가 또 있어 제목이 두 번이었다.
 */
export function SettingsBackBar({ title, onBack }: { title: string; onBack: () => void }) {
  const tr = useT();
  return (
    <Pressable
      onPress={onBack}
      accessibilityRole="button"
      accessibilityLabel={tr('더보기로 돌아가기')}
      style={s.back}
      hitSlop={theme.spacing * 2}
    >
      <IconChevronLeft size={theme.fontSize.heading + 4} color={theme.colors.link} />
      {/* i18n-ok: 부르는 쪽이 번역한 페이지 이름 */}
      <Text style={s.backText}>{title}</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  groups: { gap: theme.spacing * 3 },
  card: { paddingVertical: 0, paddingHorizontal: theme.spacing * 3, gap: 0 },
  row: {
    minHeight: theme.size.touchMin + theme.spacing * 2,
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing * 3,
    paddingVertical: theme.spacing * 2,
  },
  pressed: { opacity: 0.6 },
  body: { flex: 1, gap: theme.spacing * 0.5 },
  label: { fontSize: theme.fontSize.body, fontWeight: '600' },
  noteAlert: { fontSize: theme.fontSize.caption, color: theme.colors.warning },
  back: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    minHeight: theme.size.touchMin,
    gap: theme.spacing,
  },
  // 전체 화면 머리(FlowHeader)와 같은 크기 — 화면 제목은 heading 하나다(2026-11-18 사용자 지적 «상부 디자인 통일»).
  backText: { fontSize: theme.fontSize.heading, color: theme.mode.text, fontWeight: '800' },
});
