from __future__ import annotations

import json
import logging
import sqlite3
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
import httpx
import psycopg

from ingestion.config import (
    REPO_ROOT,
    PipelineConfig,
    resolve_sqlite_url_to_path,
)

logger = logging.getLogger("jamsejuk.sync")

SQLITE_SERVING_DDL = """
CREATE TABLE IF NOT EXISTS gold_cities (
    city_slug               TEXT PRIMARY KEY,
    city_name               TEXT NOT NULL,
    province                TEXT NOT NULL,
    latitude                REAL NOT NULL,
    longitude               REAL NOT NULL,
    timezone                TEXT NOT NULL,
    tz_label                TEXT NOT NULL,
    active_source           TEXT NOT NULL CHECK (active_source IN ('sensor_fisik', 'estimasi_model')),
    active_station_count    INTEGER NOT NULL DEFAULT 0,
    provider_summary        TEXT NOT NULL,
    display_order           INTEGER NOT NULL DEFAULT 100,
    updated_at_utc          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS gold_hourly_scores (
    city_slug               TEXT NOT NULL,
    activity                TEXT NOT NULL,
    hour_slot_utc           TEXT NOT NULL,
    hour_local_label        TEXT NOT NULL,
    local_date              TEXT NOT NULL,
    is_active_window        INTEGER NOT NULL,
    comfort_score           INTEGER NOT NULL,
    is_safety_capped        INTEGER NOT NULL DEFAULT 0,
    safety_cap_reason       TEXT,
    data_source_type        TEXT NOT NULL,
    apparent_temp_c         REAL NOT NULL,
    temp_c                  REAL NOT NULL,
    us_aqi                  INTEGER NOT NULL,
    pm25_ugm3               REAL NOT NULL,
    rain_prob_pct           INTEGER NOT NULL,
    precip_mm               REAL NOT NULL DEFAULT 0,
    uv_index                REAL NOT NULL,
    wind_kmh                REAL NOT NULL,
    hour_reason_text        TEXT NOT NULL,
    updated_at_utc          TEXT NOT NULL,
    PRIMARY KEY (city_slug, activity, hour_slot_utc)
);

CREATE INDEX IF NOT EXISTS idx_gold_hourly_lookup
    ON gold_hourly_scores (city_slug, activity, local_date, hour_slot_utc);

CREATE TABLE IF NOT EXISTS gold_daily_decisions (
    city_slug               TEXT NOT NULL,
    activity                TEXT NOT NULL,
    horizon_mode            TEXT NOT NULL,
    target_date_local       TEXT NOT NULL,
    decision_status         TEXT NOT NULL,
    data_source_type        TEXT NOT NULL,
    fallback_active         INTEGER NOT NULL DEFAULT 0,
    badge_text              TEXT NOT NULL,
    best_windows_json       TEXT NOT NULL,
    least_risk_window_json  TEXT,
    avoid_windows_json      TEXT NOT NULL,
    pipeline_updated_at_utc TEXT NOT NULL,
    PRIMARY KEY (city_slug, activity, horizon_mode)
);

CREATE TABLE IF NOT EXISTS app_user_feedback (
    feedback_id             TEXT PRIMARY KEY,
    city_slug               TEXT NOT NULL,
    activity                TEXT NOT NULL,
    hour_slot_utc           TEXT NOT NULL,
    is_comfortable          INTEGER NOT NULL,
    displayed_score         INTEGER NOT NULL,
    data_source_type        TEXT NOT NULL,
    anon_client_id          TEXT NOT NULL,
    created_at_utc          TEXT NOT NULL,
    CONSTRAINT uq_feedback_once_per_slot
        UNIQUE (anon_client_id, city_slug, activity, hour_slot_utc)
);
"""


def _to_utc_datetime(val: Any) -> datetime:
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc)
    text = str(val).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_utc_iso(val: Any) -> str:
    return _to_utc_datetime(val).strftime("%Y-%m-%dT%H:%M:%SZ")


