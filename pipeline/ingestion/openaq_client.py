from __future__ import annotations

import logging
import math
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from ingestion.config import (
    BASE_BACKOFF_SEC,
    CONNECT_TIMEOUT_SEC,
    MAX_RETRIES,
    OPENAQ_BASE_URL,
    OPENAQ_MIN_REMAINING_QUOTA,
    OPENAQ_PM25_PARAMETER_ID,
    OPENAQ_RADIUS_METERS,
    READ_TIMEOUT_SEC,
    USER_AGENT,
)
from ingestion.schemas import BronzeOpenAQSensorRecord, CityReference

logger = logging.getLogger("jamsejuk.ingestion.openaq")

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class OpenAQAuthFallbackError(Exception):
    """Raised on 401/403 to trigger immediate graceful fallback without retries."""


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_earth_m = 6_371_000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * (math.sin(dlon / 2.0) ** 2)
    )
    return 2.0 * r_earth_m * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def _respect_openaq_ratelimit(headers: httpx.Headers) -> None:
    remaining_raw = headers.get("x-ratelimit-remaining")
    reset_raw = headers.get("x-ratelimit-reset")
    if remaining_raw is None:
        return
    try:
        remaining = int(float(remaining_raw))
        reset_sec = max(1.0, float(reset_raw)) if reset_raw is not None else 5.0
    except ValueError:
        return
    if remaining < OPENAQ_MIN_REMAINING_QUOTA:
        logger.info(
            "LEVEL=INFO event=openaq_ratelimit_throttle remaining=%d sleep_sec=%.1f",
            remaining,
            reset_sec,
        )
        time.sleep(min(reset_sec, 60.0))


def _openaq_get_json(
    client: httpx.Client,
    path: str,
    params: dict[str, Any],
    max_retries: int = MAX_RETRIES,
) -> dict[str, Any]:
    url = f"{OPENAQ_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
    for attempt in range(max_retries + 1):
        try:
            resp = client.get(url, params=params)
            _respect_openaq_ratelimit(resp.headers)
            if resp.status_code in (401, 403):
                raise OpenAQAuthFallbackError(
                    f"HTTP {resp.status_code} dari OpenAQ v3 (kunci API tidak sah atau kedaluwarsa)."
                )
            if resp.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
                delay = (BASE_BACKOFF_SEC * (2**attempt)) + random.uniform(0.0, 0.5)
                logger.warning(
                    "LEVEL=WARNING event=openaq_retry status=%s attempt=%d sleep_sec=%.2f path=%s",
                    resp.status_code,
                    attempt + 1,
                    delay,
                    path,
                )
                time.sleep(delay)
                continue
            resp.raise_for_status()
            data = resp.json()
            return data if isinstance(data, dict) else {}
        except OpenAQAuthFallbackError:
            raise
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            if attempt < max_retries:
                delay = (BASE_BACKOFF_SEC * (2**attempt)) + random.uniform(0.0, 0.5)
                logger.warning(
                    "LEVEL=WARNING event=openaq_network_retry attempt=%d sleep_sec=%.2f err=%s",
                    attempt + 1,
                    delay,
                    exc,
                )
                time.sleep(delay)
                continue
            raise
    return {}


