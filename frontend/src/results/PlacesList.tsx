// Nearby places from the backend's Google Places search (/providers/nearby), used by
// 3.3 Find care and 3.5 Pharmacy. Asks for the phone's location only when shown.
import * as Location from 'expo-location';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import { api, Place } from '@/api/client';
import { card, colors, fonts } from '@/theme';
import { Button } from '@/components/Button';
import { Icon } from '@/components/Icon';

export interface Coords {
  latitude: number;
  longitude: number;
}

export type NearbyState =
  | { status: 'loading' }
  | { status: 'denied' }
  | { status: 'error' }
  | { status: 'done'; places: Place[]; here: Coords };

/** Opens the phone's maps app with a search, e.g. "urgent care near me". */
export function openMapsSearch(query: string) {
  Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`);
}

/** Straight-line distance in miles. */
export function distanceMiles(a: Coords, b: Coords) {
  const rad = (d: number) => (d * Math.PI) / 180;
  const h =
    Math.sin(rad(b.latitude - a.latitude) / 2) ** 2 +
    Math.cos(rad(a.latitude)) * Math.cos(rad(b.latitude)) * Math.sin(rad(b.longitude - a.longitude) / 2) ** 2;
  return 3958.8 * 2 * Math.asin(Math.sqrt(h));
}

/** Asks for the location, then searches near it. `reload` tries again. */
export function useNearbyPlaces(query: string) {
  const [state, setState] = useState<NearbyState>({ status: 'loading' });

  const reload = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      const { granted } = await Location.requestForegroundPermissionsAsync();
      if (!granted) return setState({ status: 'denied' });
      const { coords } = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      const places = await api.nearbyProviders(query, coords.latitude, coords.longitude);
      setState({ status: 'done', places, here: coords });
    } catch {
      // Usually GOOGLE_PLACES_API_KEY isn't set on the backend (503), or the backend can't be reached
      setState({ status: 'error' });
    }
  }, [query]);

  useEffect(() => {
    reload();
  }, [reload]);

  return { state, reload };
}

/** "Search in Maps" fallback, shown under every list and when the search fails. */
export function MapsSearchButton({ query }: { query: string }) {
  return (
    <Button label={`Search “${query}” in Maps`} variant="neutral" icon="search" onPress={() => openMapsSearch(`${query} near me`)} />
  );
}

/**
 * Loading, location-off, error and no-results messages. Renders nothing once there are
 * places to show.
 */
export function NearbyStatus({ state, query, onRetry }: { state: NearbyState; query: string; onRetry: () => void }) {
  if (state.status === 'loading') {
    return (
      <View style={styles.message}>
        <ActivityIndicator color={colors.brandPrimary} />
        <Text style={styles.messageText}>Finding places near you…</Text>
      </View>
    );
  }
  if (state.status === 'done' && state.places.length > 0) return null;
  const text = {
    denied: 'Location is off, so we can’t search near you. You can search in your maps app instead.',
    error: 'We couldn’t load nearby places right now. You can search in your maps app instead.',
    done: 'No places found nearby. Try searching in your maps app.',
  }[state.status];
  return (
    <View style={styles.message}>
      <Text style={styles.messageText}>{text}</Text>
      <MapsSearchButton query={query} />
      {state.status !== 'done' && (
        <Pressable accessibilityRole="button" onPress={onRetry} hitSlop={8}>
          <Text style={styles.link}>Try again</Text>
        </Pressable>
      )}
    </View>
  );
}

/** A plain list of nearby places with Call and Directions (starting point for 3.5 Pharmacy). */
export function PlacesList({ query }: { query: string }) {
  const { state, reload } = useNearbyPlaces(query);
  if (state.status !== 'done' || state.places.length === 0) {
    return <NearbyStatus state={state} query={query} onRetry={reload} />;
  }
  return (
    <View style={styles.list}>
      {state.places.map((place) => (
        <PlaceCard key={place.id} place={place} />
      ))}
      <MapsSearchButton query={query} />
    </View>
  );
}

function PlaceCard({ place }: { place: Place }) {
  const name = place.displayName?.text ?? 'Unnamed place';
  const phone = place.nationalPhoneNumber;
  return (
    <View style={styles.card}>
      <Text style={styles.name}>{name}</Text>
      {place.formattedAddress && <Text style={styles.detail}>{place.formattedAddress}</Text>}
      {place.rating !== undefined && <Text style={styles.detail}>Rating {place.rating.toFixed(1)} / 5</Text>}
      <View style={styles.actions}>
        {phone && (
          <Pressable accessibilityRole="button" style={styles.action} onPress={() => Linking.openURL(`tel:${phone}`)}>
            <Icon name="message" size={16} color={colors.brandPrimary} />
            <Text style={styles.actionText}>Call</Text>
          </Pressable>
        )}
        <Pressable
          accessibilityRole="button"
          style={styles.action}
          onPress={() => openMapsSearch(`${name} ${place.formattedAddress ?? ''}`)}
        >
          <Icon name="chevron-right" size={16} color={colors.brandPrimary} />
          <Text style={styles.actionText}>Directions</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  list: { gap: 12 },
  message: { gap: 12, alignItems: 'center', paddingVertical: 8 },
  messageText: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 21, color: colors.textSecondary, textAlign: 'center' },
  link: { fontFamily: fonts.semibold, fontSize: 14, color: colors.brandPrimary },
  card: { ...card, gap: 4 },
  name: { fontFamily: fonts.semibold, fontSize: 16, color: colors.textPrimary },
  detail: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 19, color: colors.textSecondary },
  actions: { flexDirection: 'row', gap: 16, marginTop: 8 },
  action: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  actionText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.brandPrimary },
});
