import { createContext, ReactNode, useCallback, useContext, useMemo, useState } from 'react';

import { Medication } from '@/api/client';

import { AllergyCategory, BloodPressure, SmokingStatus, Sex } from './content';

// The profile lives in memory only. It is never written to a database or to the
// phone's storage, so it is gone when the app closes (see PROGRESS.md, Privacy).

export interface Allergy {
  name: string;
  category: AllergyCategory;
}

/**
 * A medication in the profile. `details` is filled in when the medication chat
 * collected dose and frequency; a name typed during setup has `details: null`.
 */
export interface ProfileMedication {
  name: string;
  details: Medication | null;
}

export interface Profile {
  age: string;
  sex: Sex | null;
  bloodPressure: BloodPressure | null;
  smoking: SmokingStatus | null;
  allergies: Allergy[];
  medications: ProfileMedication[];
  conditions: string[];
}

const EMPTY_PROFILE: Profile = {
  age: '',
  sex: null,
  bloodPressure: null,
  smoking: null,
  allergies: [],
  medications: [],
  conditions: [],
};

interface ProfileState {
  profile: Profile;
  update: (patch: Partial<Profile>) => void;
}

const ProfileContext = createContext<ProfileState | null>(null);

export function ProfileProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState(EMPTY_PROFILE);
  const update = useCallback((patch: Partial<Profile>) => setProfile((prev) => ({ ...prev, ...patch })), []);
  const value = useMemo(() => ({ profile, update }), [profile, update]);
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfile() {
  const ctx = useContext(ProfileContext);
  if (!ctx) throw new Error('useProfile must be used inside ProfileProvider');
  return ctx;
}

/** The health details that affect a symptom check (not age or sex). */
export function hasHealthDetails(profile: Profile) {
  return profile.allergies.length > 0 || profile.medications.length > 0 || profile.conditions.length > 0;
}

/** One-line summary for 2.7, e.g. "Penicillin allergy · Lisinopril, Metformin · Hypertension, Asthma". */
export function healthDetailsSummary(profile: Profile) {
  return [
    profile.allergies.map((a) => `${a.name} allergy`).join(', '),
    profile.medications.map((m) => m.name).join(', '),
    profile.conditions.join(', '),
  ]
    .filter(Boolean)
    .join(' · ');
}

/** Adds or replaces medications, matching by name (case-insensitive). */
export function upsertMedications(current: ProfileMedication[], incoming: ProfileMedication[]) {
  const key = (m: ProfileMedication) => m.name.trim().toLowerCase();
  const replaced = new Set(incoming.map(key));
  return [...current.filter((m) => !replaced.has(key(m))), ...incoming];
}
