import Constants from 'expo-constants';

// EXPO_PUBLIC_API_URL from the repo-root .env, passed in by app.config.js
const API_URL = (Constants.expoConfig?.extra?.apiUrl as string | undefined) ?? 'http://localhost:8000/api/v1';

/** The three triage levels. See a doctor covers both "in a day or two" and "today at urgent care";
 * `next_step` and `recommended_specialty` say which. */
export type Urgency = 'self_care' | 'see_doctor' | 'emergency';

export interface SymptomInput {
  symptoms: string[];
  /** Follow-up question id → selected options, e.g. `{ fever: ['Yes'] }`. */
  follow_up_answers?: Record<string, string[]>;
  age?: number;
  sex?: 'male' | 'female' | 'other';
  duration_days?: number;
  notes?: string;
  profile?: PatientProfile;
}

/** The health profile as the backend's shared models (backend/shared/patient.py). */
export interface PatientProfile {
  blood_pressure?: 'high' | 'normal' | 'low' | 'not sure';
  smoking_status?: 'never' | 'former' | 'current';
  /** Complete entries, e.g. from the medication chat. */
  medications: Medication[];
  /** Typed during setup with no dose or frequency. */
  medication_names: string[];
  allergies: {
    allergen: string;
    category: 'medication' | 'food' | 'environmental' | 'insect' | 'latex' | 'other';
  }[];
  conditions: { name: string }[];
}

export interface Condition {
  name: string;
  likelihood: 'low' | 'medium' | 'high';
  /** One sentence on what the condition is. */
  description: string;
  /** Reported symptoms that fit it, as short labels ("Fever", "No cough"). */
  matching_symptoms: string[];
  /** Why it fits this person's answers ("Why this match"). */
  rationale: string;
}

/** Condition details and treatment options (3.6), from MedlinePlus. Empty sections are hidden. */
export interface ConditionDetail {
  overview: string;
  symptoms: { label: string; reported: boolean }[];
  symptoms_note: string;
  how_common: { value: string; label: string }[];
  how_common_note: string;
  risk_factors: string[];
  tests: { name: string; timing: string; description: string }[];
  treatment: string;
  treatment_points: string[];
  allergy_warning: string;
  at_home_care: string[];
  timeline: { when: string; what: string }[];
  timeline_note: string;
  get_help: string[];
  source_title: string;
  source_url: string;
}

/** One condition ranked by the ML model, before Claude's analysis. */
export interface ModelCandidate {
  name: string;
  probability: number;
  /** probability as 0–100 */
  match_score: number;
}

export interface PredictionResult {
  conditions: Condition[];
  urgency: Urgency;
  /** Headline for "What to do next", e.g. "See a doctor within 24–48 hours". */
  next_step: string;
  recommended_specialty: string;
  advice: string;
  /** Self-care only: "See a doctor if you notice". */
  warning_signs: string[];
  disclaimer: string;
  /** The ML model's ranking; empty when no symptom matched the dataset or the model isn't trained. */
  model_candidates: ModelCandidate[];
  /** Dataset symptoms the model's ranking is based on, e.g. `skin_rash`. */
  model_symptoms: string[];
  /** Reported symptoms the model never saw; Claude assessed them on its own. */
  unmatched_symptoms: string[];
  /** Emergency rules that fired. When not empty, urgency is always "emergency". */
  red_flags: RedFlagMatch[];
}

/** OTC research results returned by the combined prediction API. */

export interface OTCDiscoveryResult {
  symptom: string;
  discovery_status: string;
  candidates: unknown[];
}

export interface OTCSafetyResults {
  products_requested: unknown[];
  allergies_provided: number;
  current_medications_provided: number;
  allergy_and_label_screening: Record<string, unknown>;
  ddinter_screening: Record<string, unknown>;
  screening_status: string;
  interaction_clearance: boolean;
  requires_professional_review: boolean;
  message: string;
}

export interface OTCResult {
  discovery_status?: string;
  catalog_status?: string;
  discovery_results?: OTCDiscoveryResult[];
  /** NDCs sent to safety screening, in display order: every symptom gets a turn, single-ingredient first. */
  products_submitted_for_screening?: string[];
  safety_results?: OTCSafetyResults;
  approved_recommendations?: unknown[];
  clinical_clearance: boolean;
  requires_professional_review: boolean;
  message?: string;
  status?: string;
  urgency?: Urgency;
}

/** Response from POST /combined/predict. */
export interface CombinedPredictionResult {
  prediction: PredictionResult;
  otc: OTCResult;
}



