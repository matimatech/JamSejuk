// src/lib/storage.ts
// Pengelolaan tanpa login: jamsejuk_pref_v1, jamsejuk_fb_locks_v1 (prune > 48 jam), & sinkronisasi cookie

import {
  COOKIE_CITY_KEY,
  COOKIE_MAX_AGE_SECONDS,
  COOKIE_MODE_KEY,
  DEFAULT_ACTIVITY_MODE,
  DEFAULT_CITY_SLUG,
  FEEDBACK_LOCK_TTL_MS,
  isValidActivityMode,
  isValidCitySlug,
  STORAGE_FB_LOCKS_KEY,
  STORAGE_PREF_KEY,
} from "@/lib/constants";
import type { ActivityMode, CitySlug } from "@/types/api";

export interface JamSejukStoredPrefV1 {
  version: 1;
  city_slug: CitySlug;
  activity: ActivityMode;
  anon_client_id: string;
  updated_at_ms: number;
}

export interface FeedbackLockEntry {
  is_comfortable: boolean;
  locked_at_ms: number;
}

export interface JamSejukFeedbackLocksV1 {
  version: 1;
  locks: Record<string, FeedbackLockEntry>;
}

// Cadangan penyimpanan di memori tab bila browser memblokir akses localStorage
const memoryFallbackStore = new Map<string, string>();

function safeGetRawItem(key: string): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.localStorage.getItem(key);
  } catch {
    return memoryFallbackStore.get(key) ?? null;
  }
}

function safeSetRawItem(key: string, value: string): void {
  if (typeof window === "undefined") {
    return;
  }
  try {
    window.localStorage.setItem(key, value);
  } catch {
    memoryFallbackStore.set(key, value);
  }
}

