import { router } from 'expo-router';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import { Button } from '@/components/Button';
import { Icon } from '@/components/Icon';
import { useIntake } from '@/intake/state';
import { useProfile } from '@/profile/state';
import { Body, BulletList, Disclaimer, NoResult, Notice, Pill, ResultsLayout, Section, resultStyles } from '@/results/components';
import { capitalize, dailyMedUrl, OTCProduct, otcView } from '@/results/otc';
import { MapsSearchButton } from '@/results/PlacesList';
import { card, colors, fonts } from '@/theme';

const DISCLAIMER =
  'These products were found by matching your symptoms to FDA drug labels. They have not been checked by a ' +
  'pharmacist or doctor and are not a recommendation. Screening for allergies and interactions is incomplete.';

// 3.5 Pharmacy & OTC: over-the-counter products from the OTC screening that runs with
// self-care results (backend/otc_module). The Figma frame's map, opening hours and prices
// aren't built; "Search in Maps" finds a pharmacy instead.
export default function Pharmacy() {
  const { result, otcResult } = useIntake();
  const { profile } = useProfile();
  const profileAge = profile.age ? Number(profile.age) : null;
  if (!result || !otcResult) return <NoResult />;

  const view = otcView(result, otcResult);
  const footer = <MapsSearchButton query="Pharmacy" />;

  if (view.kind === 'assessment') {
    return (
      <ResultsLayout footer={footer}>
        <Header />
        <Section title="Talk to a doctor or pharmacist first" tone="warning">
          <Body>
            {view.message ??
              'Your result suggests your symptoms should be checked by a professional, so we haven’t looked up any over-the-counter products.'}
          </Body>
        </Section>
        <Button label="Back to my result" variant="neutral" onPress={() => router.back()} />
      </ResultsLayout>
    );
  }

  if (view.kind === 'unavailable') {
    return (
      <ResultsLayout footer={footer}>
        <Header />
        <Section title="We couldn’t check OTC options right now">
          <Body>A pharmacist can suggest something for your symptoms and check it against your medications.</Body>
        </Section>
      </ResultsLayout>
    );
  }

  const hasWarnings =
    view.interactions.length > 0 ||
    view.labelWarnings.length > 0 ||
    view.sharedIngredients.length > 0 ||
    view.unresolvedMedications > 0 ||
    view.interactionCheckFailed;

  return (
    <ResultsLayout footer={footer}>
      <Header />

      <Section title="Ask a pharmacist before taking any of these" tone="warning">
        <Body>
          They can check the dose, your other medications and anything else that matters for you. Don’t take more
          than one of these at a time unless a pharmacist says it’s OK.
        </Body>
      </Section>

      {view.products.length === 0 ? (
        <Section title="No matching products">
          <Body>We didn’t find an over-the-counter product for your symptoms that passed screening. A pharmacist can help.</Body>
        </Section>
      ) : (
        <>
          <Text style={resultStyles.sectionTitle}>Matching products</Text>
          {view.products.map((p) => (
            <ProductCard
              key={p.ndc}
              product={p}
              warning={[...view.interactions, ...view.labelWarnings].some((w) => w.ndc === p.ndc)}
            />
          ))}
        </>
      )}


      {hasWarnings && (
        <Section title="Warnings" tone="warning">
          <BulletList
            color={colors.triageYellow}
            items={unique([
              ...view.interactions.map(
                (i) => `${capitalize(i.ingredient)} may interact with ${i.medication}, which you take.`,
              ),
              ...view.labelWarnings.map((w) => w.message),
              ...view.sharedIngredients.map(
                (name) => `${capitalize(name)} is in more than one of these products. Don’t take them together.`,
              ),
              ...(view.unresolvedMedications > 0
                ? [
                    `We couldn’t identify ${view.unresolvedMedications === 1 ? 'one of your medications' : `${view.unresolvedMedications} of your medications`}, so interactions with ${view.unresolvedMedications === 1 ? 'it' : 'them'} weren’t checked.`,
                  ]
                : []),
              ...(view.interactionCheckFailed ? ['The drug interaction check couldn’t be completed.'] : []),
            ])}
          />
        </Section>
      )}

      <ScreeningSummary medications={view.medicationsChecked} allergies={view.allergiesChecked} age={profileAge} />
      <Disclaimer text={DISCLAIMER} />
    </ResultsLayout>
  );
}

/** BulletList keys rows by their text. */
function unique(items: string[]) {
  return [...new Set(items)];
}

function Header() {
  return (
    <View style={styles.header}>
      <Text style={resultStyles.title}>Over-the-counter options</Text>
      <Text style={resultStyles.subtitle}>Products whose FDA label mentions your symptoms.</Text>
    </View>
  );
}

function ProductCard({ product: p, warning }: { product: OTCProduct; warning: boolean }) {
  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={styles.icon}>
          <Icon name="pill-16" size={16} color={colors.brandPrimary} />
        </View>
        <View style={styles.cardText}>
          <Text style={styles.name}>{p.name}</Text>
          <Text style={styles.detail}>NDC {p.ndc}</Text>
        </View>
      </View>
      {(p.matchedSymptoms.length > 0 || p.combination || warning) && (
        <View style={styles.pills}>
          {warning && <Pill label="See warnings below" tone="red" />}
          {p.matchedSymptoms.map((s) => (
            <Pill key={s} label={`For ${s}`} tone="green" check />
          ))}
          {p.combination && <Pill label="Several active ingredients" tone="yellow" />}
        </View>
      )}
      <Pressable accessibilityRole="link" hitSlop={8} onPress={() => Linking.openURL(dailyMedUrl(p.ndc))} style={styles.link}>
        <Text style={styles.linkText}>Read the label on DailyMed</Text>
        <Icon name="chevron-right" size={14} color={colors.brandPrimary} />
      </Pressable>
    </View>
  );
}

function ScreeningSummary({ medications, allergies, age }: { medications: number; allergies: number; age: number | null }) {
  const count = (n: number, one: string, many: string) => (n === 1 ? `1 ${one}` : `${n} ${many}`);
  return (
    <Notice icon="shield">
        {age !== null
          ? `OTC options were filtered using available label age information for age ${age}. This does not confirm that the products are appropriate for you. `
          : 'Add your age to your profile before viewing OTC products. '}
        {age !== null && age >= 65
          ? 'Adults aged 65 and older may need additional medication precautions. Ask a pharmacist or clinician to review these options. '
          : ''}
        {allergies > 0 ? `Checked against ${count(allergies, 'allergy', 'allergies')} in your profile; products with a matching ingredient aren’t shown. ` : 'No allergies in your profile to check. '}
        {medications > 0
          ? `Checked for known interactions with ${count(medications, 'medication', 'medications')}.`
          : 'No medications in your profile to check for interactions.'}
    </Notice>
  );
}

const styles = StyleSheet.create({
  header: { gap: 6 },
  card: { ...card, gap: 12 },
  cardHeader: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  icon: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.brandPrimaryLight,
  },
  cardText: { flex: 1, gap: 2 },
  name: { fontFamily: fonts.semibold, fontSize: 15, color: colors.textPrimary },
  detail: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary },
  pills: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  link: { flexDirection: 'row', alignItems: 'center', gap: 4, alignSelf: 'flex-start' },
  linkText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.brandPrimary },
});
