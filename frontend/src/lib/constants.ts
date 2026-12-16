// src/lib/constants.ts
// Konstanta baku 9 kota V1, 3 mode aktivitas, dan kunci penyimpanan browser

import type {
  ActivityMode,
  CityListItem,
  CitySlug,
  TimezoneIANA,
  TimezoneLabel,
} from "@/types/api";

export const DEFAULT_CITY_SLUG: CitySlug = "jakarta";
export const DEFAULT_ACTIVITY_MODE: ActivityMode = "olahraga_lari";

export const STORAGE_PREF_KEY = "jamsejuk_pref_v1";
export const STORAGE_FB_LOCKS_KEY = "jamsejuk_fb_locks_v1";
export const COOKIE_CITY_KEY = "jamsejuk_city";
export const COOKIE_MODE_KEY = "jamsejuk_mode";

export const FEEDBACK_LOCK_TTL_MS = 48 * 60 * 60 * 1000; // 48 jam
export const COOKIE_MAX_AGE_SECONDS = 365 * 24 * 60 * 60; // 1 tahun
export const ISR_REVALIDATE_SECONDS = 900; // 15 menit

export interface StaticCitySeed {
  slug: CitySlug;
  name: string;
  province: string;
  timezone: TimezoneIANA;
  tz_label: TimezoneLabel;
}

export const V1_CITIES: readonly StaticCitySeed[] = [
  {
    slug: "jakarta",
    name: "Jakarta",
    province: "DKI Jakarta",
    timezone: "Asia/Jakarta",
    tz_label: "WIB",
  },
  {
    slug: "bandung",
    name: "Bandung",
    province: "Jawa Barat",
    timezone: "Asia/Jakarta",
    tz_label: "WIB",
  },
  {
    slug: "surabaya",
    name: "Surabaya",
    province: "Jawa Timur",
    timezone: "Asia/Jakarta",
    tz_label: "WIB",
  },
  {
    slug: "yogyakarta",
    name: "Yogyakarta",
    province: "DI Yogyakarta",
    timezone: "Asia/Jakarta",
    tz_label: "WIB",
  },
  {
    slug: "semarang",
    name: "Semarang",
    province: "Jawa Tengah",
    timezone: "Asia/Jakarta",
    tz_label: "WIB",
  },
  {
    slug: "medan",
    name: "Medan",
    province: "Sumatera Utara",
    timezone: "Asia/Jakarta",
    tz_label: "WIB",
  },
  {
    slug: "denpasar",
    name: "Denpasar",
    province: "Bali",
    timezone: "Asia/Makassar",
    tz_label: "WITA",
  },
  {
    slug: "makassar",
    name: "Makassar",
    province: "Sulawesi Selatan",
    timezone: "Asia/Makassar",
    tz_label: "WITA",
  },
  {
    slug: "jayapura",
    name: "Jayapura",
    province: "Papua",
    timezone: "Asia/Jayapura",
    tz_label: "WIT",
  },
] as const;

export const V1_CITY_SLUGS: readonly CitySlug[] = V1_CITIES.map((c) => c.slug);

export const V1_CITY_MAP: Record<CitySlug, StaticCitySeed> = V1_CITIES.reduce(
  (acc, city) => {
    acc[city.slug] = city;
    return acc;
  },
  {} as Record<CitySlug, StaticCitySeed>
);

export const V1_FALLBACK_CITY_LIST: CityListItem[] = V1_CITIES.map((city) => ({
  slug: city.slug,
  name: city.name,
  province: city.province,
  timezone: city.timezone,
  tz_label: city.tz_label,
  active_source: "estimasi_model",
  active_station_count: 0,
}));

export const VALID_ACTIVITY_MODES: readonly ActivityMode[] = [
  "olahraga_lari",
  "komuter_motor",
  "santai_keluarga",
] as const;

export function isValidCitySlug(value: unknown): value is CitySlug {
  return (
    typeof value === "string" &&
    (V1_CITY_SLUGS as readonly string[]).includes(value)
  );
}

export function isValidActivityMode(value: unknown): value is ActivityMode {
  return (
    typeof value === "string" &&
    (VALID_ACTIVITY_MODES as readonly string[]).includes(value)
  );
}

export function resolveCitySlug(value: unknown): CitySlug {
  return isValidCitySlug(value) ? value : DEFAULT_CITY_SLUG;
}

export function resolveActivityMode(value: unknown): ActivityMode {
  return isValidActivityMode(value) ? value : DEFAULT_ACTIVITY_MODE;
}
