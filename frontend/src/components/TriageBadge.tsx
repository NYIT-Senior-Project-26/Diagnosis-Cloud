import { StyleSheet, Text, View } from 'react-native';

import { colors, fonts, triageTones, TriageTone } from '@/theme';
import { Icon, IconName } from './Icon';

export type TriageLevel = 'self-care' | 'appointment' | 'emergency';

/** Each triage level's banner title, icon and tone (shared with the Profile triage card). */
export const TRIAGE_LEVELS: Record<TriageLevel, { title: string; icon: IconName; tone: TriageTone }> = {
  'self-care': { title: 'Self-care at home', icon: 'check', tone: 'green' },
  appointment: { title: 'Book an appointment', icon: 'calendar', tone: 'yellow' },
  emergency: { title: 'Seek emergency care', icon: 'alert', tone: 'red' },
};

export function TriageBadge({ level }: { level: TriageLevel }) {
  const { title, icon, tone } = TRIAGE_LEVELS[level];
  const { color, background: bg } = triageTones[tone];
  return (
    <View style={[styles.container, { backgroundColor: bg, borderColor: color }]} accessible>
      <View style={[styles.iconCircle, { backgroundColor: color }]}>
        <Icon name={icon} size={24} color={colors.textOnPrimary} />
      </View>
      <View style={styles.text}>
        <Text style={[styles.eyebrow, { color }]}>TRIAGE LEVEL</Text>
        <Text style={[styles.title, { color }]}>{title}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    padding: 16,
    borderWidth: 1,
    borderRadius: 16,
  },
  iconCircle: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  text: { flex: 1, gap: 2 },
  eyebrow: { fontFamily: fonts.semibold, fontSize: 11 },
  title: { fontFamily: fonts.bold, fontSize: 20 },
});
