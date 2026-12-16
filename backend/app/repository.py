import asyncio
import json
import logging
import sqlite3
import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import asyncpg

logger = logging.getLogger("jamsejuk.repository")


def parse_utc_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc_iso(value: Any) -> str:
    return parse_utc_datetime(value).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_json_value(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    text = str(value).strip()
    if not text:
        return default
    return json.loads(text)


class ServingRepository(ABC):
    backend_name: str = "unknown"

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...

    @abstractmethod
    async def list_cities(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    async def get_city(self, city_slug: str) -> dict[str, Any] | None: ...

    @abstractmethod
    async def get_daily_decision(
        self, city_slug: str, activity: str, horizon_mode: str
    ) -> dict[str, Any] | None: ...

    @abstractmethod
    async def get_hourly_strip(
        self, city_slug: str, activity: str, target_date_local: str
    ) -> list[dict[str, Any]]: ...

    @abstractmethod
    async def insert_feedback(
        self, payload: dict[str, Any]
    ) -> tuple[bool, str | None]: ...

    @abstractmethod
    async def health_check(self, now_utc: datetime) -> tuple[bool, int | None]: ...


_SQLITE_SCHEMA_DDL = """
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


class SqliteServingRepository(ServingRepository):
    """Zero-Docker local SQLite repository matching PostgreSQL serving schema 1:1."""

    backend_name = "sqlite_local"

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _open_conn(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    async def connect(self) -> None:
        def _init() -> None:
            with self._open_conn() as conn:
                conn.executescript(_SQLITE_SCHEMA_DDL)

        await asyncio.to_thread(_init)

    async def close(self) -> None:
        return None

    async def list_cities(self) -> list[dict[str, Any]]:
        def _query() -> list[dict[str, Any]]:
            with self._open_conn() as conn:
                rows = conn.execute(
                    """
                    SELECT city_slug, city_name, province, timezone, tz_label,
                           active_source, active_station_count, provider_summary,
                           display_order, updated_at_utc
                    FROM gold_cities
                    ORDER BY display_order ASC, city_name ASC
                    """
                ).fetchall()
                return [
                    {
                        "slug": r["city_slug"],
                        "name": r["city_name"],
                        "province": r["province"],
                        "timezone": r["timezone"],
                        "tz_label": r["tz_label"],
                        "active_source": r["active_source"],
                        "active_station_count": int(r["active_station_count"]),
                        "provider_summary": r["provider_summary"],
                        "updated_at_utc": format_utc_iso(r["updated_at_utc"]),
                    }
                    for r in rows
                ]

        return await asyncio.to_thread(_query)

    async def get_city(self, city_slug: str) -> dict[str, Any] | None:
        def _query() -> dict[str, Any] | None:
            with self._open_conn() as conn:
                r = conn.execute(
                    """
                    SELECT city_slug, city_name, province, timezone, tz_label,
                           active_source, active_station_count, provider_summary,
                           updated_at_utc
                    FROM gold_cities
                    WHERE city_slug = ?
                    """,
                    (city_slug,),
                ).fetchone()
                if r is None:
                    return None
                return {
                    "slug": r["city_slug"],
                    "name": r["city_name"],
                    "province": r["province"],
                    "timezone": r["timezone"],
                    "tz_label": r["tz_label"],
                    "active_source": r["active_source"],
                    "active_station_count": int(r["active_station_count"]),
                    "provider_summary": r["provider_summary"],
                    "updated_at_utc": format_utc_iso(r["updated_at_utc"]),
                }

        return await asyncio.to_thread(_query)

    async def get_daily_decision(
        self, city_slug: str, activity: str, horizon_mode: str
    ) -> dict[str, Any] | None:
        def _query() -> dict[str, Any] | None:
            with self._open_conn() as conn:
                r = conn.execute(
                    """
                    SELECT city_slug, activity, horizon_mode, target_date_local,
                           decision_status, data_source_type, fallback_active,
                           badge_text, best_windows_json, least_risk_window_json,
                           avoid_windows_json, pipeline_updated_at_utc
                    FROM gold_daily_decisions
                    WHERE city_slug = ? AND activity = ? AND horizon_mode = ?
                    """,
                    (city_slug, activity, horizon_mode),
                ).fetchone()
                if r is None:
                    return None
                return {
                    "city_slug": r["city_slug"],
                    "activity": r["activity"],
                    "horizon_mode": r["horizon_mode"],
                    "target_date_local": str(r["target_date_local"]),
                    "decision_status": r["decision_status"],
                    "data_source_type": r["data_source_type"],
                    "fallback_active": bool(r["fallback_active"]),
                    "badge_text": r["badge_text"],
                    "best_windows": parse_json_value(r["best_windows_json"], []),
                    "least_risk_window": parse_json_value(
                        r["least_risk_window_json"], None
                    ),
                    "avoid_windows": parse_json_value(r["avoid_windows_json"], []),
                    "pipeline_updated_at_utc": format_utc_iso(
                        r["pipeline_updated_at_utc"]
                    ),
                }

        return await asyncio.to_thread(_query)

    async def get_hourly_strip(
        self, city_slug: str, activity: str, target_date_local: str
    ) -> list[dict[str, Any]]:
        def _query() -> list[dict[str, Any]]:
            with self._open_conn() as conn:
                rows = conn.execute(
                    """
                    SELECT hour_local_label, hour_slot_utc, comfort_score,
                           is_safety_capped, apparent_temp_c, us_aqi, rain_prob_pct
                    FROM gold_hourly_scores
                    WHERE city_slug = ? AND activity = ?
                      AND local_date = ? AND is_active_window = 1
                    ORDER BY hour_slot_utc ASC
                    """,
                    (city_slug, activity, target_date_local),
                ).fetchall()
                return [
                    {
                        "hour_local": str(r["hour_local_label"]).strip(),
                        "hour_slot_utc": format_utc_iso(r["hour_slot_utc"]),
                        "comfort_score": int(r["comfort_score"]),
                        "is_safety_capped": bool(r["is_safety_capped"]),
                        "apparent_temp_c": float(r["apparent_temp_c"]),
                        "us_aqi": int(r["us_aqi"]),
                        "rain_prob_pct": int(r["rain_prob_pct"]),
                    }
                    for r in rows
                ]

        return await asyncio.to_thread(_query)

    async def insert_feedback(
        self, payload: dict[str, Any]
    ) -> tuple[bool, str | None]:
        def _write() -> tuple[bool, str | None]:
            feedback_id = f"fb_{uuid.uuid4().hex[:20]}"
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            with self._open_conn() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO app_user_feedback (
                        feedback_id, city_slug, activity, hour_slot_utc,
                        is_comfortable, displayed_score, data_source_type,
                        anon_client_id, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (anon_client_id, city_slug, activity, hour_slot_utc)
                    DO NOTHING
                    """,
                    (
                        feedback_id,
                        payload["city_slug"],
                        payload["activity"],
                        payload["hour_slot_utc"],
                        1 if payload["is_comfortable"] else 0,
                        int(payload["displayed_score"]),
                        payload["data_source_type"],
                        payload["anon_client_id"],
                        now_iso,
                    ),
                )
                conn.commit()
                if cur.rowcount == 1:
                    return True, feedback_id
                return False, None

        return await asyncio.to_thread(_write)

    async def health_check(self, now_utc: datetime) -> tuple[bool, int | None]:
        def _ping() -> tuple[bool, int | None]:
            with self._open_conn() as conn:
                r = conn.execute(
                    "SELECT MAX(pipeline_updated_at_utc) AS latest FROM gold_daily_decisions"
                ).fetchone()
                if r is None or r["latest"] is None:
                    return True, None
                latest_dt = parse_utc_datetime(r["latest"])
                age_min = max(0, int((now_utc - latest_dt).total_seconds() // 60))
                return True, age_min

        return await asyncio.to_thread(_ping)


class PostgresServingRepository(ServingRepository):
    """Production PostgreSQL repository using asyncpg (PgBouncer-safe)."""

    backend_name = "postgresql"

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        self._pool = await asyncpg.create_pool(
            dsn=self.database_url,
            min_size=0,
            max_size=4,
            command_timeout=10.0,
            statement_cache_size=0,
        )
        # Lightweight connectivity check
        async with self._pool.acquire() as conn:
            await conn.fetchval("SELECT 1")

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    def _require_pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError("PostgreSQL pool is not initialized.")
        return self._pool

    async def list_cities(self) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT city_slug, city_name, province, timezone, tz_label,
                       active_source, active_station_count, provider_summary,
                       display_order, updated_at_utc
                FROM gold_cities
                ORDER BY display_order ASC, city_name ASC
                """
            )
            return [
                {
                    "slug": r["city_slug"],
                    "name": r["city_name"],
                    "province": r["province"],
                    "timezone": r["timezone"],
                    "tz_label": r["tz_label"],
                    "active_source": r["active_source"],
                    "active_station_count": int(r["active_station_count"]),
                    "provider_summary": r["provider_summary"],
                    "updated_at_utc": format_utc_iso(r["updated_at_utc"]),
                }
                for r in rows
            ]

    async def get_city(self, city_slug: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                SELECT city_slug, city_name, province, timezone, tz_label,
                       active_source, active_station_count, provider_summary,
                       updated_at_utc
                FROM gold_cities
                WHERE city_slug = $1
                """,
                city_slug,
            )
            if r is None:
                return None
            return {
                "slug": r["city_slug"],
                "name": r["city_name"],
                "province": r["province"],
                "timezone": r["timezone"],
                "tz_label": r["tz_label"],
                "active_source": r["active_source"],
                "active_station_count": int(r["active_station_count"]),
                "provider_summary": r["provider_summary"],
                "updated_at_utc": format_utc_iso(r["updated_at_utc"]),
            }

    async def get_daily_decision(
        self, city_slug: str, activity: str, horizon_mode: str
    ) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                SELECT city_slug, activity, horizon_mode, target_date_local,
                       decision_status, data_source_type, fallback_active,
                       badge_text, best_windows_json, least_risk_window_json,
                       avoid_windows_json, pipeline_updated_at_utc
                FROM gold_daily_decisions
                WHERE city_slug = $1 AND activity = $2 AND horizon_mode = $3
                """,
                city_slug,
                activity,
                horizon_mode,
            )
            if r is None:
                return None
            target_dt = r["target_date_local"]
            target_str = (
                target_dt.isoformat()
                if isinstance(target_dt, date)
                else str(target_dt)
            )
            return {
                "city_slug": r["city_slug"],
                "activity": r["activity"],
                "horizon_mode": r["horizon_mode"],
                "target_date_local": target_str,
                "decision_status": r["decision_status"],
                "data_source_type": r["data_source_type"],
                "fallback_active": bool(r["fallback_active"]),
                "badge_text": r["badge_text"],
                "best_windows": parse_json_value(r["best_windows_json"], []),
                "least_risk_window": parse_json_value(
                    r["least_risk_window_json"], None
                ),
                "avoid_windows": parse_json_value(r["avoid_windows_json"], []),
                "pipeline_updated_at_utc": format_utc_iso(
                    r["pipeline_updated_at_utc"]
                ),
            }

    async def get_hourly_strip(
        self, city_slug: str, activity: str, target_date_local: str
    ) -> list[dict[str, Any]]:
        pool = self._require_pool()
        target_date_obj = date.fromisoformat(target_date_local)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT hour_local_label, hour_slot_utc, comfort_score,
                       is_safety_capped, apparent_temp_c, us_aqi, rain_prob_pct
                FROM gold_hourly_scores
                WHERE city_slug = $1 AND activity = $2
                  AND local_date = $3 AND is_active_window = TRUE
                ORDER BY hour_slot_utc ASC
                """,
                city_slug,
                activity,
                target_date_obj,
            )
            return [
                {
                    "hour_local": str(r["hour_local_label"]).strip(),
                    "hour_slot_utc": format_utc_iso(r["hour_slot_utc"]),
                    "comfort_score": int(r["comfort_score"]),
                    "is_safety_capped": bool(r["is_safety_capped"]),
                    "apparent_temp_c": float(r["apparent_temp_c"]),
                    "us_aqi": int(r["us_aqi"]),
                    "rain_prob_pct": int(r["rain_prob_pct"]),
                }
                for r in rows
            ]

    async def insert_feedback(
        self, payload: dict[str, Any]
    ) -> tuple[bool, str | None]:
        pool = self._require_pool()
        feedback_id = f"fb_{uuid.uuid4().hex[:20]}"
        slot_dt = parse_utc_datetime(payload["hour_slot_utc"])
        async with pool.acquire() as conn:
            inserted_id = await conn.fetchval(
                """
                INSERT INTO app_user_feedback (
                    feedback_id, city_slug, activity, hour_slot_utc,
                    is_comfortable, displayed_score, data_source_type,
                    anon_client_id
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (anon_client_id, city_slug, activity, hour_slot_utc)
                DO NOTHING
                RETURNING feedback_id
                """,
                feedback_id,
                payload["city_slug"],
                payload["activity"],
                slot_dt,
                bool(payload["is_comfortable"]),
                int(payload["displayed_score"]),
                payload["data_source_type"],
                payload["anon_client_id"],
            )
            if inserted_id:
                return True, str(inserted_id)
            return False, None

    async def health_check(self, now_utc: datetime) -> tuple[bool, int | None]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            latest = await conn.fetchval(
                "SELECT MAX(pipeline_updated_at_utc) FROM gold_daily_decisions"
            )
            if latest is None:
                return True, None
            latest_dt = parse_utc_datetime(latest)
            age_min = max(0, int((now_utc - latest_dt).total_seconds() // 60))
            return True, age_min


async def build_repository(
    database_url: str,
    local_sqlite_fallback_path: str,
    env_mode: str = "development",
) -> ServingRepository:
    url = database_url.strip()
    if url.startswith("sqlite:///"):
        sqlite_path = url.replace("sqlite:///", "", 1)
        repo = SqliteServingRepository(sqlite_path)
        await repo.connect()
        return repo

    if url.startswith(("postgresql://", "postgres://")):
        pg_repo = PostgresServingRepository(url)
        try:
            await pg_repo.connect()
            return pg_repo
        except Exception as exc:
            if env_mode.lower() != "production":
                logger.warning(
                    "PostgreSQL unreachable in %s mode (%s); falling back to local SQLite at %s",
                    env_mode,
                    exc,
                    local_sqlite_fallback_path,
                )
                fallback = SqliteServingRepository(local_sqlite_fallback_path)
                fallback.backend_name = "sqlite_local_fallback"
                await fallback.connect()
                return fallback
            raise

    raise ValueError(f"Unsupported DATABASE_URL scheme: {url}")
