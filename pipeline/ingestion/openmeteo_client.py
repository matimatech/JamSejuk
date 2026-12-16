from __future__ import annotations

import logging
import random
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from ingestion.config import (
    BASE_BACKOFF_SEC,
    CONNECT_TIMEOUT_SEC,
    MAX_RETRIES,
    OPENMETEO_AIR_URL,
    OPENMETEO_WEATHER_URL,
    READ_TIMEOUT_SEC,
    USER_AGENT,
)
from ingestion.schemas import (
    BronzeAirRecord,
    BronzeWeatherRecord,
    CityReference,
    compute_epa_us_aqi_from_pm25,
)

logger = logging.getLogger("jamsejuk.ingestion.openmeteo")

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def request_json_with_retry(
    client: httpx.Client,
    url: str,
    params: dict[str, Any],
    max_retries: int = MAX_RETRIES,
) -> dict[str, Any]:
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            resp = client.get(url, params=params)
            if resp.status_code in RETRYABLE_STATUS_CODES:
                if attempt < max_retries:
                    delay = (BASE_BACKOFF_SEC * (2**attempt)) + random.uniform(0.0, 0.5)
                    logger.warning(
                        "LEVEL=WARNING event=openmeteo_retry status=%s attempt=%d sleep_sec=%.2f url=%s",
                        resp.status_code,
                        attempt + 1,
                        delay,
                        url,
                    )
                    time.sleep(delay)
                    continue
            resp.raise_for_status()
            payload = resp.json()
            if not isinstance(payload, dict):
                raise ValueError("Payload Open-Meteo bukan objek JSON.")
            return payload
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            last_exc = exc
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in RETRYABLE_STATUS_CODES:
                raise
            if attempt < max_retries:
                delay = (BASE_BACKOFF_SEC * (2**attempt)) + random.uniform(0.0, 0.5)
                logger.warning(
                    "LEVEL=WARNING event=openmeteo_network_retry attempt=%d sleep_sec=%.2f err=%s",
                    attempt + 1,
                    delay,
                    exc,
                )
                time.sleep(delay)
                continue
            raise
    raise RuntimeError(f"Gagal memanggil {url}: {last_exc}")


def parse_openmeteo_weather_payload(
    city: CityReference,
    payload: dict[str, Any],
    ingested_at_utc: datetime,
) -> list[BronzeWeatherRecord]:
    lat = float(payload.get("latitude", city.latitude))
    lon = float(payload.get("longitude", city.longitude))
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError(f"Koordinat Open-Meteo di luar batas bumi untuk {city.city_slug}: ({lat}, {lon})")

    hourly = payload.get("hourly") or {}
    times: list[str] = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    apparents = hourly.get("apparent_temperature") or []
    rain_probs = hourly.get("precipitation_probability") or []
    precips = hourly.get("precipitation") or []
    uvs = hourly.get("uv_index") or []
    winds = hourly.get("wind_speed_10m") or []

    if not times:
        raise ValueError(f"Deret jam cuaca kosong dari Open-Meteo untuk {city.city_slug}")

    records: list[BronzeWeatherRecord] = []
    last_rain_prob = 0
    for idx, raw_ts in enumerate(times):
        t_val = temps[idx] if idx < len(temps) else None
        app_val = apparents[idx] if idx < len(apparents) else None
        wind_val = winds[idx] if idx < len(winds) else None
        if t_val is None or app_val is None or wind_val is None:
            continue

        rp_raw = rain_probs[idx] if idx < len(rain_probs) else None
        if rp_raw is None:
            rp_val = last_rain_prob
        else:
            rp_val = max(0, min(100, int(round(float(rp_raw)))))
            last_rain_prob = rp_val

        pr_raw = precips[idx] if idx < len(precips) else None
        pr_val = max(0.0, float(pr_raw)) if pr_raw is not None else 0.0

        uv_raw = uvs[idx] if idx < len(uvs) else None
        uv_val = max(0.0, float(uv_raw)) if uv_raw is not None else 0.0

        slot_iso = raw_ts if raw_ts.endswith("Z") or "+" in raw_ts[10:] else f"{raw_ts}:00Z" if len(raw_ts) == 16 else f"{raw_ts}Z"
        records.append(
            BronzeWeatherRecord(
                city_slug=city.city_slug,
                hour_slot_utc=slot_iso,
                temp_c=float(t_val),
                apparent_temp_c=float(app_val),
                rain_prob_pct=rp_val,
                precip_mm=pr_val,
                uv_index=uv_val,
                wind_kmh=max(0.0, float(wind_val)),
                ingested_at_utc=ingested_at_utc,
            )
        )

    if not records:
        raise ValueError(f"Tidak ada baris cuaca valid yang lolos validasi untuk {city.city_slug}")
    return records


