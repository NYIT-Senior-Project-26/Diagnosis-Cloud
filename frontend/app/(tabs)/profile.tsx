import { StyleSheet, Text, View } from 'react-native';

import { Icon, IconName } from '@/components/Icon';
import { OptionCard } from '@/components/OptionCard';
import { TabPage, TabSection } from '@/components/TabPage';
import { useIntake } from '@/intake/state';
import { URGENCY } from '@/results/urgency';
import { colors, fonts } from '@/theme';

const TONES = {
  green: { color: colors.triageGreen, background: colors.triageGreenBg, icon: 'check' },
  yellow: { color: colors.triageYellow, background: colors.triageYellowBg, icon: 'calendar' },
  red: { color: colors.triageRed, background: colors.triageRedBg, icon: 'alert' },
} satisfies Record<string, { color: string; background: string; icon: IconName }>;

// 4.8 Profile & Settings: only partly built. Still to build from the Figma frame (node 96:1052):
// 1. Profile card: initials, name, "34 · Female · Non-smoker" and an edit button. Age, sex and
//    smoking come from useProfile. Setup doesn't ask for a name; decide whether to add it or drop it.
// 2. Health profile: rows with counts (Allergies, Medications, Ongoing conditions), each
//    opening its setup step (/setup/allergies, /setup/medications, /setup/conditions).
// 3. Preferences: Language (1.8 is hidden in Figma) and Notifications (nothing to send yet).
// 4. Privacy & data: Privacy & consent, Export my data (Export session below), Sign out.
//    The app has no accounts and saves nothing, so "Sign out" needs rethinking (PROGRESS.md, Privacy).
export default function Profile() {
  const { result } = useIntake();
  const urgency = result ? URGENCY[result.urgency] : null;
  const tone = urgency ? TONES[urgency.pill.tone] : null;
  return (
    <TabPage title="Your profile" subtitle="Manage your health details and share your latest symptom check.">
      <TabSection title="Your health">
        <OptionCard
          icon="user"
          title="Edit health profile"
          description="Age, allergies, medications, and ongoing conditions."
          href="/setup/basic"
        />
      </TabSection>

      <TabSection title="This session">
        {urgency && tone ? (
          <OptionCard
            icon={tone.icon}
            title={`Triage level: ${urgency.pill.label}`}
            description={`${result!.next_step}. Tap to see your results.`}
            href="/results"
            accent={tone}
          />
        ) : (
          <OptionCard
            icon="activity"
            title="Triage level"
            description="Finish a symptom check to see your triage level and results here."
            disabled
          />
        )}
        <OptionCard
          icon="book"
          title="Export session"
          description={
            result
              ? 'Share a PDF of your latest symptom check with a doctor.'
              : 'Finish a symptom check to export it as a PDF for your doctor.'
          }
          href="/export"
          disabled={!result}
        />
      </TabSection>

      <View style={styles.privacy}>
        <Icon name="lock" size={14} color={colors.textSecondary} />
        <Text style={styles.privacyText}>Nothing is saved. Closing the app clears your profile and results.</Text>
      </View>
    </TabPage>
  );
}

const styles = StyleSheet.create({
  privacy: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, marginTop: 4 },
  privacyText: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary, flexShrink: 1 },
});
