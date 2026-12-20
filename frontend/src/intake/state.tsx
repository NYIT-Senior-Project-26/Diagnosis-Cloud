import { createContext, ReactNode, useCallback, useContext, useMemo, useState } from 'react';

import type { OTCResult, PredictionResult, ProviderSearch } from '@/api/client';
import { DurationId, FollowUpAnswer, HighRiskId, Severity, toggleBodyArea, Trend } from './content';

export interface IntakeAnswers {
  /** Their messages in the AI assistant chat (4.2); empty for the body-map intake. */
  complaint: string;
  /** Symptoms picked from chips on the body map (2.3), or found by the AI assistant. */
  symptoms: string[];
  /** The symptoms that were picked on 2.3; removed again when their body area is. */
  bodyMapSymptoms: string[];
  /** Ids of the areas picked on the body map (2.3), in the order picked. */
  bodyAreas: string[];
  /** Follow-up answers keyed by question id. */
  followUps: Record<string, FollowUpAnswer>;
  severity: Severity;
  duration: DurationId | null;
  trend: Trend | null;
  /** High-risk groups that apply; `null` until answered, `[]` means "None of these apply". */
  highRisk: HighRiskId[] | null;
}

const EMPTY_ANSWERS: IntakeAnswers = {
  complaint: '',
  symptoms: [],
  bodyMapSymptoms: [],
  bodyAreas: [],
  followUps: {},
  severity: 'moderate',
  duration: null,
  trend: null,
  highRisk: null,
};

interface IntakeState {
  answers: IntakeAnswers;
  update: (patch: Partial<IntakeAnswers>) => void;
  /** Set `onBodyMap` when the chip is on 2.3. */
  toggleSymptom: (symptom: string, onBodyMap?: boolean) => void;
  toggleArea: (id: string) => void;
  /** Clears all answers and the previous result before a new check. */
  reset: () => void;
  result: PredictionResult | null;
  setResult: (result: PredictionResult | null) => void;
  otcResult: OTCResult | null;
  setOtcResult: (result: OTCResult | null) => void;
  /** The last Find care (3.3) search, so the doctor PDF can list nearby providers. */
  providerSearch: ProviderSearchResult | null;
  setProviderSearch: (search: ProviderSearchResult | null) => void;
}

export interface ProviderSearchResult {
  zip: string;
  data: ProviderSearch;
}

const IntakeContext = createContext<IntakeState | null>(null);

/** Holds the answers from the intake screens until the result comes back. */
export function IntakeProvider({ children }: { children: ReactNode }) {
  const [answers, setAnswers] = useState(EMPTY_ANSWERS);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [otcResult, setOtcResult] = useState<OTCResult | null>(null);
  const [providerSearch, setProviderSearch] = useState<ProviderSearchResult | null>(null);

  const update = useCallback((patch: Partial<IntakeAnswers>) => {
    setAnswers((prev) => ({ ...prev, ...patch }));
  }, []);

  const toggleSymptom = useCallback((symptom: string, onBodyMap = false) => {
    setAnswers((prev) =>
      prev.symptoms.includes(symptom)
        ? {
            ...prev,
            symptoms: prev.symptoms.filter((s) => s !== symptom),
            bodyMapSymptoms: prev.bodyMapSymptoms.filter((s) => s !== symptom),
          }
        : {
            ...prev,
            symptoms: [...prev.symptoms, symptom],
            bodyMapSymptoms: onBodyMap ? [...prev.bodyMapSymptoms, symptom] : prev.bodyMapSymptoms,
          },
    );
  }, []);

  const toggleArea = useCallback((id: string) => setAnswers((prev) => toggleBodyArea(prev, id)), []);

  const reset = useCallback(() => {
    setAnswers(EMPTY_ANSWERS);
    setResult(null);
    setOtcResult(null);
    setProviderSearch(null);
  }, []);

  const value = useMemo(
    () => ({
      answers,
      update,
      toggleSymptom,
      toggleArea,
      reset,
      result,
      setResult,
      otcResult,
      setOtcResult,
      providerSearch,
      setProviderSearch,
    }),
    [answers, update, toggleSymptom, toggleArea, reset, result, otcResult, providerSearch],
  );

  return <IntakeContext.Provider value={value}>{children}</IntakeContext.Provider>;
}

export function useIntake() {
  const ctx = useContext(IntakeContext);
  if (!ctx) throw new Error('useIntake must be used inside IntakeProvider');
  return ctx;
}
