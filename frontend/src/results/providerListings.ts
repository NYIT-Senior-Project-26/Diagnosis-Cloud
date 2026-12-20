// Google Places listings for Find care (3.3) providers: their website, and whether the practice
// is permanently closed (those are hidden). Looked up once per provider per app session, only
// for the providers on screen; the doctor PDF (4.4) reads the same cache.
import { useEffect, useState } from 'react';

import { api, Provider, ProviderListing } from '@/api/client';

const EMPTY: ProviderListing = { website: null, permanently_closed: false };
const cache = new Map<string, ProviderListing>();
const pending = new Set<string>();
/** Screens to re-render when a lookup finishes (also ones opened after it started). */
const listeners = new Set<() => void>();

/** A listing already looked up this session, if any. */
export function cachedListing(npi: string): ProviderListing | undefined {
  return cache.get(npi);
}

function lookUp(p: Provider) {
  if (cache.has(p.npi) || pending.has(p.npi)) return;
  pending.add(p.npi);
  api
    .providerListing(p)
    // No Places key (503) or no connection: show the provider without a website.
    .catch(() => EMPTY)
    .then((listing) => {
      cache.set(p.npi, listing);
      pending.delete(p.npi);
      listeners.forEach((notify) => notify());
    });
}

/** Looks up listings for `providers` that aren't cached yet; returns a reader for what's known. */
export function useProviderListings(providers: Provider[]) {
  const [, rerender] = useState(0);
  const key = providers.map((p) => p.npi).join(',');

  useEffect(() => {
    const notify = () => rerender((n) => n + 1);
    listeners.add(notify);
    return () => {
      listeners.delete(notify);
    };
  }, []);

  useEffect(() => {
    providers.forEach(lookUp);
    // `key` covers the providers' identities.
  }, [key]);

  return cachedListing;
}
