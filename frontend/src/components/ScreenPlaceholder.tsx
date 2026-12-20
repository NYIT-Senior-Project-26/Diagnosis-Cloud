import { Href, router } from 'expo-router';
import { ReactNode } from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, fonts } from '@/theme';
import { Button } from './Button';

export interface PlaceholderLink {
  label: string;
  href: Href;
  replace?: boolean;
}

interface Props {
  /** A short line under the header, e.g. what the screen is for or that it's coming soon. */
  message?: string;
  links?: PlaceholderLink[];
  children?: ReactNode;
}

/**
 * Simple screen for tabs that haven't been built from their Figma frames yet: an optional
 * message, any content, then buttons. The screen title comes from the header.
 */
export function ScreenPlaceholder({ message, links = [], children }: Props) {
  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <ScrollView contentContainerStyle={styles.container}>
        {message && <Text style={styles.message}>{message}</Text>}
        {children}
        {links.map((link) => (
          <Button
            key={link.label}
            label={link.label}
            onPress={() => (link.replace ? router.replace(link.href) : router.push(link.href))}
          />
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bgSurface },
  container: { paddingTop: 12, paddingHorizontal: 24, paddingBottom: 24, gap: 12 },
  message: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 14 * 1.45, color: colors.textSecondary },
});
