import { useLocalSearchParams } from 'expo-router';
import { ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { api, Provider, ProviderSearch } from '@/api/client';
import { Button } from '@/components/Button';
import { Chip } from '@/components/Chip';
import { Icon } from '@/components/Icon';
import { useIntake } from '@/intake/state';
import { useProfile } from '@/profile/state';
import { ResultsLayout } from '@/results/components';
import { MapsSearchButton, openMapsSearch } from '@/results/PlacesList';
import { card, colors, fonts } from '@/theme';

type Filter = 'female' | 'male' | 'md';
type Search = { status: 'idle' } | { status: 'loading' } | { status: 'error' } | { status: 'done'; data: ProviderSearch };

const FILTERS: { id: Filter; label: string; keep: (p: Provider) => boolean }[] = [
  { id: 'female', label: 'Female provider', keep: (p) => p.sex === 'female' },
  { id: 'male', label: 'Male provider', keep: (p) => p.sex === 'male' },
  { id: 'md', label: 'MD or DO only', keep: (p) => isPhysician(p.credential) },
];
const PAGE = 20;

// The ZIP code is kept for this app session only (nothing is saved).
let lastZip = '';

// 3.3 Provider Recommendations ("Find care"). The person enters a ZIP code; the backend
// searches the NPI Registry (CMS) for the specialty the result recommends, or `?query=`
// (e.g. "Urgent care" from 3.1). The registry has no ratings, insurance or appointment
// times, so the Figma frame's time slots, "Book appointment" and insurance filter are left
// out: people call to book.
export default function Providers() {
  const params = useLocalSearchParams<{ query?: string }>();
  const { result } = useIntake();
  const { profile } = useProfile();
  const recommended = params.query || result?.recommended_specialty || 'Primary care';
  const [zip, setZip] = useState(lastZip);
  const [search, setSearch] = useState<Search>({ status: 'idle' });
  const [filters, setFilters] = useState<Filter[]>([]);
  const [shownCount, setShownCount] = useState(PAGE);
  const latest = useRef(0);

  const run = useCallback(
    async (code: string) => {
      const id = ++latest.current;
      lastZip = code;
      setSearch({ status: 'loading' });
      setShownCount(PAGE);
      try {
        const data = await api.searchProviders(recommended, code);
        if (id === latest.current) setSearch({ status: 'done', data });
      } catch {
        if (id === latest.current) setSearch({ status: 'error' });
      }
    },
    [recommended],
  );

  useEffect(() => {
    if (/^\d{5}$/.test(lastZip)) run(lastZip);
    // Search once on arrival when a ZIP was entered earlier in this session.
  }, []);

  function onChangeZip(text: string) {
    const code = text.replace(/\D/g, '').slice(0, 5);
    setZip(code);
    if (code.length === 5) run(code);
    else {
      latest.current++;
      setSearch({ status: 'idle' });
    }
  }

  // Female and male are either/or.
  const toggle = (id: Filter) =>
    setFilters((prev) =>
      prev.includes(id)
        ? prev.filter((f) => f !== id)
        : [...prev.filter((f) => !(id === 'female' && f === 'male') && !(id === 'male' && f === 'female')), id],
    );

  const topCondition = result?.conditions[0]?.name;
  const reason = params.query
    ? 'Your symptoms need care today'
    : topCondition && `Matched to your top result · ${topCondition}`;
  const data = search.status === 'done' ? search.data : null;
  const label = data?.specialty ?? recommended;
  const matching = data ? data.providers.filter((p) => FILTERS.every((f) => !filters.includes(f.id) || f.keep(p))) : [];

  return (
    <ResultsLayout>
      <View style={styles.banner}>
        <View style={styles.bannerIcon}>
          <Icon name="activity" size={18} color={colors.brandPrimary} />
        </View>
        <View style={styles.bannerText}>
          <Text style={styles.bannerTitle}>Recommended: {recommended}</Text>
          {reason && <Text style={styles.bannerSub}>{reason}</Text>}
        </View>
      </View>

      <View style={styles.zipField}>
        <Text style={styles.zipLabel}>ZIP code</Text>
        <TextInput
          style={styles.zipInput}
          value={zip}
          onChangeText={onChangeZip}
          placeholder="e.g. 10016"
          placeholderTextColor={colors.textSecondary}
          keyboardType="number-pad"
          maxLength={5}
          autoComplete="postal-code"
          textContentType="postalCode"
          accessibilityLabel="ZIP code"
          returnKeyType="search"
        />
      </View>

      {search.status === 'idle' && (
        <Text style={styles.muted}>Enter your ZIP code to find {recommended.toLowerCase()} near you.</Text>
      )}

      {search.status === 'loading' && (
        <View style={styles.message}>
          <ActivityIndicator color={colors.brandPrimary} />
          <Text style={styles.muted}>Searching near {zip}…</Text>
        </View>
      )}

      {search.status === 'error' && (
        <View style={styles.message}>
          <Text style={styles.muted}>We couldn’t search right now. You can search in your maps app instead.</Text>
          <MapsSearchButton query={`${recommended} ${zip}`} />
          <Pressable accessibilityRole="button" hitSlop={8} onPress={() => run(zip)}>
            <Text style={styles.link}>Try again</Text>
          </Pressable>
        </View>
      )}

      {data && (
        <>
          {!data.specialty_matched && (
            <Notice>
              We can’t search for “{recommended}” directly, so these are primary care providers. They can refer you
              to a specialist.
            </Notice>
          )}
          {data.area === 'nearby' && <Notice>There are few results in {zip}, so nearby ZIP codes are included.</Notice>}

          <View style={styles.chips}>
            {FILTERS.map((f) => (
              <Chip key={f.id} label={f.label} selected={filters.includes(f.id)} onPress={() => toggle(f.id)} />
            ))}
          </View>
          <InsuranceNote insurance={profile.insurance} />

          {data.providers.length === 0 ? (
            <View style={styles.message}>
              <Text style={styles.muted}>No {label.toLowerCase()} providers found near {zip}.</Text>
              <MapsSearchButton query={`${label} ${zip}`} />
            </View>
          ) : matching.length === 0 ? (
            <View style={styles.message}>
              <Text style={styles.muted}>No providers match these filters.</Text>
              <Pressable accessibilityRole="button" hitSlop={8} onPress={() => setFilters([])}>
                <Text style={styles.link}>Clear filters</Text>
              </Pressable>
            </View>
          ) : (
            <>
              <Text style={styles.count}>
                {matching.length} {matching.length === 1 ? 'provider' : 'providers'}
              </Text>
              {matching.slice(0, shownCount).map((p) => (
                <ProviderCard key={p.npi} provider={p} />
              ))}
              {matching.length > shownCount && (
                <Button label="Show more" variant="neutral" onPress={() => setShownCount((n) => n + PAGE)} />
              )}
            </>
          )}

          <Text style={styles.footnote}>
            From the NPI Registry (CMS). Listings can be out of date, so call to check they’re taking new patients.
          </Text>
        </>
      )}
    </ResultsLayout>
  );
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <View style={styles.note}>
      <Icon name="info" size={14} color={colors.textSecondary} />
      <Text style={styles.noteText}>{children}</Text>
    </View>
  );
}

