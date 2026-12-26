import { router } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';

import { api, ChatMessage, MedicationChatResponse } from '@/api/client';
import { medicationDetails, medicationLabel } from '@/chat/format';
import { useChat } from '@/chat/useChat';
import { Button } from '@/components/Button';
import { ChatIntro, ChatPanel, ChatView, chatStyles } from '@/components/chat';
import { ListCard, ListItem } from '@/profile/components';
import { ProfileMedication, useProfile } from '@/profile/state';
import { colors } from '@/theme';

const INTRO: ChatIntro = {
  icon: 'pill',
  title: 'Your medication list',
  description:
    'Tell me what you take: prescriptions, over-the-counter medicines, vitamins and supplements. I can add to your list or take things off it. I can’t advise on doses or interactions; ask a pharmacist.',
};

// Readable names for the backend's missing-field keys
const MISSING: Record<string, string> = { frequency: 'how often', unit: 'dose unit', dosage: 'dose' };

const key = (name: string) => name.trim().toLowerCase();

function greeting(start: ProfileMedication[]) {
  if (start.length === 0) {
    return "Hi! What's the first medication you take? Include the dose and how often, if you know them.";
  }
  const names = start.map((m) => m.name);
  const listed = names.length > 3 ? `${names.slice(0, 3).join(', ')} and ${names.length - 3} more` : names.join(', ');
  return `Your profile lists ${listed}. What would you like to add, remove or change?`;
}

function suggestions(start: ProfileMedication[]) {
  if (start.length === 0) return ["I don't take any medications", 'Lisinopril 10 mg every morning', 'Ibuprofen when I need it'];
  return ['That list is right', `I stopped taking ${start[0].name}`, 'I started a new medication'];
}

/**
 * The list the chat proposes. A medication the chat couldn't complete keeps the
 * dose and frequency the profile already had for it.
 */
function proposedList(r: MedicationChatResponse, start: ProfileMedication[]): ProfileMedication[] {
  const before = new Map(start.map((m) => [key(m.name), m]));
  return [
    ...r.medications.map((m) => ({ name: m.name, details: m })),
    ...r.incomplete.map((m) => {
      const known = before.get(key(m.name));
      return known?.details ? known : { name: m.name, details: null };
    }),
  ];
}

// 4.1 Medication Chatbot: add to or remove from the profile's medications by conversation (POST /chat/medications)
export default function MedicationChat() {
  const { profile, update } = useProfile();
  // The profile's list when the chat opened; the chat edits this list
  const [start] = useState(profile.medications);
  const current = useMemo(() => start.map((m) => (m.details ? medicationLabel(m.details) : m.name)), [start]);
  const send = useCallback((messages: ChatMessage[]) => api.medicationChat(messages, current), [current]);
  const chat = useChat(send, greeting(start));
  const [saved, setSaved] = useState(false);
  const result = chat.latest;

  /** Since the chat started from the profile, its list replaces the profile's. */
  function save(list: ProfileMedication[]) {
    update({ medications: list });
    setSaved(true);
    if (router.canGoBack()) router.back();
  }

  return (
    <ChatView
      intro={INTRO}
      messages={chat.messages}
      loading={chat.loading}
      error={chat.error}
      onSend={(text) => {
        setSaved(false);
        chat.sendText(text);
      }}
      onRetry={chat.retry}
      onRestart={chat.restart}
      full={chat.full}
      placeholder="Add, remove or change a medication…"
      started={chat.started}
      suggestions={suggestions(start)}
      panel={result && <MedicationPanel result={result} start={start} saved={saved} onSave={save} />}
    />
  );
}

function MedicationPanel({
  result,
  start,
  saved,
  onSave,
}: {
  result: MedicationChatResponse;
  start: ProfileMedication[];
  saved: boolean;
  onSave: (list: ProfileMedication[]) => void;
}) {
  const list = proposedList(result, start);
  const kept = new Set(list.map((m) => key(m.name)));
  const before = new Set(start.map((m) => key(m.name)));
  const removed = start.filter((m) => !kept.has(key(m.name)));
  const missing = new Map(result.incomplete.map((m) => [key(m.name), m.missing]));
  const changed = removed.length > 0 || list.some((m) => !before.has(key(m.name))) || detailsChanged(list, start);

  if (list.length === 0 && removed.length === 0 && !result.ready_for_prediction) return null;

  const items: ListItem[] = [
    ...list.map((m): ListItem => {
      const needs = !m.details && missing.get(key(m.name));
      return {
        key: m.name,
        title: m.name,
        subtitle: m.details
          ? medicationDetails(m.details)
          : needs
            ? `Needs ${needs.map((f) => MISSING[f] ?? f).join(', ')}`
            : undefined,
        subtitleWarning: Boolean(needs),
        badge: before.has(key(m.name)) ? undefined : { label: 'New', tone: 'new' },
      };
    }),
    ...removed.map(
      (m): ListItem => ({
        key: `removed-${m.name}`,
        title: m.name,
        subtitle: m.details ? medicationDetails(m.details) : undefined,
        badge: { label: 'Removed', tone: 'removed' },
        struck: true,
      }),
    ),
  ];

  return (
    <ChatPanel icon="pill-16" title="Your medications">
      {items.length === 0 ? (
        <Text style={chatStyles.note}>No medications.</Text>
      ) : (
        <ScrollView style={styles.list} nestedScrollEnabled>
          <ListCard items={items} icon={{ name: 'pill', background: colors.brandPrimaryLight }} bare />
        </ScrollView>
      )}
      {result.ready_for_prediction && (
        <Button
          label={saved ? 'Saved to your profile' : changed ? 'Save changes' : 'Keep this list'}
          icon={saved ? 'check' : 'pill'}
          disabled={saved}
          onPress={() => onSave(list)}
        />
      )}
    </ChatPanel>
  );
}

/** True when a medication kept from the profile now has a different dose, route or frequency. */
function detailsChanged(list: ProfileMedication[], start: ProfileMedication[]) {
  const before = new Map(start.map((m) => [key(m.name), m.details ? medicationLabel(m.details) : '']));
  return list.some((m) => {
    const was = before.get(key(m.name));
    return was !== undefined && was !== (m.details ? medicationLabel(m.details) : '');
  });
}

const styles = StyleSheet.create({
  list: { maxHeight: 220 },
});
