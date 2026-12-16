from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


def normalize_utc_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("Timestamp kosong tidak sah.")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
    else:
        raise TypeError(f"Tipe timestamp tidak didukung: {type(value)!r}")

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_epa_us_aqi_from_pm25(pm25_ugm3: float) -> int:
    """US EPA linear breakpoint conversion matching SCORING_METHODOLOGY.md Section 3.2."""
    p = float(pm25_ugm3)
    if p <= 0.0:
        raw = 0.0
    elif p <= 12.0:
        raw = (50.0 / 12.0) * p
    elif p <= 35.4:
        raw = 50.0 + ((p - 12.0) / 23.4) * 50.0
    elif p <= 55.4:
        raw = 100.0 + ((p - 35.4) / 20.0) * 50.0
    elif p <= 150.4:
        raw = 150.0 + ((p - 55.4) / 95.0) * 50.0
    elif p <= 250.4:
        raw = 200.0 + ((p - 150.4) / 100.0) * 100.0
    else:
        raw = min(500.0, 300.0 + ((p - 250.4) / 250.0) * 200.0)
    return int(math.floor(raw + 0.5))


class CityReference(BaseModel):
    city_slug: str = Field(min_length=2, max_length=32)
    city_name: str = Field(min_length=2, max_length=64)
    province: str = Field(min_length=2, max_length=64)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    timezone: str
    tz_label: str
    search_radius_km: float = Field(gt=0.0, le=25.0)
    display_order: int = Field(ge=1)


class BronzeWeatherRecord(BaseModel):
    city_slug: str = Field(min_length=2, max_length=32)
    hour_slot_utc: datetime
    temp_c: float = Field(ge=-50.0, le=65.0)
    apparent_temp_c: float = Field(ge=-50.0, le=75.0)
    rain_prob_pct: int = Field(ge=0, le=100)
    precip_mm: float = Field(ge=0.0)
    uv_index: float = Field(ge=0.0)
    wind_kmh: float = Field(ge=0.0)
    ingested_at_utc: datetime

    @field_validator("hour_slot_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _ensure_utc(cls, value: Any) -> datetime:
        return normalize_utc_timestamp(value)


class BronzeAirRecord(BaseModel):
    city_slug: str = Field(min_length=2, max_length=32)
    hour_slot_utc: datetime
    model_pm25_ugm3: float = Field(ge=0.0)
    model_pm10_ugm3: float | None = Field(default=None, ge=0.0)
    model_us_aqi: int = Field(ge=0, le=500)
    ingested_at_utc: datetime

    @field_validator("hour_slot_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _ensure_utc(cls, value: Any) -> datetime:
        return normalize_utc_timestamp(value)


class BronzeOpenAQSensorRecord(BaseModel):
    """Raw OpenAQ v3 hourly reading; extreme or null raw_pm25_ugm3 values pass to Bronze for Silver DQ auditing."""

    city_slug: str = Field(min_length=2, max_length=32)
    location_id: int
    sensor_id: int
    station_name: str
    provider_name: str
    station_lat: float = Field(ge=-90.0, le=90.0)
    station_lon: float = Field(ge=-180.0, le=180.0)
    distance_m: float = Field(ge=0.0)
    hour_slot_utc: datetime
    measured_at_utc: datetime
    raw_pm25_ugm3: float | None = None
    ingested_at_utc: datetime

    @field_validator("hour_slot_utc", "measured_at_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _ensure_utc(cls, value: Any) -> datetime:
        return normalize_utc_timestamp(value)


class BronzeUserFeedbackRecord(BaseModel):
    feedback_id: str = Field(min_length=2, max_length=64)
    city_slug: str = Field(min_length=2, max_length=32)
    activity: str
    hour_slot_utc: datetime
    is_comfortable: bool
    displayed_score: int = Field(ge=0, le=100)
    data_source_type: str
    anon_client_id: str
    created_at_utc: datetime

    @field_validator("hour_slot_utc", "created_at_utc", mode="before")
    @classmethod
    def _ensure_utc(cls, value: Any) -> datetime:
        return normalize_utc_timestamp(value)