function InsuranceNote({ insurance }: { insurance: { provider: string; selfPay: boolean } }) {
  const text = insurance.selfPay
    ? 'Ask about self-pay prices when you call.'
    : insurance.provider.trim()
      ? `Ask whether they take ${insurance.provider.trim()} when you call.`
      : null;
  return text ? <Notice>{text}</Notice> : null;
}

function ProviderCard({ provider: p }: { provider: Provider }) {
  const name = p.credential ? `${p.name}, ${p.credential}` : p.name;
  const directions = () => openMapsSearch(`${p.name} ${p.address}`);
  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>{initials(p.name)}</Text>
        </View>
        <View style={styles.cardText}>
          <Text style={styles.name}>{name}</Text>
          <Text style={styles.detail}>{p.specialty}</Text>
          <Text style={styles.detail}>{p.address}</Text>
        </View>
      </View>
      {p.phone ? (
        <Button label={`Call to book · ${p.phone}`} onPress={() => Linking.openURL(`tel:${p.phone}`)} />
      ) : (
        <Button label="Get directions" onPress={directions} />
      )}
      {p.phone && (
        <Pressable accessibilityRole="link" hitSlop={8} onPress={directions} style={styles.linkRow}>
          <Text style={styles.link}>Directions</Text>
        </Pressable>
      )}
    </View>
  );
}

/** "MD", "M.D.", "D.O., MPH" → true; "FNP-BC", "PA-C" → false. */
function isPhysician(credential: string | null) {
  const parts = (credential ?? '').toUpperCase().replace(/\./g, '').split(/[\s,/;]+/);
  return parts.includes('MD') || parts.includes('DO');
}

/** "Marcella Allen" → "MA"; "Saratoga Hospital" → "SH". */
function initials(name: string) {
  return name
    .split(/\s+/)
    .filter((w) => /^[A-Za-z]/.test(w))
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 14,
    borderRadius: 14,
    backgroundColor: colors.brandPrimaryLight,
  },
  bannerIcon: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.bgSurface,
  },
  bannerText: { flex: 1, gap: 2 },
  bannerTitle: { fontFamily: fonts.semibold, fontSize: 15, color: colors.textPrimary },
  bannerSub: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary },
  zipField: { gap: 6 },
  zipLabel: { fontFamily: fonts.medium, fontSize: 14, color: colors.textPrimary },
  zipInput: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.borderField,
    backgroundColor: colors.bgSurface,
    fontFamily: fonts.regular,
    fontSize: 16,
    color: colors.textPrimary,
  },
  message: { gap: 12, alignItems: 'center', paddingVertical: 8 },
  muted: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 21, color: colors.textSecondary, textAlign: 'center' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  note: { flexDirection: 'row', alignItems: 'flex-start', gap: 6 },
  noteText: { flex: 1, fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.textSecondary },
  count: { fontFamily: fonts.medium, fontSize: 13, color: colors.textSecondary },
  card: { ...card, gap: 12 },
  cardHeader: { flexDirection: 'row', gap: 12 },
  avatar: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.bgMuted,
  },
  avatarText: { fontFamily: fonts.semibold, fontSize: 15, color: colors.textSecondary },
  cardText: { flex: 1, gap: 3 },
  name: { fontFamily: fonts.semibold, fontSize: 15, color: colors.textPrimary },
  detail: { fontFamily: fonts.regular, fontSize: 12, lineHeight: 17, color: colors.textSecondary },
  linkRow: { alignSelf: 'center' },
  link: { fontFamily: fonts.semibold, fontSize: 14, color: colors.brandPrimary },
  footnote: { fontFamily: fonts.regular, fontSize: 12, lineHeight: 18, color: colors.textSecondary, textAlign: 'center' },
});
