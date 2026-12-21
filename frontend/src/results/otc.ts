// Turns the OTC screening result from /combined/predict (backend/otc_module) into what
// 3.5 Pharmacy & OTC shows. The backend marks every product "not clinically cleared";
// nothing here makes a product safer than that.
import { OTCResult, PredictionResult } from '@/api/client';

/** Most products shown at once. They're taken one per symptom, round by round, in the order the
 * symptoms were reported (the backend's screening order), so each symptom is represented. */
export const MAX_PRODUCTS = 5;

export interface OTCProduct {
  ndc: string;
  name: string;
  /** The person's symptom categories this product was found for, e.g. "headache". */
  matchedSymptoms: string[];
  combination: boolean;
}

export interface OTCInteraction {
  ndc: string;
  ingredient: string;
  medication: string;
}

export interface OTCLabelWarning {
  ndc: string;
  medication: string;
  message: string;
}

export type OTCView =
  /** Not self-care, or the backend found red flags / a wound that needs assessment. */
  | { kind: 'assessment'; message: string | null }
  /** Screening failed, or the FDA or catalog lookup failed (e.g. Supabase keys not set). */
  | { kind: 'unavailable' }
  | {
      kind: 'products';
      products: OTCProduct[];
      interactions: OTCInteraction[];
      labelWarnings: OTCLabelWarning[];
      /** Active ingredients found in more than one of the shown products. */
      sharedIngredients: string[];
      /** Medications that couldn't be identified, so interaction screening is incomplete. */
      unresolvedMedications: number;
      interactionCheckFailed: boolean;
      medicationsChecked: number;
      allergiesChecked: number;
    };

interface Candidate {
  product_ndc?: string;
  brand_name?: string | null;
  matched_symptoms?: string[];
  /** Every searched symptom whose results include this product (backend otc_selection.py). */
  covers_symptoms?: string[];
  catalog_verified?: boolean;
  safety_screening_attempted?: boolean;
  allergy_warning?: boolean;
  combination_product?: boolean | null;
}

interface IngredientWarning {
  type?: string;
  product_ndc?: string;
  product_ndcs?: string[];
  ingredient?: string;
}

interface LabelWarning {
  product_ndc?: string;
  current_medication?: string;
  message?: string;
}

interface AllergyAndLabelScreening {
  allergy_and_ingredient_warnings?: IngredientWarning[];
  documented_interaction_warnings?: LabelWarning[];
}

interface DDInterScreening {
  result?: {
    database_matches?: { product_ndc?: string; otc_ingredient?: string; prescription_medication?: string }[];
    unresolved_medications?: unknown[];
  } | null;
  error?: string | null;
}

// skipped_age_assessment: the person is under 2, so no OTC products are suggested.
const ASSESSMENT_STATUSES = ['skipped_due_to_urgency', 'skipped_emergency', 'skipped_wound_assessment', 'skipped_age_assessment'];

export function otcView(result: PredictionResult, otc: OTCResult): OTCView {
  if (result.urgency !== 'self_care' || ASSESSMENT_STATUSES.includes(otc.status ?? otc.catalog_status ?? '')) {
    return { kind: 'assessment', message: otc.status === 'skipped_due_to_urgency' ? null : (otc.message ?? null) };
  }

  const safety = otc.safety_results;
  const screening = (safety?.allergy_and_label_screening ?? {}) as AllergyAndLabelScreening;
  const ingredientWarnings = screening.allergy_and_ingredient_warnings ?? [];
  const ddinter = (safety?.ddinter_screening ?? {}) as DDInterScreening;

  // Products with an ingredient matching a reported allergy are never shown.
  const allergyNDCs = new Set<string>();
  for (const w of ingredientWarnings) {
    if (w.type !== 'reported_allergy_match') continue;
    if (w.product_ndc) allergyNDCs.add(w.product_ndc);
    for (const ndc of w.product_ndcs ?? []) allergyNDCs.add(ndc);
  }

  // Only catalog-verified products that went through allergy screening, in the backend's
  // screening order: every symptom gets a turn and single-ingredient products come first.
  const candidates = new Map<string, Candidate>();
  for (const group of otc.discovery_results ?? []) {
    for (const item of group.candidates as Candidate[]) {
      if (item.product_ndc && !candidates.has(item.product_ndc)) candidates.set(item.product_ndc, item);
    }
  }
  const order = otc.products_submitted_for_screening ?? [...candidates.keys()];
  const products: OTCProduct[] = [];
  const seen = new Set<string>();
  if (safety) {
    for (const ndc of order) {
      const item = candidates.get(ndc);
      if (!item || seen.has(ndc) || allergyNDCs.has(ndc)) continue;
      if (item.catalog_verified !== true || item.safety_screening_attempted !== true || item.allergy_warning) continue;
      seen.add(ndc);
      products.push({
        ndc,
        name: item.brand_name?.trim() || 'OTC product',
        matchedSymptoms: item.covers_symptoms ?? item.matched_symptoms ?? [],
        combination: item.combination_product === true,
      });
      if (products.length === MAX_PRODUCTS) break;
    }
  }

  const lookupFailed =
    otc.status === 'unavailable' || otc.catalog_status === 'lookup_failed' || otc.discovery_status === 'fda_lookup_failed';
  if (products.length === 0 && lookupFailed) return { kind: 'unavailable' };

  const shown = (ndc?: string) => !ndc || seen.has(ndc);

  const interactions = (ddinter.result?.database_matches ?? [])
    .filter((m) => shown(m.product_ndc))
    .map((m) => ({
      ndc: m.product_ndc ?? '',
      ingredient: m.otc_ingredient || 'An ingredient',
      medication: m.prescription_medication || 'a medication you take',
    }));

  const labelWarnings = (screening.documented_interaction_warnings ?? [])
    .filter((w) => shown(w.product_ndc) && w.message)
    .map((w) => ({ ndc: w.product_ndc ?? '', medication: w.current_medication ?? '', message: w.message ?? '' }));

  const sharedIngredients = ingredientWarnings
    .filter((w) => w.type === 'duplicate_active_ingredient' && w.ingredient)
    .filter((w) => (w.product_ndcs ?? []).filter((ndc) => seen.has(ndc)).length > 1)
    .map((w) => w.ingredient as string);

  return {
    kind: 'products',
    products,
    interactions,
    labelWarnings,
    sharedIngredients: [...new Set(sharedIngredients)],
    unresolvedMedications: ddinter.result?.unresolved_medications?.length ?? 0,
    interactionCheckFailed: Boolean(ddinter.error),
    medicationsChecked: safety?.current_medications_provided ?? 0,
    allergiesChecked: safety?.allergies_provided ?? 0,
  };
}

/** "headache" -> "Headache" */
export function capitalize(text: string) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** The product's label on DailyMed (U.S. National Library of Medicine). */
export function dailyMedUrl(ndc: string) {
  return `https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query=${encodeURIComponent(ndc)}`;
}
