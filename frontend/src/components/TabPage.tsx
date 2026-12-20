import { ReactNode } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, fonts } from '@/theme';

/**
 * Body of a tab screen (Chat, Profile): a title and subtitle, then content. The tab name is
 * already in the header, so the title says what the page is for instead of repeating it.
 */
export function TabPage({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.header}>
          <Text style={styles.title}>{title}</Text>
          {subtitle && <Text style={styles.subtitle}>{subtitle}</Text>}
        </View>
        {children}
      </ScrollView>
    </SafeAreaView>
  );
}

/** A heading and the cards under it. */
export function TabSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.section}>
      <Text style={styles.sectionTitle}>{title}</Text>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bgSurface },
  content: { paddingTop: 12, paddingHorizontal: 24, paddingBottom: 24, gap: 16 },
  header: { gap: 6 },
  title: { fontFamily: fonts.bold, fontSize: 24, lineHeight: 30, color: colors.textPrimary },
  subtitle: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 14 * 1.45, color: colors.textSecondary },
  section: { gap: 10, marginTop: 4 },
  sectionTitle: { fontFamily: fonts.bold, fontSize: 18, color: colors.textPrimary },
});