def parse_openmeteo_air_payload(
    city: CityReference,
    payload: dict[str, Any],
    ingested_at_utc: datetime,
) -> list[BronzeAirRecord]:
    lat = float(payload.get("latitude", city.latitude))
    lon = float(payload.get("longitude", city.longitude))
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError(f"Koordinat Open-Meteo Air di luar batas bumi untuk {city.city_slug}: ({lat}, {lon})")

    hourly = payload.get("hourly") or {}
    times: list[str] = hourly.get("time") or []
    pm25_list = hourly.get("pm2_5") or []
    pm10_list = hourly.get("pm10") or []
    aqi_list = hourly.get("us_aqi") or []

    if not times:
        raise ValueError(f"Deret jam kualitas udara kosong dari Open-Meteo untuk {city.city_slug}")

    records: list[BronzeAirRecord] = []
    last_pm25: float | None = None
    last_pm10: float | None = None
    last_aqi: int | None = None
    carried_streak = 0

    for idx, raw_ts in enumerate(times):
        pm25_raw = pm25_list[idx] if idx < len(pm25_list) else None
        pm10_raw = pm10_list[idx] if idx < len(pm10_list) else None
        aqi_raw = aqi_list[idx] if idx < len(aqi_list) else None

        if pm25_raw is None and aqi_raw is None:
            if last_pm25 is not None and last_aqi is not None and carried_streak < 18:
                pm25_val = last_pm25
                pm10_val = last_pm10
                aqi_val = last_aqi
                carried_streak += 1
            else:
                continue
        else:
            carried_streak = 0
            pm25_val = max(0.0, float(pm25_raw)) if pm25_raw is not None else 0.0
            pm10_val = max(0.0, float(pm10_raw)) if pm10_raw is not None else None
            if aqi_raw is not None:
                aqi_val = max(0, min(500, int(round(float(aqi_raw)))))
            else:
                aqi_val = compute_epa_us_aqi_from_pm25(pm25_val)

            last_pm25 = pm25_val
            last_pm10 = pm10_val
            last_aqi = aqi_val

        slot_iso = raw_ts if raw_ts.endswith("Z") or "+" in raw_ts[10:] else f"{raw_ts}:00Z" if len(raw_ts) == 16 else f"{raw_ts}Z"
        records.append(
            BronzeAirRecord(
                city_slug=city.city_slug,
                hour_slot_utc=slot_iso,
                model_pm25_ugm3=pm25_val,
                model_pm10_ugm3=pm10_val,
                model_us_aqi=aqi_val,
                ingested_at_utc=ingested_at_utc,
            )
        )

    if not records:
        raise ValueError(f"Tidak ada baris kualitas udara valid untuk {city.city_slug}")
    return records


def fetch_openmeteo_all_cities(
    cities: list[CityReference],
    ingested_at_utc: datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    effective_ingested_at = ingested_at_utc or datetime.now(timezone.utc)
    timeout = httpx.Timeout(
        connect=CONNECT_TIMEOUT_SEC,
        read=READ_TIMEOUT_SEC,
        write=10.0,
        pool=5.0,
    )
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    weather_rows: list[dict[str, Any]] = []
    air_rows: list[dict[str, Any]] = []

    with httpx.Client(timeout=timeout, headers=headers) as client:
        for city in cities:
            w_params = {
                "latitude": city.latitude,
                "longitude": city.longitude,
                "hourly": "temperature_2m,apparent_temperature,precipitation_probability,precipitation,uv_index,wind_speed_10m",
                "wind_speed_unit": "kmh",
                "past_days": 1,
                "forecast_days": 3,
                "timezone": "UTC",
            }
            w_payload = request_json_with_retry(client, OPENMETEO_WEATHER_URL, w_params)
            w_validated = parse_openmeteo_weather_payload(city, w_payload, effective_ingested_at)
            weather_rows.extend(r.model_dump() for r in w_validated)

            a_params = {
                "latitude": city.latitude,
                "longitude": city.longitude,
                "hourly": "pm2_5,pm10,us_aqi",
                "past_days": 1,
                "forecast_days": 3,
                "timezone": "UTC",
            }
            a_payload = request_json_with_retry(client, OPENMETEO_AIR_URL, a_params)
            a_validated = parse_openmeteo_air_payload(city, a_payload, effective_ingested_at)
            air_rows.extend(r.model_dump() for r in a_validated)

            logger.info(
                "LEVEL=INFO event=openmeteo_city_fetched city=%s weather_hours=%d air_hours=%d",
                city.city_slug,
                len(w_validated),
                len(a_validated),
            )

    return weather_rows, air_rows
