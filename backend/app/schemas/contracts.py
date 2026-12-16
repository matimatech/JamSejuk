from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class ActivityMode(str, Enum):
    olahraga_lari = "olahraga_lari"
    komuter_motor = "komuter_motor"
    santai_keluarga = "santai_keluarga"


class TimezoneIANA(str, Enum):
    asia_jakarta = "Asia/Jakarta"
    asia_makassar = "Asia/Makassar"
    asia_jayapura = "Asia/Jayapura"


class TimezoneLabel(str, Enum):
    wib = "WIB"
    wita = "WITA"
    wit = "WIT"


class DataSourceType(str, Enum):
    sensor_fisik = "sensor_fisik"
    estimasi_model = "estimasi_model"


class DecisionStatus(str, Enum):
    ideal = "ideal"
    compromise = "compromise"
    no_ideal_window = "no_ideal_window"


class FreshnessStatus(str, Enum):
    fresh = "fresh"
    stale_warning = "stale_warning"
    stale_critical = "stale_critical"


class HorizonMode(str, Enum):
    hari_ini = "hari_ini"
    besok = "besok"


ACTIVITY_DISPLAY_LABELS: dict[ActivityMode, str] = {
    ActivityMode.olahraga_lari: "Olahraga / Lari",
    ActivityMode.komuter_motor: "Komuter Motor",
    ActivityMode.santai_keluarga: "Santai / Keluarga",
}


class ApiErrorDetail(BaseModel):
    code: str
    message: str


class ApiErrorEnvelope(BaseModel):
    error: ApiErrorDetail


# 1. GET /api/v1/cities
class CityListItem(BaseModel):
    slug: str
    name: str
    province: str
    timezone: TimezoneIANA
    tz_label: TimezoneLabel
    active_source: DataSourceType
    active_station_count: int = Field(ge=0)


class CitiesListResponse(BaseModel):
    updated_at_utc: str
    default_city_slug: str = "jakarta"
    cities: list[CityListItem]


# 2. GET /api/v1/cities/{city_slug}/recommendations
class CitySummary(BaseModel):
    slug: str
    name: str
    province: str
    timezone: TimezoneIANA
    tz_label: TimezoneLabel


class HorizonInfo(BaseModel):
    mode: HorizonMode
    label: str
    target_date_local: str


class FreshnessInfo(BaseModel):
    updated_at_utc: str
    updated_at_local: str
    updated_time_short: str
    age_minutes: int = Field(ge=0)
    status: FreshnessStatus


class DataSourceInfo(BaseModel):
    type: DataSourceType
    fallback_active: bool
    badge_text: str


class WindowMetrics(BaseModel):
    apparent_temp_c: float
    us_aqi: int
    pm25_ugm3: float
    rain_prob_pct: int = Field(ge=0, le=100)
    uv_index: float
    wind_kmh: float


class BestWindowItem(BaseModel):
    rank: int = Field(ge=1, le=2)
    start_local: str
    end_local: str
    hour_slot_utc: str
    comfort_score: int = Field(ge=0, le=100)
    reason_text: str
    metrics: WindowMetrics


class LeastRiskWindowItem(BaseModel):
    rank: int | None = 1
    start_local: str
    end_local: str
    hour_slot_utc: str
    comfort_score: int = Field(ge=0, le=100)
    reason_text: str
    metrics: WindowMetrics


class AvoidWindowItem(BaseModel):
    start_local: str
    end_local: str
    worst_score: int = Field(ge=0, le=100)
    reason_text: str


class HourlyStripItem(BaseModel):
    hour_local: str
    hour_slot_utc: str
    comfort_score: int = Field(ge=0, le=100)
    is_safety_capped: bool
    apparent_temp_c: float
    us_aqi: int
    rain_prob_pct: int = Field(ge=0, le=100)


class RecommendationResponse(BaseModel):
    city: CitySummary
    activity: ActivityMode
    horizon: HorizonInfo
    freshness: FreshnessInfo
    data_source: DataSourceInfo
    decision_status: DecisionStatus
    best_windows: list[BestWindowItem]
    least_risk_window: LeastRiskWindowItem | None = None
    avoid_windows: list[AvoidWindowItem]
    hourly_strip: list[HourlyStripItem]


# 3. GET /api/v1/cities/{city_slug}/share-meta
class SeoMetadataPayload(BaseModel):
    title: str
    description: str
    canonical_path: str


class ShareCardPayload(BaseModel):
    og_image_path: str
    headline_window: str
    headline_score: int = Field(ge=0, le=100)
    headline_reason: str
    avoid_summary: str | None = None
    source_badge: str
    whatsapp_text: str


class ShareMetaResponse(BaseModel):
    city_slug: str
    city_name: str
    tz_label: TimezoneLabel
    activity: ActivityMode
    activity_label: str
    horizon_mode: HorizonMode = HorizonMode.hari_ini
    horizon_label: str = "Hari Ini"
    decision_status: DecisionStatus
    slot_version: str
    seo: SeoMetadataPayload
    share_card: ShareCardPayload


# 4. POST /api/v1/feedback
class FeedbackCreateRequest(BaseModel):
    city_slug: str = Field(min_length=2, max_length=32)
    activity: ActivityMode
    hour_slot_utc: str
    is_comfortable: bool
    displayed_score: int = Field(ge=0, le=100)
    data_source_type: DataSourceType
    anon_client_id: str = Field(min_length=8, max_length=64)

    @field_validator("hour_slot_utc")
    @classmethod
    def validate_iso_utc(cls, value: str) -> str:
        normalized = value.strip()
        if normalized.endswith("Z"):
            dt = datetime.fromisoformat(normalized.replace("Z", "+00:00"))
        else:
            dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            raise ValueError("hour_slot_utc harus menyertakan zona waktu UTC (misal berakhiran Z).")
        return dt.astimezone(datetime.fromisoformat("2000-01-01T00:00:00+00:00").tzinfo).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )


class FeedbackCreateResponse(BaseModel):
    recorded: bool
    duplicate_ignored: bool
    feedback_id: str | None = None
    message: str


# 5. Health & Internal Cache Warm
class HealthResponse(BaseModel):
    status: str
    storage_backend: str
    db_connected: bool
    cache_entries: int
    pipeline_age_minutes: int | None = None


class CacheWarmResponse(BaseModel):
    cleared_entries: int
    warmed_entries: int
    status: str
