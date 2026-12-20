import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { TextInputInstance } from 'react-native';

import { IntakeFooter, IntakeLayout, Subtitle, Title } from '@/intake/components';
import { AddLink, ListCard, ProfileProgress } from '@/profile/components';
import { SearchField } from '@/components/TextField';
import { medicationDetails } from '@/chat/format';
import { upsertMedications, useProfile } from '@/profile/state';
import { colors } from '@/theme';

// 1.5 Profile · Medications
export default function Medications() {
  const { profile, update } = useProfile();
  const [name, setName] = useState('');
  const input = useRef<TextInputInstance>(null);

  function addTyped() {
    const trimmed = name.trim();
    if (!trimmed) return;
    // A typed name has no dose or frequency; re-typing a chat entry's name keeps it as typed
    update({ medications: upsertMedications(profile.medications, [{ name: trimmed, details: null }]) });
    setName('');
  }

  /** The pencil moves the medication back into the box so it can be changed or cleared. */
  function edit(medication: string) {
    update({ medications: profile.medications.filter((m) => m.name !== medication) });
    setName(medication);
    input.current?.focus();
  }

  function next() {
    router.push('/setup/conditions');
  }

  return (
    <IntakeLayout
      progress={<ProfileProgress step={3} />}
      gap={18}
      footer={
        <IntakeFooter
          label="Continue"
          onPress={() => {
            addTyped();
            next();
          }}
          secondary={{
            label: "I don't take any medications",
            onPress: () => {
              update({ medications: [] });
              setName('');
              next();
            },
          }}
        />
      }
    >
      <Title>Current medications</Title>
      <Subtitle>Include prescriptions, OTC and supplements so we can check for interactions.</Subtitle>

      <SearchField
        ref={input}
        value={name}
        onChangeText={setName}
        onSubmitEditing={addTyped}
        placeholder="Search medication (e.g. Lisinopril)"
        accessibilityLabel="Medication name"
      />

      <ListCard
        items={profile.medications.map((m) => ({
          key: m.name,
          title: m.name,
          subtitle: m.details ? medicationDetails(m.details) : undefined,
        }))}
        icon={{ name: 'pill', background: colors.brandPrimaryLight }}
        action={{ icon: 'edit-18', label: 'Edit', onPress: edit }}
      />
      <AddLink label="Add medication" centered onPress={() => (name.trim() ? addTyped() : input.current?.focus())} />
    </IntakeLayout>
  );
}
