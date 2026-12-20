import { PatientProfile, SymptomInput } from '@/api/client';
import { AllergyCategory } from '@/profile/content';
import { IntakeAnswers } from './state';
import { Profile } from '@/profile/state';
import {
  answerValues,
  DURATIONS,
  formatAnswer,
  getAllFollowUps,
  getBodyAreas,
  HIGH_RISK_OPTIONS,
  SEVERITIES,
  TRENDS,
} from './content';

const API_SEX = { Female: 'female', Male: 'male', Intersex: 'other' } as const;

// Setup's allergy types → backend AllergyCategory (shared/patient.py)
const API_ALLERGY: Record<AllergyCategory, PatientProfile['allergies'][number]['category']> = {
  Drug: 'medication',
  Food: 'food',
  Substance: 'other',
};

/** The profile as the backend's shared models. Age and sex go top-level. */
export function buildPatientProfile(profile: Profile): PatientProfile {
  return {
    // Setup labels are the backend values, capitalized ("Not sure" → "not sure")
    blood_pressure: profile.bloodPressure
      ? (profile.bloodPressure.toLowerCase() as PatientProfile['blood_pressure'])
      : undefined,
    smoking_status: profile.smoking ? (profile.smoking.toLowerCase() as PatientProfile['smoking_status']) : undefined,
    medications: profile.medications.flatMap((m) => (m.details ? [m.details] : [])),
    medication_names: profile.medications.filter((m) => !m.details).map((m) => m.name),
    allergies: profile.allergies.map((a) => ({ allergen: a.name, category: API_ALLERGY[a.category] })),
    // "Other" on the conditions screen carries no information
    conditions: profile.conditions.filter((c) => c !== 'Other').map((name) => ({ name })),
  };
}

/**
 * Turns the intake answers and profile into a `/predict` request. Details the API
 * has no field for go in `notes`.
 */
export function buildPredictInput(answers: IntakeAnswers, profile: Profile): SymptomInput {
  const complaint = answers.complaint.trim();
  const areas = getBodyAreas(answers.bodyAreas);
  // The API needs at least one symptom: the chips, else the typed text, else the body areas
  // (someone may only tap areas on the body map and answer their questions).
  const fallback = complaint ? [complaint] : areas.map((a) => `Pain or discomfort: ${a.label}`);
  const symptoms = answers.symptoms.length > 0 ? answers.symptoms : fallback;
  const duration = DURATIONS.find((d) => d.id === answers.duration);
  const age = parseInt(profile.age, 10);

  const notes: string[] = [];
  // The backend matches these to the ML model's symptoms; the full text also goes in notes.
  const followUpAnswers: Record<string, string[]> = {};
  if (complaint) notes.push(`In their words: ${complaint}`);
  if (areas.length > 0) notes.push(`Body areas: ${areas.map((a) => a.label).join(', ')}`);
  for (const q of getAllFollowUps(answers)) {
    const values = answerValues(answers.followUps[q.id]);
    if (values.length > 0) followUpAnswers[q.id] = values;
    const answer = formatAnswer(answers.followUps[q.id]);
    // The topic tells apart questions that several body areas share ("What does it feel like?").
    if (answer) notes.push(`${q.topic}: ${q.question} ${answer}`);
  }
  notes.push(`Severity: ${SEVERITIES.find((s) => s.id === answers.severity)?.label}`);
  const trend = TRENDS.find((t) => t.id === answers.trend);
  if (duration || trend) {
    notes.push(`Duration: ${[duration?.label, trend?.summary].filter(Boolean).join(', ')}`);
  }
  if (answers.highRisk) notes.push(`High-risk groups: ${highRiskSummary(answers.highRisk)}`);

  return {
    symptoms,
    follow_up_answers: followUpAnswers,
    age: age >= 0 && age <= 120 ? age : undefined,
    sex: profile.sex ? API_SEX[profile.sex] : undefined,
    duration_days: duration?.days,
    notes: notes.join('\n'),
    profile: buildPatientProfile(profile),
  };
}

export function highRiskSummary(ids: IntakeAnswers['highRisk']) {
  if (!ids || ids.length === 0) return 'None';
  return HIGH_RISK_OPTIONS.filter((o) => ids.includes(o.id)).map((o) => o.summary).join(', ');
}