/** A clinician or clinic from the NPI Registry (backend /providers/search). */
export interface Provider {
  npi: string;
  /** "Marcella Allen", or a clinic name. */
  name: string;
  /** As registered, e.g. "MD", "M.D.", "FNP-BC". */
  credential: string | null;
  is_organization: boolean;
  sex: 'female' | 'male' | null;
  /** e.g. "Family Medicine", "Urgent Care". */
  specialty: string;
  address: string;
  zip: string;
  phone: string | null;
  /** When the registry record was last updated, "YYYY-MM-DD". Breaks ties in distance, newest first. */
  last_updated: string | null;
  /** Miles from the searched ZIP, between ZIP code centers (0 in the same ZIP); null if unknown. */
  distance_miles: number | null;
}

/** From the provider's Google Places listing at the same address (backend /providers/listing). */
export interface ProviderListing {
  website: string | null;
  permanently_closed: boolean;
}

/** How many providers Find care (3.3) and the doctor PDF (4.4) show. */
export const TOP_PROVIDERS = 6;

export interface ProviderSearch {
  /** What was searched, e.g. "Primary care". */
  specialty: string;
  /** False when the recommended specialty wasn't recognized and primary care was searched. */
  specialty_matched: boolean;
  /** "nearby" when the ZIP had few results and nearby ZIP codes were included. */
  area: 'zip' | 'nearby';
  providers: Provider[];
}

/** A place from Google Places (backend /providers/nearby). Fields may be missing. */
export interface Place {
  id: string;
  displayName?: { text: string };
  formattedAddress?: string;
  location?: { latitude: number; longitude: number };
  rating?: number;
  userRatingCount?: number;
  nationalPhoneNumber?: string;
  websiteUri?: string;
  /** e.g. "Doctor", "Medical clinic", "Pharmacy". */
  primaryTypeDisplayName?: { text: string };
  /** Missing when Google doesn't know the hours. */
  currentOpeningHours?: { openNow?: boolean };
}

// Intake chatbots (POST /chat/symptoms, /chat/medications). The server keeps no
// chat state: send the whole conversation every turn. A local greeting bubble at
// the start is fine; the last message must be from the user.

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

/** ML-ready symptom: `name` is a model feature (e.g. "skin_rash"), severity 1-10. */
export interface Symptom {
  name: string;
  severity: number;
}

export interface RedFlagMatch {
  rule_id: string;
  name: string;
  matched_symptoms: string[];
  explanation: string;
}

export interface SymptomChatResponse {
  reply: string;
  symptoms: Symptom[];
  pending_severity: string[];
  unmatched: string[];
  red_flags: RedFlagMatch[];
  /** Show the emergency screen now; don't wait for intake to finish. */
  emergency: boolean;
  /** `symptoms` is a complete, valid triage payload. */
  ready_for_prediction: boolean;
}

/** Mirrors backend shared/patient.py Medication. */
export interface Medication {
  name: string;
  frequency: string;
  dosage: number | null;
  unit: string | null;
  route: string;
  prescribed: boolean;
}

export interface MedicationChatResponse {
  reply: string;
  medications: Medication[];
  incomplete: { name: string; missing: string[] }[];
  ready_for_prediction: boolean;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  predict: (input: SymptomInput) =>
    request<PredictionResult>('/predict', { method: 'POST', body: JSON.stringify(input) }),

  conditionDetail: (input: { name: string; reported: string[]; allergies: string[] }) =>
    request<ConditionDetail>('/conditions/detail', { method: 'POST', body: JSON.stringify(input) }),

  searchProviders: (specialty: string, zip: string) =>
    request<ProviderSearch>(`/providers/search?specialty=${encodeURIComponent(specialty)}&zip=${zip}`),

  providerListing: (p: Provider) =>
    request<ProviderListing>(
      `/providers/listing?npi=${p.npi}&name=${encodeURIComponent(p.credential ? `${p.name}, ${p.credential}` : p.name)}` +
        `&address=${encodeURIComponent(p.address)}&zip=${p.zip}`,
    ),

  nearbyProviders: (specialty: string, lat: number, lng: number) =>
    request<Place[]>(
      `/providers/nearby?specialty=${encodeURIComponent(specialty)}&lat=${lat}&lng=${lng}`,
    ),

  combinedPredict: (input: SymptomInput) =>
    request<CombinedPredictionResult>('/combined/predict', {
      method: 'POST',
      body: JSON.stringify(input),
    }),


  symptomChat: (messages: ChatMessage[]) =>
    request<SymptomChatResponse>('/chat/symptoms', { method: 'POST', body: JSON.stringify({ messages }) }),

  /** `currentMedications`: what the profile already lists, so the chat can add to it or remove from it. */
  medicationChat: (messages: ChatMessage[], currentMedications: string[] = []) =>
    request<MedicationChatResponse>('/chat/medications', {
      method: 'POST',
      body: JSON.stringify({ messages, current_medications: currentMedications }),
    }),

  searchMedication: (name: string) =>
    request<unknown[]>(`/medications/search?name=${encodeURIComponent(name)}`),
};
