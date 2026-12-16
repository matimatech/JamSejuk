-- =============================================================================
-- JamSejuk Serving Database Schema (PostgreSQL - jamsejuk_serving)
-- Migration: 001_init_serving.sql
-- Acuan kontrak: docs/architecture/API_CONTRACT.md
-- =============================================================================

CREATE TABLE IF NOT EXISTS gold_cities (
    city_slug               VARCHAR(32) PRIMARY KEY,
    city_name               VARCHAR(64) NOT NULL,
    province                VARCHAR(64) NOT NULL,
    latitude                DOUBLE PRECISION NOT NULL,
    longitude               DOUBLE PRECISION NOT NULL,
    timezone                VARCHAR(32) NOT NULL,
    tz_label                VARCHAR(8)  NOT NULL,
    active_source           VARCHAR(24) NOT NULL CHECK (active_source IN ('sensor_fisik', 'estimasi_model')),
    active_station_count    INTEGER     NOT NULL DEFAULT 0,
    provider_summary        VARCHAR(128) NOT NULL,
    display_order           INTEGER     NOT NULL DEFAULT 100,
    updated_at_utc          TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS gold_hourly_scores (
    city_slug               VARCHAR(32) NOT NULL REFERENCES gold_cities(city_slug) ON DELETE CASCADE,
    activity                VARCHAR(24) NOT NULL CHECK (activity IN ('olahraga_lari', 'komuter_motor', 'santai_keluarga')),
    hour_slot_utc           TIMESTAMPTZ NOT NULL,
    hour_local_label        CHAR(5)     NOT NULL,
    local_date              DATE        NOT NULL,
    is_active_window        BOOLEAN     NOT NULL,
    comfort_score           SMALLINT    NOT NULL CHECK (comfort_score BETWEEN 0 AND 100),
    is_safety_capped        BOOLEAN     NOT NULL DEFAULT FALSE,
    safety_cap_reason       VARCHAR(64),
    data_source_type        VARCHAR(24) NOT NULL CHECK (data_source_type IN ('sensor_fisik', 'estimasi_model')),
    apparent_temp_c         NUMERIC(4,1) NOT NULL,
    temp_c                  NUMERIC(4,1) NOT NULL,
    us_aqi                  SMALLINT    NOT NULL,
    pm25_ugm3               NUMERIC(6,2) NOT NULL,
    rain_prob_pct           SMALLINT    NOT NULL CHECK (rain_prob_pct BETWEEN 0 AND 100),
    precip_mm               NUMERIC(5,2) NOT NULL DEFAULT 0,
    uv_index                NUMERIC(4,1) NOT NULL,
    wind_kmh                NUMERIC(5,1) NOT NULL,
    hour_reason_text        VARCHAR(180) NOT NULL,
    updated_at_utc          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (city_slug, activity, hour_slot_utc)
);

CREATE INDEX IF NOT EXISTS idx_gold_hourly_lookup
    ON gold_hourly_scores (city_slug, activity, local_date, hour_slot_utc);

CREATE TABLE IF NOT EXISTS gold_daily_decisions (
    city_slug               VARCHAR(32) NOT NULL REFERENCES gold_cities(city_slug) ON DELETE CASCADE,
    activity                VARCHAR(24) NOT NULL CHECK (activity IN ('olahraga_lari', 'komuter_motor', 'santai_keluarga')),
    horizon_mode            VARCHAR(16) NOT NULL CHECK (horizon_mode IN ('hari_ini', 'besok')),
    target_date_local       DATE        NOT NULL,
    decision_status         VARCHAR(24) NOT NULL CHECK (decision_status IN ('ideal', 'compromise', 'no_ideal_window')),
    data_source_type        VARCHAR(24) NOT NULL CHECK (data_source_type IN ('sensor_fisik', 'estimasi_model')),
    fallback_active         BOOLEAN     NOT NULL DEFAULT FALSE,
    badge_text              VARCHAR(140) NOT NULL,
    best_windows_json       JSONB       NOT NULL,
    least_risk_window_json  JSONB,
    avoid_windows_json      JSONB       NOT NULL,
    pipeline_updated_at_utc TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (city_slug, activity, horizon_mode)
);

CREATE TABLE IF NOT EXISTS app_user_feedback (
    feedback_id             VARCHAR(36) PRIMARY KEY,
    city_slug               VARCHAR(32) NOT NULL,
    activity                VARCHAR(24) NOT NULL CHECK (activity IN ('olahraga_lari', 'komuter_motor', 'santai_keluarga')),
    hour_slot_utc           TIMESTAMPTZ NOT NULL,
    is_comfortable          BOOLEAN     NOT NULL,
    displayed_score         SMALLINT    NOT NULL CHECK (displayed_score BETWEEN 0 AND 100),
    data_source_type        VARCHAR(24) NOT NULL CHECK (data_source_type IN ('sensor_fisik', 'estimasi_model')),
    anon_client_id          VARCHAR(64) NOT NULL,
    created_at_utc          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_feedback_once_per_slot
        UNIQUE (anon_client_id, city_slug, activity, hour_slot_utc)
);

CREATE INDEX IF NOT EXISTS idx_feedback_created_at
    ON app_user_feedback (created_at_utc);
