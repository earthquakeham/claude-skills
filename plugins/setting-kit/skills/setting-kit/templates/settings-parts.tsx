// src/components/settings-parts.tsx — 더보기 하위 화면의 «묶음·줄» 부품 다섯 (setting-kit 견본 · P12·P13)
//
// 기준 T 는 이 부품들을 components/ui.tsx 안에 두었다(2026-11-18 · 동의·공지·도움말·법정 고지·처리방침·활동 자격이 전부 이것으로 그린다).
// 프로젝트에 같은 구실의 부품이 있으면 그것을 쓰고 이 파일은 버린다 — 줄 모양이 두 벌이 되면 P12 가 깨진다.
// 바꿔 끼울 이름: `theme`(색·글자·간격 토큰) · `IconChevronRight`(꺾쇠 아이콘) — 프로젝트 것으로.
import { Children, Fragment, isValidElement, type ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { IconChevronRight } from '@tabler/icons-react-native';
import { theme } from '../theme';

export type Tone = 'neutral' | 'block' | 'warn' | 'ok';
const toneColor = (tone: Tone) =>
  tone === 'block'
    ? theme.colors.danger
    : tone === 'warn'
      ? theme.colors.warning
      : tone === 'ok'
        ? theme.colors.success
        : theme.mode.text;

/**
 * 묶음 — 하위 화면은 전부 이것으로 묶는다(P13①).
 * 소제목은 카드 «밖» 위(카드 안 제목은 줄과 같은 무게로 읽혔다) · 줄 사이 실선은 이 부품이 긋는다(손으로 긋지 않는다).
 * 소제목은 줄이 여럿인 묶음에만 — 한 줄짜리는 줄 이름이 곧 제목이다.
 */
export function SettingsGroup({
  title,
  note,
  children,
}: {
  title?: string;
  /** 카드 아래 한 마디(묶음 전체 설명). */
  note?: ReactNode;
  children: ReactNode;
}) {
  // 조건 분기 안의 <>…</> 도 줄마다 가른다 — 펼치지 않으면 묶음 통째가 한 줄이 된다.
  const flat = (n: ReactNode): ReactNode[] =>
    Children.toArray(n).flatMap((c) =>
      isValidElement<{ children?: ReactNode }>(c) && c.type === Fragment
        ? flat(c.props.children)
        : [c],
    );
  const items = flat(children);
  if (items.length === 0) return null;
  return (
    <View style={title ? s.groupTitled : null}>
      {title ? <Text style={s.groupTitle}>{title}</Text> : null}
      <View style={s.groupCard}>
        {items.map((c, i) => (
          <Fragment key={i}>
            {i > 0 ? <SettingSep /> : null}
            {c}
          </Fragment>
        ))}
      </View>
      {note ? <Text style={s.groupNote}>{note}</Text> : null}
    </View>
  );
}

/** 줄 사이 실선 — 묶음이 긋는다. 화면에서 직접 쓰면 두 번 그어진다(T 계약 settings-menu 가 막는다). */
export function SettingSep() {
  return <View style={s.sep} />;
}

function SettingBody({
  label,
  hint,
  note,
  danger = false,
}: {
  label: string;
  hint?: string;
  note?: ReactNode;
  danger?: boolean;
}) {
  return (
    <View style={s.body}>
      <Text style={[s.label, danger ? { color: theme.colors.danger } : null]}>{label}</Text>
      {hint ? <Text style={s.hint}>{hint}</Text> : null}
      {note ? <Text style={s.note}>{note}</Text> : null}
    </View>
  );
}

/**
 * 다른 화면으로 가는 줄 — 이름 · (한 마디) · ›(P12③).
 * ›는 여기서만 그린다 — 글자 ▸·상자 단추를 화면마다 그리면 «누르면 옮겨 간다»는 약속이 깨진다.
 * danger = 되돌리기 어려운 일(로그아웃·탈퇴) — 이름만 빨갛게, 실행 전 확인 창은 부르는 쪽이 띄운다(P12④).
 */
export function NavRow({
  label,
  hint,
  note,
  onPress,
  locked = false,
  danger = false,
}: {
  label: string;
  hint?: string;
  note?: ReactNode;
  onPress: () => void;
  locked?: boolean;
  danger?: boolean;
}) {
  return (
    <Pressable
      onPress={onPress}
      disabled={locked}
      accessibilityRole="link"
      style={[s.navRow, locked ? s.locked : null]}
    >
      <SettingBody label={label} hint={hint} note={note} danger={danger} />
      {locked ? (
        <Text style={s.lockedGo}>—</Text>
      ) : (
        <IconChevronRight size={18} color={theme.mode.textMuted} />
      )}
    </Pressable>
  );
}

/**
 * 이름 ↔ 값 한 줄(P12⑥). tone 은 «값»에만 — 이름까지 물들이면 어느 줄이 문제인지 안 읽힌다.
 * 상태가 있으면 색과 굵기를 함께 준다(밝은 야외에서는 색이 먼저 무너진다). 기본은 중립.
 */
export function Row({ label, value, tone = 'neutral' }: { label: string; value: ReactNode; tone?: Tone }) {
  return (
    <View style={s.row}>
      <Text style={s.rowLabel}>{label}</Text>
      {typeof value === 'string' ? (
        <Text
          style={[
            s.rowValue,
            tone !== 'neutral' && { color: toneColor(tone), fontWeight: '700' as const },
          ]}
        >
          {value}
        </Text>
      ) : (
        value
      )}
    </View>
  );
}

const s = StyleSheet.create({
  groupTitled: { marginTop: theme.spacing * 2 },
  groupTitle: {
    fontSize: theme.fontSize.caption,
    fontWeight: '700',
    color: theme.mode.textMuted,
    marginBottom: theme.spacing * 1.5,
    marginLeft: theme.spacing,
  },
  // 더보기 목록 카드와 같은 안쪽 여백 — 줄이 카드 끝까지 닿고 실선이 줄을 가른다.
  groupCard: {
    backgroundColor: theme.mode.surface2,
    borderRadius: theme.radius.lg,
    borderWidth: 1,
    borderColor: theme.mode.hairline,
    paddingVertical: theme.spacing,
    paddingHorizontal: theme.spacing * 3,
  },
  groupNote: {
    fontSize: theme.fontSize.caption,
    color: theme.mode.textMuted,
    lineHeight: 18,
    marginTop: theme.spacing * 1.5,
    marginHorizontal: theme.spacing,
  },
  sep: { height: 1, backgroundColor: theme.mode.hairline, marginVertical: theme.spacing },
  navRow: {
    minHeight: 44,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: theme.spacing * 2,
    paddingVertical: theme.spacing * 2,
  },
  locked: { opacity: 0.45 },
  lockedGo: { fontSize: theme.fontSize.button, color: theme.mode.textMuted, fontWeight: '700' },
  body: { flex: 1 },
  label: { fontSize: theme.fontSize.body, fontWeight: '600', color: theme.mode.text },
  hint: { fontSize: theme.fontSize.caption, color: theme.mode.textMuted, marginTop: theme.spacing * 0.5 },
  note: { fontSize: theme.fontSize.caption, color: theme.mode.textMuted, marginTop: theme.spacing, lineHeight: 18 },
  // 값이 길면 라벨은 제 폭을 지키고 값이 남은 폭을 받아 두 줄이 된다(한 줄에 밀어 넣으면 잘린다 · T 실측).
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: theme.spacing * 2,
    paddingVertical: theme.spacing,
  },
  rowLabel: { fontSize: theme.fontSize.body, color: theme.mode.textMuted, flexShrink: 0 },
  rowValue: { fontSize: theme.fontSize.body, fontWeight: '600', color: theme.mode.text, flex: 1, textAlign: 'right' },
});