export function generateAnonClientId(): string {
  if (
    typeof globalThis !== "undefined" &&
    globalThis.crypto &&
    typeof globalThis.crypto.randomUUID === "function"
  ) {
    return globalThis.crypto.randomUUID();
  }
  // Fallback UUID v4 kompatibel standar RFC 4122 (>= 8 karakter sesuai openapi.json)
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (ch) => {
    const r = Math.floor(Math.random() * 16);
    const v = ch === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export function syncPreferenceCookies(
  citySlug: CitySlug,
  activity: ActivityMode
): void {
  if (typeof document === "undefined") {
    return;
  }
  try {
    document.cookie = `${COOKIE_CITY_KEY}=${encodeURIComponent(citySlug)}; Path=/; Max-Age=${COOKIE_MAX_AGE_SECONDS}; SameSite=Lax`;
    document.cookie = `${COOKIE_MODE_KEY}=${encodeURIComponent(activity)}; Path=/; Max-Age=${COOKIE_MAX_AGE_SECONDS}; SameSite=Lax`;
  } catch {
    // Abaikan jika browser menonaktifkan cookie sepenuhnya
  }
}

export function readStoredPreference(): JamSejukStoredPrefV1 | null {
  const raw = safeGetRawItem(STORAGE_PREF_KEY);
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<JamSejukStoredPrefV1>;
    if (
      parsed &&
      isValidCitySlug(parsed.city_slug) &&
      isValidActivityMode(parsed.activity) &&
      typeof parsed.anon_client_id === "string" &&
      parsed.anon_client_id.length >= 8
    ) {
      return {
        version: 1,
        city_slug: parsed.city_slug,
        activity: parsed.activity,
        anon_client_id: parsed.anon_client_id,
        updated_at_ms:
          typeof parsed.updated_at_ms === "number"
            ? parsed.updated_at_ms
            : Date.now(),
      };
    }
  } catch {
    // Abaikan JSON rusak
  }
  return null;
}

export function saveUserPreference(
  citySlug: CitySlug,
  activity: ActivityMode,
  nowMs: number = Date.now()
): JamSejukStoredPrefV1 {
  const existing = readStoredPreference();
  const nextPref: JamSejukStoredPrefV1 = {
    version: 1,
    city_slug: citySlug,
    activity,
    anon_client_id: existing?.anon_client_id ?? generateAnonClientId(),
    updated_at_ms: nowMs,
  };
  safeSetRawItem(STORAGE_PREF_KEY, JSON.stringify(nextPref));
  syncPreferenceCookies(citySlug, activity);
  return nextPref;
}

export function ensureAnonClientId(
  fallbackCity: CitySlug = DEFAULT_CITY_SLUG,
  fallbackActivity: ActivityMode = DEFAULT_ACTIVITY_MODE
): string {
  const existing = readStoredPreference();
  if (existing) {
    return existing.anon_client_id;
  }
  const initialized = saveUserPreference(fallbackCity, fallbackActivity);
  return initialized.anon_client_id;
}

export function buildFeedbackLockKey(
  citySlug: CitySlug,
  activity: ActivityMode,
  hourSlotUtc: string
): string {
  return `${citySlug}:${activity}:${hourSlotUtc}`;
}

export function pruneExpiredFeedbackLocks(
  locks: Record<string, FeedbackLockEntry>,
  nowMs: number = Date.now()
): Record<string, FeedbackLockEntry> {
  const pruned: Record<string, FeedbackLockEntry> = {};
  for (const [key, entry] of Object.entries(locks)) {
    if (
      entry &&
      typeof entry.is_comfortable === "boolean" &&
      typeof entry.locked_at_ms === "number" &&
      nowMs - entry.locked_at_ms <= FEEDBACK_LOCK_TTL_MS
    ) {
      pruned[key] = entry;
    }
  }
  return pruned;
}

export function readAndPruneFeedbackLocks(
  nowMs: number = Date.now()
): JamSejukFeedbackLocksV1 {
  const raw = safeGetRawItem(STORAGE_FB_LOCKS_KEY);
  if (!raw) {
    return { version: 1, locks: {} };
  }
  try {
    const parsed = JSON.parse(raw) as Partial<JamSejukFeedbackLocksV1>;
    const incomingLocks =
      parsed && typeof parsed.locks === "object" && parsed.locks !== null
        ? parsed.locks
        : {};
    const cleanLocks = pruneExpiredFeedbackLocks(incomingLocks, nowMs);
    const normalized: JamSejukFeedbackLocksV1 = {
      version: 1,
      locks: cleanLocks,
    };
    if (Object.keys(cleanLocks).length !== Object.keys(incomingLocks).length) {
      safeSetRawItem(STORAGE_FB_LOCKS_KEY, JSON.stringify(normalized));
    }
    return normalized;
  } catch {
    return { version: 1, locks: {} };
  }
}

export function getFeedbackLock(
  citySlug: CitySlug,
  activity: ActivityMode,
  hourSlotUtc: string,
  nowMs: number = Date.now()
): FeedbackLockEntry | null {
  const state = readAndPruneFeedbackLocks(nowMs);
  const key = buildFeedbackLockKey(citySlug, activity, hourSlotUtc);
  return state.locks[key] ?? null;
}

export function setFeedbackLock(
  citySlug: CitySlug,
  activity: ActivityMode,
  hourSlotUtc: string,
  isComfortable: boolean,
  nowMs: number = Date.now()
): FeedbackLockEntry {
  const state = readAndPruneFeedbackLocks(nowMs);
  const key = buildFeedbackLockKey(citySlug, activity, hourSlotUtc);
  const entry: FeedbackLockEntry = {
    is_comfortable: isComfortable,
    locked_at_ms: nowMs,
  };
  state.locks[key] = entry;
  safeSetRawItem(STORAGE_FB_LOCKS_KEY, JSON.stringify(state));
  return entry;
}

export function removeFeedbackLock(
  citySlug: CitySlug,
  activity: ActivityMode,
  hourSlotUtc: string,
  nowMs: number = Date.now()
): void {
  const state = readAndPruneFeedbackLocks(nowMs);
  const key = buildFeedbackLockKey(citySlug, activity, hourSlotUtc);
  if (key in state.locks) {
    delete state.locks[key];
    safeSetRawItem(STORAGE_FB_LOCKS_KEY, JSON.stringify(state));
  }
}