def _to_date_iso(val: Any) -> str:
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val).strip()[:10]


def _to_float(val: Any) -> float:
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _normalize_json_str(val: Any, allow_null: bool = False) -> str | None:
    if val is None:
        return None if allow_null else "[]"
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    text = str(val).strip()
    if not text or text == "null":
        return None if allow_null else "[]"
    parsed = json.loads(text)
    if parsed is None:
        return None if allow_null else "[]"
    return json.dumps(parsed, ensure_ascii=False)


def read_gold_tables_from_duckdb(
    duckdb_path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    if not duckdb_path.is_file():
        raise FileNotFoundError(
            f"Database DuckDB tidak ditemukan di {duckdb_path}. Jalankan dbt build terlebih dahulu."
        )

    conn = duckdb.connect(str(duckdb_path), read_only=True)
    try:
        conn.execute("SET TimeZone = 'UTC';")

        cities_cur = conn.execute(
            """
            SELECT
                city_slug, city_name, province, latitude, longitude,
                timezone, tz_label, active_source, active_station_count,
                provider_summary, display_order, updated_at_utc
            FROM gold_cities
            ORDER BY display_order ASC
            """
        )
        cities_cols = [d[0] for d in cities_cur.description]
        gold_cities = [dict(zip(cities_cols, row)) for row in cities_cur.fetchall()]

        hourly_cur = conn.execute(
            """
            SELECT
                city_slug, activity, hour_slot_utc, hour_local_label,
                local_date, is_active_window, comfort_score, is_safety_capped,
                safety_cap_reason, data_source_type, apparent_temp_c, temp_c,
                us_aqi, pm25_ugm3, rain_prob_pct, precip_mm, uv_index,
                wind_kmh, hour_reason_text, updated_at_utc
            FROM gold_hourly_scores
            WHERE hour_slot_utc BETWEEN CURRENT_TIMESTAMP - INTERVAL '24 hours'
                                    AND CURRENT_TIMESTAMP + INTERVAL '48 hours'
            ORDER BY city_slug ASC, activity ASC, hour_slot_utc ASC
            """
        )
        hourly_cols = [d[0] for d in hourly_cur.description]
        gold_hourly = [dict(zip(hourly_cols, row)) for row in hourly_cur.fetchall()]

        decisions_cur = conn.execute(
            """
            SELECT
                city_slug, activity, horizon_mode, target_date_local,
                decision_status, data_source_type, fallback_active, badge_text,
                CAST(best_windows_json AS VARCHAR) AS best_windows_json,
                CAST(least_risk_window_json AS VARCHAR) AS least_risk_window_json,
                CAST(avoid_windows_json AS VARCHAR) AS avoid_windows_json,
                pipeline_updated_at_utc
            FROM gold_daily_decisions
            ORDER BY city_slug ASC, activity ASC, horizon_mode ASC
            """
        )
        decisions_cols = [d[0] for d in decisions_cur.description]
        gold_decisions = [dict(zip(decisions_cols, row)) for row in decisions_cur.fetchall()]
    finally:
        conn.close()

    if len(gold_cities) != 9:
        raise ValueError(f"Integritas Gold gagal: gold_cities berisi {len(gold_cities)} baris (wajib 9).")
    if len(gold_decisions) != 54:
        raise ValueError(f"Integritas Gold gagal: gold_daily_decisions berisi {len(gold_decisions)} baris (wajib 54).")
    if not gold_hourly:
        raise ValueError("Integritas Gold gagal: gold_hourly_scores kosong.")

    return gold_cities, gold_hourly, gold_decisions


def sync_to_sqlite_atomic(
    sqlite_path: Path,
    gold_cities: list[dict[str, Any]],
    gold_hourly: list[dict[str, Any]],
    gold_decisions: list[dict[str, Any]],
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    effective_now = now_utc or datetime.now(timezone.utc)
    cutoff_24h_iso = (effective_now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")

    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(sqlite_path), timeout=15.0, isolation_level=None)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.executescript(SQLITE_SERVING_DDL)

        conn.execute("BEGIN IMMEDIATE;")
        try:
            conn.executemany(
                """
                INSERT INTO gold_cities (
                    city_slug, city_name, province, latitude, longitude,
                    timezone, tz_label, active_source, active_station_count,
                    provider_summary, display_order, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(city_slug) DO UPDATE SET
                    city_name = excluded.city_name,
                    province = excluded.province,
                    latitude = excluded.latitude,
                    longitude = excluded.longitude,
                    timezone = excluded.timezone,
                    tz_label = excluded.tz_label,
                    active_source = excluded.active_source,
                    active_station_count = excluded.active_station_count,
                    provider_summary = excluded.provider_summary,
                    display_order = excluded.display_order,
                    updated_at_utc = excluded.updated_at_utc
                """,
                [
                    (
                        r["city_slug"],
                        r["city_name"],
                        r["province"],
                        float(r["latitude"]),
                        float(r["longitude"]),
                        r["timezone"],
                        r["tz_label"],
                        r["active_source"],
                        int(r["active_station_count"]),
                        r["provider_summary"],
                        int(r["display_order"]),
                        _to_utc_iso(r["updated_at_utc"]),
                    )
                    for r in gold_cities
                ],
            )

            conn.executemany(
                """
                INSERT INTO gold_hourly_scores (
                    city_slug, activity, hour_slot_utc, hour_local_label,
                    local_date, is_active_window, comfort_score, is_safety_capped,
                    safety_cap_reason, data_source_type, apparent_temp_c, temp_c,
                    us_aqi, pm25_ugm3, rain_prob_pct, precip_mm, uv_index,
                    wind_kmh, hour_reason_text, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(city_slug, activity, hour_slot_utc) DO UPDATE SET
                    hour_local_label = excluded.hour_local_label,
                    local_date = excluded.local_date,
                    is_active_window = excluded.is_active_window,
                    comfort_score = excluded.comfort_score,
                    is_safety_capped = excluded.is_safety_capped,
                    safety_cap_reason = excluded.safety_cap_reason,
                    data_source_type = excluded.data_source_type,
                    apparent_temp_c = excluded.apparent_temp_c,
                    temp_c = excluded.temp_c,
                    us_aqi = excluded.us_aqi,
                    pm25_ugm3 = excluded.pm25_ugm3,
                    rain_prob_pct = excluded.rain_prob_pct,
                    precip_mm = excluded.precip_mm,
                    uv_index = excluded.uv_index,
                    wind_kmh = excluded.wind_kmh,
                    hour_reason_text = excluded.hour_reason_text,
                    updated_at_utc = excluded.updated_at_utc
                """,
                [
                    (
                        r["city_slug"],
                        r["activity"],
                        _to_utc_iso(r["hour_slot_utc"]),
                        str(r["hour_local_label"]).strip(),
                        _to_date_iso(r["local_date"]),
                        1 if bool(r["is_active_window"]) else 0,
                        int(r["comfort_score"]),
                        1 if bool(r["is_safety_capped"]) else 0,
                        r["safety_cap_reason"],
                        r["data_source_type"],
                        _to_float(r["apparent_temp_c"]),
                        _to_float(r["temp_c"]),
                        int(r["us_aqi"]),
                        _to_float(r["pm25_ugm3"]),
                        int(r["rain_prob_pct"]),
                        _to_float(r["precip_mm"]),
                        _to_float(r["uv_index"]),
                        _to_float(r["wind_kmh"]),
                        r["hour_reason_text"],
                        _to_utc_iso(r["updated_at_utc"]),
                    )
                    for r in gold_hourly
                ],
            )

            del_cur = conn.execute(
                "DELETE FROM gold_hourly_scores WHERE hour_slot_utc < ?",
                (cutoff_24h_iso,),
            )
            pruned_rows = del_cur.rowcount if del_cur.rowcount is not None and del_cur.rowcount >= 0 else 0

            conn.executemany(
                """
                INSERT INTO gold_daily_decisions (
                    city_slug, activity, horizon_mode, target_date_local,
                    decision_status, data_source_type, fallback_active, badge_text,
                    best_windows_json, least_risk_window_json, avoid_windows_json,
                    pipeline_updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(city_slug, activity, horizon_mode) DO UPDATE SET
                    target_date_local = excluded.target_date_local,
                    decision_status = excluded.decision_status,
                    data_source_type = excluded.data_source_type,
                    fallback_active = excluded.fallback_active,
                    badge_text = excluded.badge_text,
                    best_windows_json = excluded.best_windows_json,
                    least_risk_window_json = excluded.least_risk_window_json,
                    avoid_windows_json = excluded.avoid_windows_json,
                    pipeline_updated_at_utc = excluded.pipeline_updated_at_utc
                """,
                [
                    (
                        r["city_slug"],
                        r["activity"],
                        r["horizon_mode"],
                        _to_date_iso(r["target_date_local"]),
                        r["decision_status"],
                        r["data_source_type"],
                        1 if bool(r["fallback_active"]) else 0,
                        r["badge_text"],
                        _normalize_json_str(r["best_windows_json"], allow_null=False),
                        _normalize_json_str(r["least_risk_window_json"], allow_null=True),
                        _normalize_json_str(r["avoid_windows_json"], allow_null=False),
                        _to_utc_iso(r["pipeline_updated_at_utc"]),
                    )
                    for r in gold_decisions
                ],
            )

            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise

        active_hourly_cnt = conn.execute("SELECT COUNT(*) FROM gold_hourly_scores").fetchone()[0]
    finally:
        conn.close()

    return {
        "backend": "sqlite",
        "target": str(sqlite_path),
        "gold_cities": len(gold_cities),
        "gold_hourly_upserted": len(gold_hourly),
        "gold_hourly_active_in_db": int(active_hourly_cnt),
        "gold_hourly_pruned": int(pruned_rows),
        "gold_daily_decisions": len(gold_decisions),
    }


def sync_to_postgres_atomic(
    database_url: str,
    gold_cities: list[dict[str, Any]],
    gold_hourly: list[dict[str, Any]],
    gold_decisions: list[dict[str, Any]],
) -> dict[str, Any]:
    migration_sql_path = REPO_ROOT / "backend" / "migrations" / "001_init_serving.sql"
    init_ddl = (
        migration_sql_path.read_text(encoding="utf-8")
        if migration_sql_path.is_file()
        else ""
    )

    with psycopg.connect(database_url, connect_timeout=5) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                if init_ddl:
                    cur.execute(init_ddl)

                cur.executemany(
                    """
                    INSERT INTO gold_cities (
                        city_slug, city_name, province, latitude, longitude,
                        timezone, tz_label, active_source, active_station_count,
                        provider_summary, display_order, updated_at_utc
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (city_slug) DO UPDATE SET
                        city_name = EXCLUDED.city_name,
                        province = EXCLUDED.province,
                        latitude = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        timezone = EXCLUDED.timezone,
                        tz_label = EXCLUDED.tz_label,
                        active_source = EXCLUDED.active_source,
                        active_station_count = EXCLUDED.active_station_count,
                        provider_summary = EXCLUDED.provider_summary,
                        display_order = EXCLUDED.display_order,
                        updated_at_utc = EXCLUDED.updated_at_utc
                    """,
                    [
                        (
                            r["city_slug"],
                            r["city_name"],
                            r["province"],
                            float(r["latitude"]),
                            float(r["longitude"]),
                            r["timezone"],
                            r["tz_label"],
                            r["active_source"],
                            int(r["active_station_count"]),
                            r["provider_summary"],
                            int(r["display_order"]),
                            _to_utc_datetime(r["updated_at_utc"]),
                        )
                        for r in gold_cities
                    ],
                )

                cur.executemany(
                    """
                    INSERT INTO gold_hourly_scores (
                        city_slug, activity, hour_slot_utc, hour_local_label,
                        local_date, is_active_window, comfort_score, is_safety_capped,
                        safety_cap_reason, data_source_type, apparent_temp_c, temp_c,
                        us_aqi, pm25_ugm3, rain_prob_pct, precip_mm, uv_index,
                        wind_kmh, hour_reason_text, updated_at_utc
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (city_slug, activity, hour_slot_utc) DO UPDATE SET
                        hour_local_label = EXCLUDED.hour_local_label,
                        local_date = EXCLUDED.local_date,
                        is_active_window = EXCLUDED.is_active_window,
                        comfort_score = EXCLUDED.comfort_score,
                        is_safety_capped = EXCLUDED.is_safety_capped,
                        safety_cap_reason = EXCLUDED.safety_cap_reason,
                        data_source_type = EXCLUDED.data_source_type,
                        apparent_temp_c = EXCLUDED.apparent_temp_c,
                        temp_c = EXCLUDED.temp_c,
                        us_aqi = EXCLUDED.us_aqi,
                        pm25_ugm3 = EXCLUDED.pm25_ugm3,
                        rain_prob_pct = EXCLUDED.rain_prob_pct,
                        precip_mm = EXCLUDED.precip_mm,
                        uv_index = EXCLUDED.uv_index,
                        wind_kmh = EXCLUDED.wind_kmh,
                        hour_reason_text = EXCLUDED.hour_reason_text,
                        updated_at_utc = EXCLUDED.updated_at_utc
                    """,
                    [
                        (
                            r["city_slug"],
                            r["activity"],
                            _to_utc_datetime(r["hour_slot_utc"]),
                            str(r["hour_local_label"]).strip(),
                            date.fromisoformat(_to_date_iso(r["local_date"])),
                            bool(r["is_active_window"]),
                            int(r["comfort_score"]),
                            bool(r["is_safety_capped"]),
                            r["safety_cap_reason"],
                            r["data_source_type"],
                            _to_float(r["apparent_temp_c"]),
                            _to_float(r["temp_c"]),
                            int(r["us_aqi"]),
                            _to_float(r["pm25_ugm3"]),
                            int(r["rain_prob_pct"]),
                            _to_float(r["precip_mm"]),
                            _to_float(r["uv_index"]),
                            _to_float(r["wind_kmh"]),
                            r["hour_reason_text"],
                            _to_utc_datetime(r["updated_at_utc"]),
                        )
                        for r in gold_hourly
                    ],
                )

                cur.execute(
                    "DELETE FROM gold_hourly_scores WHERE hour_slot_utc < NOW() - INTERVAL '24 hours'"
                )
                pruned_rows = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0

                cur.executemany(
                    """
                    INSERT INTO gold_daily_decisions (
                        city_slug, activity, horizon_mode, target_date_local,
                        decision_status, data_source_type, fallback_active, badge_text,
                        best_windows_json, least_risk_window_json, avoid_windows_json,
                        pipeline_updated_at_utc
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s,
                        %s::jsonb, %s::jsonb, %s::jsonb, %s
                    )
                    ON CONFLICT (city_slug, activity, horizon_mode) DO UPDATE SET
                        target_date_local = EXCLUDED.target_date_local,
                        decision_status = EXCLUDED.decision_status,
                        data_source_type = EXCLUDED.data_source_type,
                        fallback_active = EXCLUDED.fallback_active,
                        badge_text = EXCLUDED.badge_text,
                        best_windows_json = EXCLUDED.best_windows_json,
                        least_risk_window_json = EXCLUDED.least_risk_window_json,
                        avoid_windows_json = EXCLUDED.avoid_windows_json,
                        pipeline_updated_at_utc = EXCLUDED.pipeline_updated_at_utc
                    """,
                    [
                        (
                            r["city_slug"],
                            r["activity"],
                            r["horizon_mode"],
                            date.fromisoformat(_to_date_iso(r["target_date_local"])),
                            r["decision_status"],
                            r["data_source_type"],
                            bool(r["fallback_active"]),
                            r["badge_text"],
                            _normalize_json_str(r["best_windows_json"], allow_null=False),
                            _normalize_json_str(r["least_risk_window_json"], allow_null=True),
                            _normalize_json_str(r["avoid_windows_json"], allow_null=False),
                            _to_utc_datetime(r["pipeline_updated_at_utc"]),
                        )
                        for r in gold_decisions
                    ],
                )

                cur.execute("SELECT COUNT(*) FROM gold_hourly_scores")
                active_row = cur.fetchone()
                active_hourly_cnt = int(active_row[0]) if active_row else len(gold_hourly)

    return {
        "backend": "postgresql",
        "target": "postgresql_dsn",
        "gold_cities": len(gold_cities),
        "gold_hourly_upserted": len(gold_hourly),
        "gold_hourly_active_in_db": active_hourly_cnt,
        "gold_hourly_pruned": int(pruned_rows),
        "gold_daily_decisions": len(gold_decisions),
    }


def trigger_fastapi_cache_warm(base_url: str, cache_token: str) -> bool:
    if not base_url:
        return False
    warm_url = f"{base_url.rstrip('/')}/api/v1/internal/cache/warm"
    try:
        resp = httpx.post(
            warm_url,
            headers={"X-JamSejuk-Token": cache_token},
            timeout=5.0,
        )
        if resp.status_code == 200:
            logger.info("LEVEL=INFO event=cache_warm_succeeded response=%s", resp.text)
            return True
        logger.warning(
            "WARNING: FastAPI cache warm returned status %d (%s), DB sync succeeded",
            resp.status_code,
            resp.text,
        )
        return False
    except Exception as exc:
        logger.warning(
            "WARNING: FastAPI server unreachable for cache warm (%s), DB sync succeeded",
            exc,
        )
        return False


def run_sync(cfg: PipelineConfig | None = None) -> dict[str, Any]:
    config = cfg or PipelineConfig.from_env()
    gold_cities, gold_hourly, gold_decisions = read_gold_tables_from_duckdb(
        config.duckdb_path
    )

    db_url = config.database_url.strip()
    if db_url.startswith(("postgresql://", "postgres://")):
        try:
            result = sync_to_postgres_atomic(
                db_url, gold_cities, gold_hourly, gold_decisions
            )
        except Exception as exc:
            if config.jamsejuk_env.lower() != "production":
                logger.warning(
                    "LEVEL=WARNING event=postgres_unreachable_fallback_sqlite "
                    "err=%s fallback_sqlite=%s",
                    exc,
                    config.local_sqlite_path,
                )
                result = sync_to_sqlite_atomic(
                    config.local_sqlite_path,
                    gold_cities,
                    gold_hourly,
                    gold_decisions,
                )
                result["backend"] = "sqlite_local_fallback"
            else:
                raise
    elif db_url.startswith("sqlite:///") or not db_url:
        sqlite_target = resolve_sqlite_url_to_path(db_url, config.local_sqlite_path)
        result = sync_to_sqlite_atomic(
            sqlite_target,
            gold_cities,
            gold_hourly,
            gold_decisions,
        )
    else:
        raise ValueError(f"Skema DATABASE_URL tidak didukung: {db_url}")

    cache_warmed = trigger_fastapi_cache_warm(
        config.fastapi_internal_base_url,
        config.jamsejuk_cache_token,
    )
    result["cache_warmed"] = cache_warmed
    logger.info("LEVEL=INFO event=sync_completed summary=%s", result)
    return result


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(message)s",
    )
    run_sync()


if __name__ == "__main__":
    main()
