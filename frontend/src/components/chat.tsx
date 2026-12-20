import { ReactNode, useEffect, useRef, useState } from 'react';
import {
  Animated,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  ScrollViewInstance,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { ChatMessage } from '@/api/client';
import { MAX_CHARS } from '@/chat/useChat';
import { card, colors, fonts } from '@/theme';
import { Icon, IconName } from './Icon';

// Height of HeaderBack's bar; the keyboard offset must clear the header
const HEADER_BAR = 56;

export interface ChatIntro {
  icon: IconName;
  title: string;
  description: string;
}

interface Props {
  /** Card at the top of the thread saying what this assistant does. */
  intro: ChatIntro;
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  onSend: (text: string) => void;
  onRetry: () => void;
  onRestart: () => void;
  /** The user has sent a message (shows "Start over" instead of the suggestions). */
  started: boolean;
  /** No room left for another message (backend limit). */
  full: boolean;
  placeholder: string;
  /** Tappable starters, shown until the user sends their first message. */
  suggestions?: string[];
  /** Status cards and actions shown between the conversation and the input. */
  panel?: ReactNode;
}

/** Shared layout for the diagnosis (4.2) and medication (4.1) chatbots. */
export function ChatView({
  intro,
  messages,
  loading,
  error,
  onSend,
  onRetry,
  onRestart,
  started,
  full,
  placeholder,
  suggestions = [],
  panel,
}: Props) {
  const insets = useSafeAreaInsets();
  const scroll = useRef<ScrollViewInstance>(null);
  const [text, setText] = useState('');
  const canSend = text.trim().length > 0 && !loading;

  function submit(value = text) {
    if (!value.trim() || loading) return;
    onSend(value);
    setText('');
  }

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <KeyboardAvoidingView
        style={styles.safe}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={insets.top + HEADER_BAR}
      >
        <ScrollView
          ref={scroll}
          contentContainerStyle={styles.thread}
          keyboardShouldPersistTaps="handled"
          onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: true })}
        >
          <IntroCard intro={intro} />

          {messages.map((m, i) => (
            <Bubble key={i} message={m} />
          ))}

          {loading && (
            <View style={styles.row} accessibilityLabel="Assistant is typing">
              <Avatar />
              <View style={[styles.bubble, styles.assistant]}>
                <TypingDots />
              </View>
            </View>
          )}

          {error && (
            <View style={styles.error} accessibilityRole="alert">
              <Icon name="alert-18" size={18} color={colors.triageRed} />
              <View style={styles.errorBody}>
                <Text style={styles.errorText}>Couldn’t reach the assistant. {error}</Text>
                <Pressable accessibilityRole="button" onPress={onRetry} hitSlop={8}>
                  <Text style={styles.link}>Try again</Text>
                </Pressable>
              </View>
            </View>
          )}

          {!started && suggestions.length > 0 && (
            <View style={styles.suggestions}>
              <Text style={styles.suggestionsLabel}>Try one of these</Text>
              {suggestions.map((s) => (
                <Pressable
                  key={s}
                  accessibilityRole="button"
                  onPress={() => submit(s)}
                  style={({ pressed }) => [styles.suggestion, pressed && styles.pressed]}
                >
                  <Text style={styles.suggestionText}>{s}</Text>
                  <Icon name="chevron-right" size={16} color={colors.brandPrimary} />
                </Pressable>
              ))}
            </View>
          )}

          {started && !loading && !full && (
            <Pressable accessibilityRole="button" onPress={onRestart} hitSlop={8} style={styles.restart}>
              <Text style={styles.restartText}>Start over</Text>
            </Pressable>
          )}
        </ScrollView>

        {panel}

        {full ? (
          <View style={styles.full}>
            <Text style={styles.fullText}>This conversation has reached its length limit.</Text>
            <Pressable accessibilityRole="button" onPress={onRestart} hitSlop={8}>
              <Text style={styles.link}>Start over</Text>
            </Pressable>
          </View>
        ) : (
          <View style={styles.inputBar}>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder={placeholder}
              placeholderTextColor={colors.textSecondary}
              multiline
              maxLength={MAX_CHARS}
              accessibilityLabel={placeholder}
            />
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Send"
              accessibilityState={{ disabled: !canSend }}
              disabled={!canSend}
              onPress={() => submit()}
              style={[styles.send, !canSend && styles.sendDisabled]}
            >
              <Icon name="chevron-right" size={20} color={colors.textOnPrimary} />
            </Pressable>
          </View>
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function IntroCard({ intro }: { intro: ChatIntro }) {
  return (
    <View style={styles.intro}>
      <View style={styles.introHeader}>
        <View style={styles.introIcon}>
          <Icon name={intro.icon} size={18} color={colors.brandPrimary} />
        </View>
        <Text style={styles.introTitle}>{intro.title}</Text>
      </View>
      <Text style={styles.introText}>{intro.description}</Text>
      <View style={styles.introPrivacy}>
        <Icon name="lock" size={12} color={colors.textSecondary} />
        <Text style={styles.introPrivacyText}>Nothing you type is saved. Close the chat and it’s gone.</Text>
      </View>
    </View>
  );
}

function Avatar() {
  return (
    <View style={styles.avatar}>
      <Icon name="sparkles" size={14} color={colors.brandPrimary} />
    </View>
  );
}

function Bubble({ message }: { message: ChatMessage }) {
  if (message.role === 'user') {
    return (
      <View style={[styles.bubble, styles.user]}>
        <Text style={[styles.bubbleText, styles.userText]}>{message.content}</Text>
      </View>
    );
  }
  return (
    <View style={styles.row}>
      <Avatar />
      <View style={[styles.bubble, styles.assistant]}>
        <Text style={styles.bubbleText}>{message.content}</Text>
      </View>
    </View>
  );
}

/** Three dots that fade in turn while the assistant replies. */
function TypingDots() {
  const dots = useRef([0, 1, 2].map(() => new Animated.Value(0.3))).current;
  useEffect(() => {
    const loop = Animated.loop(
      Animated.stagger(
        180,
        dots.map((d) =>
          Animated.sequence([
            Animated.timing(d, { toValue: 1, duration: 300, useNativeDriver: true }),
            Animated.timing(d, { toValue: 0.3, duration: 300, useNativeDriver: true }),
          ]),
        ),
      ),
    );
    loop.start();
    return () => loop.stop();
  }, [dots]);
  return (
    <View style={styles.dots}>
      {dots.map((opacity, i) => (
        <Animated.View key={i} style={[styles.dot, { opacity }]} />
      ))}
    </View>
  );
}

/** Card above the input for what the assistant has collected so far. */
export function ChatPanel({ icon, title, children }: { icon?: IconName; title: string; children: ReactNode }) {
  return (
    <View style={styles.panel}>
      <View style={styles.panelHeader}>
        {icon && <Icon name={icon} size={16} color={colors.brandPrimary} />}
        <Text style={styles.panelTitle}>{title}</Text>
      </View>
      {children}
    </View>
  );
}

/** Small pill for one collected item; `pending` marks something still missing. */
export function ChatTag({ label, pending }: { label: string; pending?: boolean }) {
  return (
    <View style={[styles.tag, pending && styles.tagPending]}>
      {!pending && <Icon name="check-12" size={12} color={colors.brandPrimary} />}
      <Text style={[styles.tagText, pending && styles.tagTextPending]}>{label}</Text>
    </View>
  );
}

export const chatStyles = StyleSheet.create({
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  note: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.textSecondary },
});

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bgSurface },
  thread: { paddingTop: 12, paddingHorizontal: 24, paddingBottom: 16, gap: 12 },

  intro: { ...card, gap: 8, backgroundColor: colors.bgCanvas, marginBottom: 4 },
  introHeader: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  introIcon: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.brandPrimaryLight,
  },
  introTitle: { flex: 1, fontFamily: fonts.semibold, fontSize: 16, color: colors.textPrimary },
  introText: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 14 * 1.45, color: colors.textSecondary },
  introPrivacy: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  introPrivacyText: { flex: 1, fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary },

  row: { flexDirection: 'row', alignItems: 'flex-end', gap: 8 },
  avatar: {
    width: 28,
    height: 28,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.brandPrimaryLight,
  },
  bubble: { maxWidth: '82%', borderRadius: 16, paddingHorizontal: 14, paddingVertical: 10 },
  assistant: {
    flexShrink: 1,
    borderBottomLeftRadius: 4,
    borderWidth: 1,
    borderColor: colors.borderDefault,
    backgroundColor: colors.bgSurface,
  },
  user: { alignSelf: 'flex-end', backgroundColor: colors.brandPrimary, borderBottomRightRadius: 4 },
  bubbleText: { fontFamily: fonts.regular, fontSize: 15, lineHeight: 21, color: colors.textPrimary },
  userText: { color: colors.textOnPrimary },
  dots: { flexDirection: 'row', gap: 4, paddingVertical: 6 },
  dot: { width: 7, height: 7, borderRadius: 4, backgroundColor: colors.brandPrimary },

  error: { flexDirection: 'row', gap: 10, padding: 12, borderRadius: 12, backgroundColor: colors.triageRedBg },
  errorBody: { flex: 1, gap: 6 },
  errorText: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.triageRed },
  link: { fontFamily: fonts.semibold, fontSize: 14, color: colors.brandPrimary },

  suggestions: { gap: 8, marginTop: 4 },
  suggestionsLabel: { fontFamily: fonts.medium, fontSize: 13, color: colors.textSecondary },
  suggestion: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.borderDefault,
    backgroundColor: colors.bgSurface,
  },
  suggestionText: { flex: 1, fontFamily: fonts.medium, fontSize: 14, lineHeight: 20, color: colors.textPrimary },
  pressed: { borderColor: colors.brandPrimary, backgroundColor: colors.brandPrimaryLight },
  restart: { alignSelf: 'center', paddingVertical: 4 },
  restartText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.textSecondary },

  panel: { ...card, gap: 10, marginHorizontal: 24, marginBottom: 10 },
  panelHeader: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  panelTitle: { fontFamily: fonts.semibold, fontSize: 15, color: colors.textPrimary },
  tag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 12,
    backgroundColor: colors.brandPrimaryLight,
  },
  tagPending: { backgroundColor: colors.triageYellowBg },
  tagText: { fontFamily: fonts.medium, fontSize: 13, color: colors.brandPrimary },
  tagTextPending: { color: colors.triageYellow },

  full: { alignItems: 'center', gap: 6, padding: 16, borderTopWidth: 1, borderTopColor: colors.borderDefault },
  fullText: { fontFamily: fonts.regular, fontSize: 13, color: colors.textSecondary },
  inputBar: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 8,
    paddingHorizontal: 24,
    paddingVertical: 10,
    borderTopWidth: 1,
    borderTopColor: colors.borderDefault,
    backgroundColor: colors.bgSurface,
  },
  input: {
    flex: 1,
    maxHeight: 120,
    paddingHorizontal: 14,
    paddingTop: 10,
    paddingBottom: 10,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: colors.borderField,
    backgroundColor: colors.bgCanvas,
    fontFamily: fonts.regular,
    fontSize: 15,
    color: colors.textPrimary,
  },
  send: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.brandPrimary,
  },
  sendDisabled: { opacity: 0.4 },
});
