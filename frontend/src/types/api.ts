// src/types/api.ts
// Kontrak TypeScript 1:1 terhadap docs/architecture/API_CONTRACT.md & openapi.json

export type CitySlug =
  | "jakarta"
  | "bandung"
  | "surabaya"
  | "yogyakarta"
  | "semarang"
  | "medan"
  | "denpasar"
  | "makassar"
  | "jayapura";

export type ActivityMode =
  | "olahraga_lari"
  | "komuter_motor"
  | "santai_keluarga";

export type TimezoneIANA =
  | "Asia/Jakarta"
  | "Asia/Makassar"
  | "Asia/Jayapura";

export type TimezoneLabel = "WIB" | "WITA" | "WIT";

export type DataSourceType = "sensor_fisik" | "estimasi_model";

export type DecisionStatus = "ideal" | "compromise" | "no_ideal_window";

export type FreshnessStatus = "fresh" | "stale_warning" | "stale_critical";

export type HorizonMode = "hari_ini" | "besok";

// 1. GET /api/v1/cities
export interface CityListItem {
  slug: CitySlug;
  name: string;
  province: string;
  timezone: TimezoneIANA;
  tz_label: TimezoneLabel;
  active_source: DataSourceType;
  active_station_count: number;
}

export interface CitiesListResponse {
  updated_at_utc: string;
  default_city_slug: CitySlug;
  cities: CityListItem[];
}

// 2. GET /api/v1/cities/{city_slug}/recommendations
export interface CitySummary {
  slug: CitySlug;
  name: string;
  province: string;
  timezone: TimezoneIANA;
  tz_label: TimezoneLabel;
}

export interface HorizonInfo {
  mode: HorizonMode;
  label: string;
  target_date_local: string; // Format 'YYYY-MM-DD' lokal kota tujuan
}

export interface FreshnessInfo {
  updated_at_utc: string;
  updated_at_local: string;
  updated_time_short: string; // Contoh: '15:04 WIB' (tampilkan apa adanya!)
  age_minutes: number;
  status: FreshnessStatus;
}

export interface DataSourceInfo {
  type: DataSourceType;
  fallback_active: boolean;
  badge_text: string;
}

export interface WindowMetrics {
  apparent_temp_c: number;
  us_aqi: number;
  pm25_ugm3: number;
  rain_prob_pct: number;
  uv_index: number;
  wind_kmh: number;
}

export interface BestWindowItem {
  rank: 1 | 2;
  start_local: string; // Format 'HH:MM' lokal kota tujuan
  end_local: string; // Format 'HH:MM' lokal kota tujuan
  hour_slot_utc: string; // Kunci ISO UTC untuk idempotency feedback
  comfort_score: number; // 0..100
  reason_text: string;
  metrics: WindowMetrics;
}

export interface LeastRiskWindowItem {
  rank?: number | null;
  start_local: string;
  end_local: string;
  hour_slot_utc: string;
  comfort_score: number;
  reason_text: string;
  metrics: WindowMetrics;
}

export interface AvoidWindowItem {
  start_local: string;
  end_local: string;
  worst_score: number;
  reason_text: string;
}

export interface HourlyStripItem {
  hour_local: string; // Format 'HH:MM' lokal kota tujuan
  hour_slot_utc: string;
  comfort_score: number;
  is_safety_capped: boolean;
  apparent_temp_c: number;
  us_aqi: number;
  rain_prob_pct: number;
}

export interface RecommendationResponse {
  city: CitySummary;
  activity: ActivityMode;
  horizon: HorizonInfo;
  freshness: FreshnessInfo;
  data_source: DataSourceInfo;
  decision_status: DecisionStatus;
  best_windows: BestWindowItem[];
  least_risk_window: LeastRiskWindowItem | null;
  avoid_windows: AvoidWindowItem[];
  hourly_strip: HourlyStripItem[];
}

// 3. GET /api/v1/cities/{city_slug}/share-meta
export interface SeoMetadataPayload {
  title: string;
  description: string;
  canonical_path: string;
}

export interface ShareCardPayload {
  og_image_path: string;
  headline_window: string;
  headline_score: number;
  headline_reason: string;
  avoid_summary: string | null;
  source_badge: string;
  whatsapp_text: string;
}

export interface ShareMetaResponse {
  city_slug: CitySlug;
  city_name: string;
  tz_label: TimezoneLabel;
  activity: ActivityMode;
  activity_label: string;
  horizon_mode?: HorizonMode;
  horizon_label?: string;
  decision_status: DecisionStatus;
  slot_version: string; // Format 'YYYYMMDDHH'
  seo: SeoMetadataPayload;
  share_card: ShareCardPayload;
}

// 4. POST /api/v1/feedback
export interface FeedbackCreateRequest {
  city_slug: CitySlug;
  activity: ActivityMode;
  hour_slot_utc: string;
  is_comfortable: boolean;
  displayed_score: number;
  data_source_type: DataSourceType;
  anon_client_id: string;
}

export interface FeedbackCreateResponse {
  recorded: boolean;
  duplicate_ignored: boolean;
  feedback_id?: string | null;
  message: string;
}

// 5. GET /api/v1/health & POST /api/v1/internal/cache/warm
export interface HealthResponse {
  status: string;
  storage_backend: string;
  db_connected: boolean;
  cache_entries: number;
  pipeline_age_minutes?: number | null;
}

export interface CacheWarmResponse {
  cleared_entries: number;
  warmed_entries: number;
  status: string;
}

// 6. Standar Error Envelope
export interface ApiErrorDetail {
  code: string;
  message: string;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}