def fetch_openaq_all_cities(
    cities: list[CityReference],
    api_key: str,
    ingested_at_utc: datetime | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Fetch OpenAQ v3 PM2.5 hourly readings with 100% graceful fallback when key is missing or API fails."""
    cleaned_key = api_key.strip()
    if not cleaned_key:
        logger.warning(
            "LEVEL=WARNING event=openaq_skipped_missing_key "
            "message='OPENAQ_API_KEY kosong; mengaktifkan graceful fallback ke Open-Meteo untuk 9 kota.'"
        )
        return [], "skipped_missing_key"

    effective_ingested_at = ingested_at_utc or datetime.now(timezone.utc)
    datetime_from_iso = (effective_ingested_at - timedelta(hours=12)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    timeout = httpx.Timeout(
        connect=CONNECT_TIMEOUT_SEC,
        read=READ_TIMEOUT_SEC,
        write=10.0,
        pool=5.0,
    )
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "X-API-Key": cleaned_key,
    }

    records: list[dict[str, Any]] = []

    try:
        with httpx.Client(timeout=timeout, headers=headers) as client:
            for city in cities:
                loc_params = {
                    "coordinates": f"{city.latitude},{city.longitude}",
                    "radius": OPENAQ_RADIUS_METERS,
                    "parameters_id": OPENAQ_PM25_PARAMETER_ID,
                    "limit": 25,
                }
                try:
                    loc_payload = _openaq_get_json(client, "/locations", loc_params)
                except OpenAQAuthFallbackError as auth_err:
                    logger.warning(
                        "LEVEL=WARNING event=openaq_auth_fallback err=%s",
                        auth_err,
                    )
                    return [], "fallback_auth_error"
                except Exception as city_exc:
                    logger.warning(
                        "LEVEL=WARNING event=openaq_city_locations_failed city=%s err=%s",
                        city.city_slug,
                        city_exc,
                    )
                    continue

                locations = loc_payload.get("results") or []
                for loc in locations:
                    loc_id = loc.get("id")
                    coords = loc.get("coordinates") or {}
                    st_lat = coords.get("latitude")
                    st_lon = coords.get("longitude")
                    if loc_id is None or st_lat is None or st_lon is None:
                        continue

                    st_lat_f = float(st_lat)
                    st_lon_f = float(st_lon)
                    dist_raw = loc.get("distance")
                    dist_m = (
                        float(dist_raw)
                        if dist_raw is not None
                        else _haversine_meters(city.latitude, city.longitude, st_lat_f, st_lon_f)
                    )
                    station_name = str(loc.get("name") or f"OpenAQ-{loc_id}")
                    provider_obj = loc.get("provider") or {}
                    provider_name = str(provider_obj.get("name") or "OpenAQ")
                    dt_last_obj = loc.get("datetimeLast") or {}
                    loc_last_utc = dt_last_obj.get("utc")

                    sensors = loc.get("sensors") or []
                    pm25_sensors = [
                        s
                        for s in sensors
                        if s.get("id") is not None
                        and (
                            (s.get("parameter") or {}).get("id") == OPENAQ_PM25_PARAMETER_ID
                            or str((s.get("parameter") or {}).get("name", "")).lower() == "pm25"
                        )
                    ]

                    for sensor in pm25_sensors:
                        sensor_id = int(sensor["id"])
                        try:
                            hours_payload = _openaq_get_json(
                                client,
                                f"/sensors/{sensor_id}/hours",
                                {"datetime_from": datetime_from_iso, "limit": 24},
                            )
                        except OpenAQAuthFallbackError as auth_err:
                            logger.warning(
                                "LEVEL=WARNING event=openaq_auth_fallback err=%s",
                                auth_err,
                            )
                            return [], "fallback_auth_error"
                        except Exception as s_exc:
                            logger.warning(
                                "LEVEL=WARNING event=openaq_sensor_hours_failed city=%s sensor_id=%d err=%s",
                                city.city_slug,
                                sensor_id,
                                s_exc,
                            )
                            continue

                        for item in hours_payload.get("results") or []:
                            period = item.get("period") or {}
                            dt_from = (period.get("datetimeFrom") or {}).get("utc")
                            dt_to = (period.get("datetimeTo") or {}).get("utc")
                            slot_utc = dt_from or dt_to or loc_last_utc
                            measured_utc = dt_to or loc_last_utc or slot_utc
                            if not slot_utc or not measured_utc:
                                continue

                            raw_val = item.get("value")
                            pm25_val = float(raw_val) if raw_val is not None else None

                            rec = BronzeOpenAQSensorRecord(
                                city_slug=city.city_slug,
                                location_id=int(loc_id),
                                sensor_id=sensor_id,
                                station_name=station_name,
                                provider_name=provider_name,
                                station_lat=st_lat_f,
                                station_lon=st_lon_f,
                                distance_m=max(0.0, dist_m),
                                hour_slot_utc=slot_utc,
                                measured_at_utc=measured_utc,
                                raw_pm25_ugm3=pm25_val,
                                ingested_at_utc=effective_ingested_at,
                            )
                            records.append(rec.model_dump())

    except Exception as global_exc:
        logger.warning(
            "LEVEL=WARNING event=openaq_global_fallback err=%s",
            global_exc,
        )
        return records, "fallback_global_error"

    return records, "ok"
