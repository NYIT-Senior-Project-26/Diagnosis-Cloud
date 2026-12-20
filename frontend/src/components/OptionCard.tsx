import { Href, router } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { card, colors, fonts } from '@/theme';
import { Icon, IconName } from './Icon';

interface Props {
  icon: IconName;
  title: string;
  description: string;
  /** Where the card goes. Use onPress instead for anything else. */
  href?: Href;
  onPress?: () => void;
  disabled?: boolean;
  /** Colors the icon circle and border, e.g. with a triage level's colors. */
  accent?: { color: string; background: string };
}

/**
 * Tappable card with an icon, a title, a line of description and a chevron, used for choices
 * that open another screen (2.2, the Chat and Profile tabs).
 */
export function OptionCard({ icon, title, description, href, onPress, disabled = false, accent }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityHint={description}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress ?? (() => href && router.push(href))}
      style={({ pressed }) => [
        styles.option,
        accent && { borderColor: accent.color, backgroundColor: accent.background },
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      <View style={[styles.icon, accent && { backgroundColor: accent.color }]}>
        <Icon name={icon} size={20} color={accent ? colors.textOnPrimary : colors.brandPrimary} />
      </View>
      <View style={styles.text}>
        <Text style={styles.title}>{title}</Text>
        <Text style={styles.description}>{description}</Text>
      </View>
      {!disabled && <Icon name="chevron-right" size={18} color={colors.textSecondary} />}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  option: { ...card, flexDirection: 'row', alignItems: 'center', gap: 12 },
  pressed: { borderColor: colors.brandPrimary, backgroundColor: colors.bgCanvas },
  disabled: { opacity: 0.55 },
  icon: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.brandPrimaryLight,
  },
  text: { flex: 1, gap: 2 },
  title: { fontFamily: fonts.semibold, fontSize: 15, color: colors.textPrimary },
  description: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 13 * 1.4, color: colors.textSecondary },
});
