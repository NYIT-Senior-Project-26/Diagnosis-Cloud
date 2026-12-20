import { router } from 'expo-router';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import { api, SymptomChatResponse } from '@/api/client';
import { overallSeverity, symptomLabel } from '@/chat/format';
import { useChat } from '@/chat/useChat';
import { Button } from '@/components/Button';
import { ChatIntro, ChatPanel, ChatTag, ChatView, chatStyles } from '@/components/chat';
import { useIntake } from '@/intake/state';
import { colors, fonts } from '@/theme';

const GREETING = "Hi! In your own words, what's been bothering you?\n\nIf this is an emergency, call 911.";

const INTRO: ChatIntro = {
  icon: 'sparkles',
  title: 'Describe your symptoms',
  description:
    'I’ll ask a few questions and note each symptom and how strong it is. When you’re done, you’ll see possible matches. I can’t diagnose you or give treatment advice.',
};

const SUGGESTIONS = [
  "I've had a headache and a fever since yesterday",
  'My skin is itchy and I have a rash',
  "I've been coughing and feel really tired",
];

// 4.2 Diagnosis Chatbot: symptom intake by conversation (POST /chat/symptoms)
export default function DiagnosisChat() {
  const chat = useChat(api.symptomChat, GREETING);
  const intake = useIntake();
  const result = chat.latest;

  /** Hand the collected symptoms to the same analysis step the intake screens use. */
  function seeResults(r: SymptomChatResponse) {
    const inTheirWords = chat.messages
      .filter((m) => m.role === 'user')
      .map((m) => m.content)
      .join('\n');
    intake.reset();
    intake.update({
      symptoms: r.symptoms.map((s) => symptomLabel(s.name)),
      complaint: inTheirWords,
      severity: overallSeverity(r.symptoms.map((s) => s.severity)),
    });
    router.push('/intake/analyzing');
  }

  return (
    <ChatView
      intro={INTRO}
      messages={chat.messages}
      loading={chat.loading}
      error={chat.error}
      onSend={chat.sendText}
      onRetry={chat.retry}
      onRestart={chat.restart}
      full={chat.full}
      placeholder="Describe your symptoms…"
      started={chat.started}
      suggestions={SUGGESTIONS}
      panel={result && <SymptomPanel result={result} onSeeResults={() => seeResults(result)} />}
    />
  );
}

function SymptomPanel({ result, onSeeResults }: { result: SymptomChatResponse; onSeeResults: () => void }) {
  const { symptoms, pending_severity, unmatched, emergency, red_flags, ready_for_prediction } = result;

  if (emergency) {
    return (
      <View style={styles.emergency} accessibilityRole="alert">
        <Text style={styles.emergencyTitle}>Call 911 or go to the nearest ER now</Text>
        {red_flags.map((f) => (
          <Text key={f.rule_id} style={styles.emergencyText}>
            {f.name}: {f.explanation}
          </Text>
        ))}
        <Button label="Call 911" icon="alert" onPress={() => Linking.openURL('tel:911')} style={styles.callButton} />
        <Pressable accessibilityRole="button" onPress={() => router.push('/results/emergency')} hitSlop={8}>
          <Text style={styles.emergencyLink}>More help</Text>
        </Pressable>
      </View>
    );
  }

  if (symptoms.length === 0 && pending_severity.length === 0 && unmatched.length === 0) return null;

  return (
    <ChatPanel icon="activity" title="What I’ve noted">
      <View style={chatStyles.tags}>
        {symptoms.map((s) => (
          <ChatTag key={s.name} label={`${symptomLabel(s.name)} · ${s.severity}/10`} />
        ))}
        {pending_severity.map((name) => (
          <ChatTag key={name} label={`${symptomLabel(name)} · rate 1–10`} pending />
        ))}
      </View>
      {unmatched.length > 0 && (
        <Text style={chatStyles.note}>
          Also mentioned: {unmatched.join(', ')}. These will be included as notes.
        </Text>
      )}
      {ready_for_prediction && <Button label="See possible matches" icon="sparkles" onPress={onSeeResults} />}
    </ChatPanel>
  );
}

const styles = StyleSheet.create({
  emergency: {
    gap: 8,
    marginHorizontal: 24,
    marginBottom: 10,
    padding: 14,
    borderRadius: 14,
    backgroundColor: colors.triageRedBg,
  },
  emergencyTitle: { fontFamily: fonts.bold, fontSize: 16, color: colors.triageRed },
  emergencyText: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.textPrimary },
  callButton: { backgroundColor: colors.triageRed, borderColor: colors.triageRed },
  emergencyLink: { fontFamily: fonts.semibold, fontSize: 14, color: colors.triageRed, textAlign: 'center' },
});
