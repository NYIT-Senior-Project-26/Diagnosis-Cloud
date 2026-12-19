
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { useIntake } from '@/intake/state';
import { colors, fonts } from '@/theme';

type Candidate = {
  product_ndc?: string;
  brand_name?: string | null;
  matched_symptoms?: string[];
  catalog_verified?: boolean;
  safety_screened?: boolean;
  approved_recommendation?: boolean;
  allergy_warning?: boolean;
  safety_screening_attempted?: boolean;
};

export default function Pharmacy() {
  const { otcResult, result } = useIntake();

  if (!result || !otcResult) {
    return (
      <View style={styles.container}>
        <Text style={styles.title}>Pharmacy & OTC</Text>
        <Text style={styles.body}>
          No medication screening results are available.
          Complete a symptom check first.
        </Text>
      </View>
    );
  }

  const blocked =
    result.urgency !== 'self_care' ||
    otcResult.status === 'skipped_due_to_urgency';

  const groups = otcResult.discovery_results ?? [];
  const safety = otcResult.safety_results;

  const allergyScreening = safety?.allergy_and_label_screening as
    | {
        allergy_and_ingredient_warnings?: Array<{
          type?: string;
          product_ndc?: string;
          ingredient?: string;
          product_ndcs?: string[];
        }>;
      }
    | undefined;

  const allergyWarnings =
    allergyScreening?.allergy_and_ingredient_warnings ?? [];

  const ddinter = safety?.ddinter_screening as
    | {
        status?: string;
        result?: {
          database_matches?: Array<{
            product_ndc?: string;
            otc_ingredient?: string;
            prescription_medication?: string;
          }>;
          unresolved_medications?: unknown[];
        } | null;
        error?: string | null;
      }
    | undefined;

  const interactions = ddinter?.result?.database_matches ?? [];
  const unresolved = ddinter?.result?.unresolved_medications ?? [];

  // Hide reported allergy matches before applying the 5-product limit.
  const reportedAllergyNDCs = new Set<string>();

  for (const warning of allergyWarnings) {
    if (warning.type !== 'reported_allergy_match') continue;
    if (warning.product_ndc) {
      reportedAllergyNDCs.add(warning.product_ndc);
    }
    for (const ndc of warning.product_ndcs ?? []) {
      reportedAllergyNDCs.add(ndc);
    }
  }

  const visibleNDCs = new Set<string>();

  // Only show catalog-verified products that reached allergy screening.
  if (allergyScreening) {
    for (const group of groups) {
      for (const item of group.candidates ?? []) {
        const candidate = item as Candidate;
        const ndc = candidate.product_ndc;

        if (!ndc) continue;
        if (candidate.catalog_verified !== true) continue;
        if (candidate.safety_screening_attempted !== true) continue;
        if (candidate.allergy_warning === true) continue;
        if (reportedAllergyNDCs.has(ndc)) continue;
        if (visibleNDCs.has(ndc)) continue;

        visibleNDCs.add(ndc);
        if (visibleNDCs.size === 5) break;
      }
      if (visibleNDCs.size === 5) break;
    }
  }

  const otherAllergyWarnings = allergyWarnings.filter(
    warning => warning.type !== 'reported_allergy_match'
  );

  const visibleInteractions = interactions.filter(
    match => !match.product_ndc || visibleNDCs.has(match.product_ndc)
  );



  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>Pharmacy & OTC</Text>

      <Text style={styles.subtitle}>
        Medication information based on preliminary FDA label matches.
      </Text>

      <View style={styles.warning}>
        <Text style={styles.warningTitle}>
          Important information about these OTC options
        </Text>

        <Text style={styles.body}>
          These OTC options are provided for informational purposes
          only. They have not been confirmed safe or appropriate
          for you. Please consult a pharmacist or qualified
          healthcare professional before using any medication.
        </Text>
      </View>

      {blocked ? (
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>
            Medical assessment needed
          </Text>
          <Text style={styles.body}>
            OTC medication discovery was not performed because
            your assessment indicates that medical attention
            may be needed. Follow the guidance on your results
            screen.
          </Text>
        </View>
      ) : (
        <>
          <Text style={styles.sectionTitle}>
            Preliminary medication matches
          </Text>

          {visibleNDCs.size === 0 && (
            <Text style={styles.body}>
              No allergy-screened medication candidates are available to display.
            </Text>
          )}

          {groups
            .filter(group =>
              (group.candidates ?? []).some(item =>
                visibleNDCs.has((item as Candidate).product_ndc ?? '')
              )
            )
            .map((group, groupIndex) => (
            <View key={groupIndex} style={styles.card}>
              <Text style={styles.symptom}>
                Symptom: {group.symptom}
              </Text>

              {(group.candidates ?? []).length === 0 ? (
                <Text style={styles.body}>
                  No candidates found for this symptom.
                </Text>
              ) : (
                (group.candidates ?? [])
                  .filter(item =>
                    visibleNDCs.has((item as Candidate).product_ndc ?? '')
                  )
                  .map((item, index) => {
                  const candidate = item as Candidate;

                  return (
                    <View key={index} style={styles.medicine}>
                      <Text style={styles.medicineName}>
                        {candidate.brand_name || 'Unnamed OTC product'}
                      </Text>

{allergyWarnings.some(
 (warning) =>
    warning.type === 'reported_allergy_match' &&
    warning.product_ndc === candidate.product_ndc
) && (
  <View style={styles.warning}>
    <Text style={styles.warningTitle}>
      Reported allergy match — do not select this product
    </Text>
    <Text style={styles.body}>
      An ingredient in this product matches a reported allergy.
      This requires review by a qualified healthcare professional.
    </Text>
  </View>
)}


                      <Text style={styles.body}>
                        Product NDC: {candidate.product_ndc || 'Unknown'}
                      </Text>

                      <Text style={styles.body}>
                        Matched symptoms: {
                          candidate.matched_symptoms?.join(', ') || 'Not specified'
                        }
                      </Text>


                    </View>
                  );
                })
              )}
            </View>
          ))}

{otherAllergyWarnings.length > 0 && (
  <View style={styles.warning}>
    <Text style={styles.warningTitle}>
      Allergy and ingredient warnings
    </Text>

    {otherAllergyWarnings.map((warning, index) => (
      <Text key={index} style={styles.body}>
        {warning.type === 'reported_allergy_match'
          ? 'Reported allergy match'
          : warning.type === 'duplicate_active_ingredient'
            ? 'Shared ingredient across alternative products'
            : 'Ingredient warning'}
        {warning.ingredient ? `: ${warning.ingredient}` : ''}
        {warning.product_ndc ? ` (Product ${warning.product_ndc})` : ''}
        {warning.product_ndcs?.length
          ? ` (Products ${warning.product_ndcs.join(', ')})`
          : ''}
      </Text>
    ))}
  </View>
)}

{visibleInteractions.length > 0 && (
  <View style={styles.warning}>
    <Text style={styles.warningTitle}>
      Possible drug interactions
    </Text>

    {visibleInteractions.map((match, index) => (
      <Text key={index} style={styles.body}>
        {match.otc_ingredient || 'OTC ingredient'}
        {' + '}
        {match.prescription_medication || 'Reported medication'}
        {match.product_ndc ? ` (Product ${match.product_ndc})` : ''}
        {' — interaction record found; requires review.'}
      </Text>
    ))}
  </View>
)}

{unresolved.length > 0 && (
  <View style={styles.warning}>
    <Text style={styles.warningTitle}>
      Some medications could not be verified
    </Text>
    <Text style={styles.body}>
      {unresolved.length} medication entries could not be reliably
      identified. Interaction screening is incomplete.
    </Text>
  </View>
)}

{ddinter?.error && (
  <View style={styles.warning}>
    <Text style={styles.warningTitle}>
      Interaction screening unavailable
    </Text>
    <Text style={styles.body}>{ddinter.error}</Text>
  </View>
)}


          <Text style={styles.sectionTitle}>
            Medication safety screening
          </Text>

          <View style={styles.card}>
            <Text style={styles.body}>
              Screening status: {safety?.screening_status || 'Unavailable'}
            </Text>

            <Text style={styles.body}>
              Current medications checked: {
                safety?.current_medications_provided ?? 0
              }
            </Text>

            <Text style={styles.body}>
              Allergies provided: {safety?.allergies_provided ?? 0}
            </Text>

            <Text style={styles.status}>
              Interaction clearance has not been established.
            </Text>

            {safety?.message && (
              <Text style={styles.body}>{safety.message}</Text>
            )}
          </View>
        </>
      )}

      <View style={styles.warning}>
        <Text style={styles.warningTitle}>
          Professional review required
        </Text>
        <Text style={styles.body}>
          {otcResult.message ||
            'Medication discovery and screening do not establish clinical safety.'}
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 24,
    paddingBottom: 48,
    gap: 16,
    backgroundColor: colors.bgCanvas,
    flexGrow: 1,
  },
  title: {
    fontFamily: fonts.bold,
    fontSize: 24,
    color: colors.textPrimary,
  },
  subtitle: {
    fontFamily: fonts.regular,
    fontSize: 14,
    color: colors.textSecondary,
  },
  sectionTitle: {
    fontFamily: fonts.bold,
    fontSize: 18,
    color: colors.textPrimary,
  },
  card: {
    padding: 16,
    borderRadius: 12,
    backgroundColor: colors.bgCanvas,
    borderWidth: 1,
    borderColor: '#D9DDE3',
    gap: 10,
  },
  warning: {
    backgroundColor: colors.triageYellowBg,
    borderRadius: 12,
    padding: 16,
    gap: 8,
  },
  warningTitle: {
    fontFamily: fonts.bold,
    fontSize: 15,
    color: colors.textPrimary,
  },
  body: {
    fontFamily: fonts.regular,
    fontSize: 14,
    lineHeight: 21,
    color: colors.textSecondary,
  },
  symptom: {
    fontFamily: fonts.semibold,
    fontSize: 15,
    color: colors.textPrimary,
  },
  medicine: {
    paddingVertical: 12,
    gap: 6,
  },
  medicineName: {
    fontFamily: fonts.bold,
    fontSize: 16,
    color: colors.textPrimary,
  },
  status: {
    fontFamily: fonts.semibold,
    fontSize: 13,
    color: colors.textPrimary,
  },
});
