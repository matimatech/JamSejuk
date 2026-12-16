from __future__ import annotations

import json
import math
import os
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ingestion.config import PIPELINE_DIR, REPO_ROOT, PipelineConfig
from ingestion.feedback_puller import (
    ensure_empty_feedback_parquet,
    pull_incremental_feedback,
)
from ingestion.run_ingestion import OPENAQ_ARROW_SCHEMA, ensure_empty_openaq_parquet
from ingestion.schemas import compute_epa_us_aqi_from_pm25, normalize_utc_timestamp
from sync_to_postgres import run_sync

GOLDEN_VECTORS_PATH = REPO_ROOT / "docs" / "product" / "golden_test_vectors.json"
DBT_DIR = PIPELINE_DIR / "dbt"

ACTIVITY_WEIGHTS: dict[str, dict[str, float]] = {
    "olahraga_lari": {"air": 0.35, "temp": 0.30, "rain": 0.20, "uv": 0.10, "wind": 0.05},
    "komuter_motor": {"air": 0.15, "temp": 0.15, "rain": 0.45, "uv": 0.05, "wind": 0.20},
    "santai_keluarga": {"air": 0.30, "temp": 0.25, "rain": 0.25, "uv": 0.15, "wind": 0.05},
}

FACTOR_ORDER = {"air": 1, "temp": 2, "rain": 3, "uv": 4, "wind": 5}


def round_int(x: float) -> int:
    return int(math.floor(x + 0.5))


def round_1(x: float) -> float:
    return math.floor(x * 10.0 + 0.5) / 10.0


def round_2(x: float) -> float:
    return math.floor(x * 100.0 + 0.5) / 100.0


def evaluate_hourly_vector_python(inp: dict[str, Any]) -> dict[str, Any]:
    """Reference implementation of SCORING_METHODOLOGY.md 1:1 in Python."""
    activity = inp["activity"]
    weights = ACTIVITY_WEIGHTS[activity]

    tz = ZoneInfo(inp["timezone"])
    slot_dt = normalize_utc_timestamp(inp["hour_slot_utc"])
    local_dt = slot_dt.astimezone(tz)
    local_hour = inp.get("local_hour", local_dt.hour)
    is_active_window = 5 <= local_hour <= 20

    pm25 = float(inp["pm25_ugm3"])
    us_aqi = (
        int(inp["us_aqi"])
        if inp.get("us_aqi") is not None
        else compute_epa_us_aqi_from_pm25(pm25)
    )
    app_temp = float(inp["apparent_temp_c"])
    rain_prob = int(inp["rain_prob_pct"])
    precip_mm = float(inp["precip_mm"])
    uv = float(inp["uv_index"])
    wind = float(inp["wind_kmh"])

    # 5 Sub-scores
    if us_aqi <= 50:
        s_air_raw = 100.0
    elif us_aqi <= 100:
        s_air_raw = 100.0 - 0.8 * (us_aqi - 50.0)
    elif us_aqi <= 150:
        s_air_raw = 60.0 - 0.7 * (us_aqi - 100.0)
    elif us_aqi < 200:
        s_air_raw = 25.0 - 0.5 * (us_aqi - 150.0)
    else:
        s_air_raw = 0.0

    if 22.0 <= app_temp <= 27.0:
        s_temp_raw = 100.0
    elif 27.0 < app_temp < 38.0:
        s_temp_raw = 100.0 * (38.0 - app_temp) / 11.0
    elif app_temp >= 38.0:
        s_temp_raw = 0.0
    elif 14.0 <= app_temp < 22.0:
        s_temp_raw = 100.0 - 5.0 * (22.0 - app_temp)
    else:
        s_temp_raw = max(0.0, 60.0 - 7.5 * (14.0 - app_temp))

    if precip_mm > 2.0 or rain_prob >= 85:
        s_rain_raw = 0.0
    elif rain_prob <= 15:
        s_rain_raw = 100.0
    else:
        s_rain_raw = 100.0 * (85.0 - rain_prob) / 70.0

    if uv <= 2.0:
        s_uv_raw = 100.0
    elif uv <= 5.0:
        s_uv_raw = 100.0 - (20.0 / 3.0) * (uv - 2.0)
    elif uv <= 7.0:
        s_uv_raw = 80.0 - 15.0 * (uv - 5.0)
    elif uv <= 8.0:
        s_uv_raw = 50.0 - 25.0 * (uv - 7.0)
    elif uv < 11.0:
        s_uv_raw = 25.0 * (11.0 - uv) / 3.0
    else:
        s_uv_raw = 0.0

    if wind < 5.0:
        s_wind_raw = max(0.0, 85.0 + 3.0 * wind)
    elif wind <= 18.0:
        s_wind_raw = 100.0
    elif wind < 40.0:
        s_wind_raw = 100.0 * (40.0 - wind) / 22.0
    else:
        s_wind_raw = 0.0

    sub_scores = {
        "s_air": round_2(s_air_raw),
        "s_temp": round_2(s_temp_raw),
        "s_rain": round_2(s_rain_raw),
        "s_uv": round_2(s_uv_raw),
        "s_wind": round_2(s_wind_raw),
    }

    base_score = round_2(
        weights["air"] * sub_scores["s_air"]
        + weights["temp"] * sub_scores["s_temp"]
        + weights["rain"] * sub_scores["s_rain"]
        + weights["uv"] * sub_scores["s_uv"]
        + weights["wind"] * sub_scores["s_wind"]
    )

    aqi_cap = activity in ("olahraga_lari", "santai_keluarga") and us_aqi >= 155
    rain_cap = rain_prob >= 70 or precip_mm > 2.0
    wind_cap = activity == "komuter_motor" and wind >= 35.0
    is_safety_capped = aqi_cap or rain_cap or wind_cap

    if aqi_cap and rain_cap:
        safety_cap_reason = "aqi_and_rain"
    elif aqi_cap:
        safety_cap_reason = "aqi_unhealthy"
    elif rain_cap and wind_cap:
        safety_cap_reason = "rain_and_wind"
    elif rain_cap:
        safety_cap_reason = "rain_high"
    elif wind_cap:
        safety_cap_reason = "wind_strong"
    else:
        safety_cap_reason = None

    effective_cap = 30.0 if aqi_cap else (35.0 if (rain_cap or wind_cap) else 100.0)
    comfort_score = round_int(min(base_score, effective_cap))

    if is_safety_capped or comfort_score < 50:
        decision_status = "no_ideal_window"
    elif comfort_score >= 75:
        decision_status = "ideal"
    else:
        decision_status = "compromise"

    pm25_lag3 = inp.get("pm25_lag3_ugm3")
    temp_lag3 = inp.get("apparent_temp_lag3_c")
    air_improving_3h = bool(
        pm25_lag3 is not None
        and float(pm25_lag3) >= 15.0
        and ((float(pm25_lag3) - pm25) / float(pm25_lag3)) >= 0.15
    )
    temp_cooling_3h = bool(
        temp_lag3 is not None
        and float(temp_lag3) >= 28.0
        and ((float(temp_lag3) - app_temp) / float(temp_lag3)) >= 0.15
    )

    if 5 <= local_hour <= 10:
        time_tag = "pagi"
    elif 11 <= local_hour <= 14:
        time_tag = "siang"
    elif 15 <= local_hour <= 18:
        time_tag = "sore"
    else:
        time_tag = "malam"

    factors = [
        {
            "code": "air",
            "s": sub_scores["s_air"],
            "w": weights["air"],
            "cap": aqi_cap,
            "pos": f"polusi {time_tag} menurun" if air_improving_3h else f"udara {time_tag} bersih",
            "caution": "udara agak berkabut polusi",
            "blocker": "polusi udara pekat",
        },
        {
            "code": "temp",
            "s": sub_scores["s_temp"],
            "w": weights["temp"],
            "cap": False,
            "pos": "suhu mulai teduh" if temp_cooling_3h else "suhu terasa sejuk",
            "caution": "udara terasa agak gerah",
            "blocker": "suhu terasa menyengat",
        },
        {
            "code": "rain",
            "s": sub_scores["s_rain"],
            "w": weights["rain"],
            "cap": rain_cap,
            "pos": "cuaca cerah minim hujan",
            "caution": "ada potensi gerimis",
            "blocker": "peluang hujan tinggi",
        },
        {
            "code": "uv",
            "s": sub_scores["s_uv"],
            "w": weights["uv"],
            "cap": False,
            "pos": "sinar UV masih ramah",
            "caution": "terik UV mulai naik",
            "blocker": "paparan UV sangat terik",
        },
        {
            "code": "wind",
            "s": sub_scores["s_wind"],
            "w": weights["wind"],
            "cap": wind_cap,
            "pos": "angin bertiup nyaman",
            "caution": "angin cukup kencang",
            "blocker": "angin jalanan kencang",
        },
    ]

    def cap_first(s: str) -> str:
        return s[0].upper() + s[1:]

    if is_safety_capped or comfort_score < 50:
        cands = [f for f in factors if f["cap"] or f["s"] < 55.0]
        if not cands:
            cands = sorted(
                factors,
                key=lambda f: (-round(f["w"] * (100.0 - f["s"]), 6), FACTOR_ORDER[f["code"]]),
            )[:1]
        else:
            cands.sort(
                key=lambda f: (
                    0 if f["cap"] else 1,
                    -round(f["w"] * (100.0 - f["s"]), 6),
                    FACTOR_ORDER[f["code"]],
                )
            )
        if len(cands) >= 2:
            reason_text = f"Hindari dulu: {cands[0]['blocker']} & {cands[1]['blocker']}."
        else:
            reason_text = f"Hindari dulu: {cands[0]['blocker']}."
    elif comfort_score >= 75:
        cands = [f for f in factors if f["s"] >= 75.0]
        cands.sort(key=lambda f: (-round(f["w"] * f["s"], 6), FACTOR_ORDER[f["code"]]))
        if len(cands) >= 2:
            reason_text = f"{cap_first(cands[0]['pos'])} & {cands[1]['pos']}."
        else:
            reason_text = f"{cap_first(cands[0]['pos'])}."
    else:
        p_best = sorted(
            factors,
            key=lambda f: (
                0 if f["s"] >= 75.0 else 1,
                -round(f["w"] * f["s"], 6),
                FACTOR_ORDER[f["code"]],
            ),
        )[0]
        rem = [f for f in factors if f["code"] != p_best["code"]]
        c_worst = sorted(
            rem,
            key=lambda f: (
                0 if f["s"] < 75.0 else 1,
                -round(f["w"] * (100.0 - f["s"]), 6) if f["s"] < 75.0 else f["s"],
                FACTOR_ORDER[f["code"]],
            ),
        )[0]
        reason_text = f"{cap_first(p_best['pos'])}, namun {c_worst['caution']}."

    return {
        "derived_us_aqi": us_aqi,
        "is_active_window": is_active_window,
        "sub_scores": sub_scores,
        "base_score": base_score,
        "comfort_score": comfort_score,
        "is_safety_capped": is_safety_capped,
        "safety_cap_reason": safety_cap_reason,
        "decision_status": decision_status,
        "trend_flags": {
            "air_improving_3h": air_improving_3h,
            "temp_cooling_3h": temp_cooling_3h,
        },
        "hour_reason_text": reason_text,
    }


def _load_golden_spec() -> dict[str, Any]:
    return json.loads(GOLDEN_VECTORS_PATH.read_text(encoding="utf-8"))


def _run_dbt_build_isolated(
    tmp_path: Path,
    weather_rows: list[dict[str, Any]],
    air_rows: list[dict[str, Any]],
    openaq_rows: list[dict[str, Any]],
    pipeline_now_utc: str,
) -> Path:
    bronze_dir = tmp_path / "bronze"
    duckdb_file = tmp_path / "test_warehouse.duckdb"

    w_dir = bronze_dir / "openmeteo_weather" / "ingest_date=2026-12-16"
    a_dir = bronze_dir / "openmeteo_air" / "ingest_date=2026-12-16"
    w_dir.mkdir(parents=True, exist_ok=True)
    a_dir.mkdir(parents=True, exist_ok=True)

    pq.write_table(pa.Table.from_pylist(weather_rows), w_dir / "weather.parquet")
    pq.write_table(pa.Table.from_pylist(air_rows), a_dir / "air.parquet")

    if openaq_rows:
        o_dir = bronze_dir / "openaq_sensors" / "ingest_date=2026-12-16"
        o_dir.mkdir(parents=True, exist_ok=True)
        pq.write_table(
            pa.Table.from_pylist(openaq_rows, schema=OPENAQ_ARROW_SCHEMA),
            o_dir / "openaq.parquet",
        )
    else:
        ensure_empty_openaq_parquet(bronze_dir)

    ensure_empty_feedback_parquet(bronze_dir)

    vars_json = json.dumps(
        {
            "bronze_base_path": bronze_dir.as_posix(),
            "pipeline_now_utc": pipeline_now_utc,
        }
    )
    env = os.environ.copy()
    env["DUCKDB_PATH"] = duckdb_file.as_posix()

    dbt_exe = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    cmd = [
        str(dbt_exe),
        "build",
        "--profiles-dir",
        ".",
        "--target-path",
        (tmp_path / "dbt_target").as_posix(),
        "--log-path",
        (tmp_path / "dbt_logs").as_posix(),
        "--vars",
        vars_json,
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(DBT_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"dbt build gagal:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return duckdb_file


GOLDEN_SPEC = _load_golden_spec()


def test_golden_vectors_count_is_11() -> None:
    total = len(GOLDEN_SPEC["hourly_vectors"]) + len(GOLDEN_SPEC["daily_window_vectors"])
    assert len(GOLDEN_SPEC["hourly_vectors"]) == 9
    assert len(GOLDEN_SPEC["daily_window_vectors"]) == 2
    assert total == 11


@pytest.mark.parametrize(
    "vec",
    GOLDEN_SPEC["hourly_vectors"],
    ids=[v["vector_id"] for v in GOLDEN_SPEC["hourly_vectors"]],
)
def test_hourly_golden_vectors_python_exact(vec: dict[str, Any]) -> None:
    actual = evaluate_hourly_vector_python(vec["input"])
    exp = vec["expected"]

    assert actual["derived_us_aqi"] == exp["derived_us_aqi"]
    assert actual["is_active_window"] is exp["is_active_window"]
    for sk, sv in exp["sub_scores"].items():
        assert abs(actual["sub_scores"][sk] - sv) <= 0.01, f"{vec['vector_id']} {sk} mismatch"
    assert abs(actual["base_score"] - exp["base_score"]) <= 0.01
    assert actual["comfort_score"] == exp["comfort_score"]
    assert actual["is_safety_capped"] is exp["is_safety_capped"]
    assert actual["safety_cap_reason"] == exp["safety_cap_reason"]
    assert actual["decision_status"] == exp["decision_status"]
    assert actual["trend_flags"] == exp["trend_flags"]
    assert actual["hour_reason_text"] == exp["hour_reason_text"]


def test_all_9_hourly_golden_vectors_in_dbt_duckdb(tmp_path: Path) -> None:
    """Execute actual jamsejuk_dbt SQL models on all 9 hourly golden vectors (GTV-01..GTV-09)."""
    now_dt = normalize_utc_timestamp("2026-12-16T08:00:00Z")
    weather_map: dict[tuple[str, str], dict[str, Any]] = {}
    air_map: dict[tuple[str, str], dict[str, Any]] = {}

    # Seed baseline hours across all 9 cities so gold_daily_decisions singular tests also pass 100%
    cities_seed = [
        "jakarta",
        "bandung",
        "surabaya",
        "yogyakarta",
        "semarang",
        "medan",
        "denpasar",
        "makassar",
        "jayapura",
    ]
    for slug in cities_seed:
        for h_off in range(-20, 44):
            ts = (now_dt + timedelta(hours=h_off)).strftime("%Y-%m-%dT%H:%M:%SZ")
            key = (slug, ts)
            weather_map[key] = {
                "city_slug": slug,
                "hour_slot_utc": normalize_utc_timestamp(ts),
                "temp_c": 25.0,
                "apparent_temp_c": 26.0,
                "rain_prob_pct": 10,
                "precip_mm": 0.0,
                "uv_index": 1.5,
                "wind_kmh": 10.0,
                "ingested_at_utc": now_dt,
            }
            air_map[key] = {
                "city_slug": slug,
                "hour_slot_utc": normalize_utc_timestamp(ts),
                "model_pm25_ugm3": 10.0,
                "model_pm10_ugm3": 18.0,
                "model_us_aqi": 42,
                "ingested_at_utc": now_dt,
            }

    # Overlay exact GTV-01..GTV-09 inputs and their -3h lag rows
    for vec in GOLDEN_SPEC["hourly_vectors"]:
        inp = vec["input"]
        slug = inp["city_slug"]
        slot_dt = normalize_utc_timestamp(inp["hour_slot_utc"])
        slot_iso = slot_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        lag3_dt = slot_dt - timedelta(hours=3)
        lag3_iso = lag3_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        weather_map[(slug, lag3_iso)] = {
            "city_slug": slug,
            "hour_slot_utc": lag3_dt,
            "temp_c": float(inp["temp_c"]),
            "apparent_temp_c": float(inp["apparent_temp_lag3_c"]),
            "rain_prob_pct": 10,
            "precip_mm": 0.0,
            "uv_index": 1.0,
            "wind_kmh": 10.0,
            "ingested_at_utc": now_dt,
        }
        air_map[(slug, lag3_iso)] = {
            "city_slug": slug,
            "hour_slot_utc": lag3_dt,
            "model_pm25_ugm3": float(inp["pm25_lag3_ugm3"]),
            "model_pm10_ugm3": 25.0,
            "model_us_aqi": compute_epa_us_aqi_from_pm25(float(inp["pm25_lag3_ugm3"])),
            "ingested_at_utc": now_dt,
        }

        weather_map[(slug, slot_iso)] = {
            "city_slug": slug,
            "hour_slot_utc": slot_dt,
            "temp_c": float(inp["temp_c"]),
            "apparent_temp_c": float(inp["apparent_temp_c"]),
            "rain_prob_pct": int(inp["rain_prob_pct"]),
            "precip_mm": float(inp["precip_mm"]),
            "uv_index": float(inp["uv_index"]),
            "wind_kmh": float(inp["wind_kmh"]),
            "ingested_at_utc": now_dt,
        }
        air_map[(slug, slot_iso)] = {
            "city_slug": slug,
            "hour_slot_utc": slot_dt,
            "model_pm25_ugm3": float(inp["pm25_ugm3"]),
            "model_pm10_ugm3": 30.0,
            "model_us_aqi": int(inp["us_aqi"]) if inp["us_aqi"] is not None else None,
            "ingested_at_utc": now_dt,
        }

    duckdb_file = _run_dbt_build_isolated(
        tmp_path=tmp_path,
        weather_rows=list(weather_map.values()),
        air_rows=list(air_map.values()),
        openaq_rows=[],
        pipeline_now_utc="2026-12-16T08:00:00Z",
    )

    conn = duckdb.connect(str(duckdb_file), read_only=True)
    try:
        conn.execute("SET TimeZone = 'UTC';")
        for vec in GOLDEN_SPEC["hourly_vectors"]:
            inp = vec["input"]
            exp = vec["expected"]
            row = conn.execute(
                """
                SELECT
                    is_active_window,
                    comfort_score,
                    is_safety_capped,
                    safety_cap_reason,
                    us_aqi,
                    hour_reason_text
                FROM gold_hourly_scores
                WHERE city_slug = ?
                  AND activity = ?
                  AND hour_slot_utc = CAST(? AS TIMESTAMPTZ)
                """,
                [inp["city_slug"], inp["activity"], inp["hour_slot_utc"]],
            ).fetchone()
            assert row is not None, f"Row missing in gold_hourly_scores for {vec['vector_id']}"
            assert bool(row[0]) is exp["is_active_window"]
            assert int(row[1]) == exp["comfort_score"], f"{vec['vector_id']} comfort_score mismatch"
            assert bool(row[2]) is exp["is_safety_capped"]
            assert row[3] == exp["safety_cap_reason"]
            assert int(row[4]) == exp["derived_us_aqi"]
            assert row[5] == exp["hour_reason_text"], f"{vec['vector_id']} reason mismatch"
    finally:
        conn.close()


@pytest.mark.parametrize(
    "dwv",
    GOLDEN_SPEC["daily_window_vectors"],
    ids=[v["vector_id"] for v in GOLDEN_SPEC["daily_window_vectors"]],
)
def test_daily_window_golden_vectors_in_dbt_duckdb(
    dwv: dict[str, Any],
    tmp_path: Path,
) -> None:
    """Verify DWV-01 (Jayapura WIT night shift & non-overlapping top-2) and DWV-02 (Denpasar no_ideal_window & least_risk_window) directly in dbt."""
    ctx = dwv["context"]
    exp = dwv["expected"]
    req_utc_str = ctx["request_time_utc"]
    req_utc_dt = normalize_utc_timestamp(req_utc_str)
    tz = ZoneInfo(ctx["timezone"])
    req_local_dt = req_utc_dt.astimezone(tz)

    # Verify horizon shift rule (>= 21:00 local -> besok)
    actual_horizon_mode = "besok" if req_local_dt.hour >= 21 else "hari_ini"
    actual_horizon_label = "Rekomendasi Besok" if actual_horizon_mode == "besok" else "Hari Ini"
    expected_date = (
        (req_local_dt.date() + timedelta(days=1)).isoformat()
        if actual_horizon_mode == "besok"
        else req_local_dt.date().isoformat()
    )
    assert actual_horizon_mode == ctx["expected_horizon_mode"]
    assert actual_horizon_label == ctx["expected_horizon_label"]
    assert expected_date == ctx["expected_target_date_local"]

    weather_rows: list[dict[str, Any]] = []
    air_rows: list[dict[str, Any]] = []

    # Populate baseline rows for the other 8 cities so all 54 rows of gold_daily_decisions build & pass dbt tests
    other_cities = [
        s
        for s in [
            "jakarta",
            "bandung",
            "surabaya",
            "yogyakarta",
            "semarang",
            "medan",
            "denpasar",
            "makassar",
            "jayapura",
        ]
        if s != ctx["city_slug"]
    ]
    base_hour_utc = req_utc_dt.replace(minute=0, second=0, microsecond=0)
    for slug in other_cities:
        for h_off in range(-12, 44):
            ts = base_hour_utc + timedelta(hours=h_off)
            weather_rows.append(
                {
                    "city_slug": slug,
                    "hour_slot_utc": ts,
                    "temp_c": 25.0,
                    "apparent_temp_c": 25.5,
                    "rain_prob_pct": 10,
                    "precip_mm": 0.0,
                    "uv_index": 1.5,
                    "wind_kmh": 10.0,
                    "ingested_at_utc": req_utc_dt,
                }
            )
            air_rows.append(
                {
                    "city_slug": slug,
                    "hour_slot_utc": ts,
                    "model_pm25_ugm3": 10.0,
                    "model_pm10_ugm3": 18.0,
                    "model_us_aqi": 42,
                    "ingested_at_utc": req_utc_dt,
                }
            )

    # For target city, also seed the opposite horizon day so both hari_ini & besok rows are valid
    alt_day_offset = -24 if actual_horizon_mode == "besok" else 24
    for h_item in dwv["input_hours"]:
        slot_dt = normalize_utc_timestamp(h_item["hour_slot_utc"])
        weather_rows.append(
            {
                "city_slug": ctx["city_slug"],
                "hour_slot_utc": slot_dt,
                "temp_c": float(h_item["apparent_temp_c"]) - 0.8,
                "apparent_temp_c": float(h_item["apparent_temp_c"]),
                "rain_prob_pct": int(h_item["rain_prob_pct"]),
                "precip_mm": float(h_item["precip_mm"]),
                "uv_index": float(h_item["uv_index"]),
                "wind_kmh": float(h_item["wind_kmh"]),
                "ingested_at_utc": req_utc_dt,
            }
        )
        air_rows.append(
            {
                "city_slug": ctx["city_slug"],
                "hour_slot_utc": slot_dt,
                "model_pm25_ugm3": float(h_item["pm25_ugm3"]),
                "model_pm10_ugm3": 25.0,
                "model_us_aqi": int(h_item["us_aqi"]),
                "ingested_at_utc": req_utc_dt,
            }
        )
        # Seed alternate horizon day copy so dbt singular tests across 54 rows succeed
        alt_dt = slot_dt + timedelta(hours=alt_day_offset)
        if abs((alt_dt - req_utc_dt).total_seconds()) <= 48 * 3600:
            weather_rows.append(
                {
                    "city_slug": ctx["city_slug"],
                    "hour_slot_utc": alt_dt,
                    "temp_c": 25.0,
                    "apparent_temp_c": 25.5,
                    "rain_prob_pct": 10,
                    "precip_mm": 0.0,
                    "uv_index": 1.5,
                    "wind_kmh": 10.0,
                    "ingested_at_utc": req_utc_dt,
                }
            )
            air_rows.append(
                {
                    "city_slug": ctx["city_slug"],
                    "hour_slot_utc": alt_dt,
                    "model_pm25_ugm3": 10.0,
                    "model_pm10_ugm3": 18.0,
                    "model_us_aqi": 42,
                    "ingested_at_utc": req_utc_dt,
                }
            )

    # Also ensure today's 19:00-20:00 WIT exists when DWV-01 runs at 21:15 WIT so hari_ini row has a candidate window
    if actual_horizon_mode == "besok":
        for h_back in (2, 1):
            ts_back = req_utc_dt.replace(minute=0, second=0, microsecond=0) - timedelta(hours=h_back)
            weather_rows.append(
                {
                    "city_slug": ctx["city_slug"],
                    "hour_slot_utc": ts_back,
                    "temp_c": 25.0,
                    "apparent_temp_c": 25.5,
                    "rain_prob_pct": 10,
                    "precip_mm": 0.0,
                    "uv_index": 0.0,
                    "wind_kmh": 9.0,
                    "ingested_at_utc": req_utc_dt,
                }
            )
            air_rows.append(
                {
                    "city_slug": ctx["city_slug"],
                    "hour_slot_utc": ts_back,
                    "model_pm25_ugm3": 10.0,
                    "model_pm10_ugm3": 18.0,
                    "model_us_aqi": 42,
                    "ingested_at_utc": req_utc_dt,
                }
            )

    duckdb_file = _run_dbt_build_isolated(
        tmp_path=tmp_path,
        weather_rows=weather_rows,
        air_rows=air_rows,
        openaq_rows=[],
        pipeline_now_utc=req_utc_str,
    )

    conn = duckdb.connect(str(duckdb_file), read_only=True)
    try:
        row = conn.execute(
            """
            SELECT
                CAST(target_date_local AS VARCHAR),
                decision_status,
                CAST(best_windows_json AS VARCHAR),
                CAST(least_risk_window_json AS VARCHAR),
                CAST(avoid_windows_json AS VARCHAR)
            FROM gold_daily_decisions
            WHERE city_slug = ? AND activity = ? AND horizon_mode = ?
            """,
            [ctx["city_slug"], ctx["activity"], ctx["expected_horizon_mode"]],
        ).fetchone()
        assert row is not None
        target_date_str, decision_status, best_json, lr_json, avoid_json = row
        assert target_date_str == ctx["expected_target_date_local"]
        assert decision_status == exp["decision_status"]
        assert json.loads(best_json) == exp["best_windows"]
        actual_lr = json.loads(lr_json) if lr_json is not None else None
        assert actual_lr == exp["least_risk_window"]
        assert json.loads(avoid_json) == exp["avoid_windows"]
    finally:
        conn.close()


def test_four_dq_gates_and_sqlite_fallback_sync_and_feedback_watermark(tmp_path: Path) -> None:
    """Verify 4 OpenAQ DQ gates in dim_sensors, PostgreSQL->SQLite fallback sync, and watermark feedback back-ingestion."""
    now_str = "2026-12-16T08:00:00Z"
    now_dt = normalize_utc_timestamp(now_str)

    weather_rows: list[dict[str, Any]] = []
    air_rows: list[dict[str, Any]] = []
    for slug in [
        "jakarta",
        "bandung",
        "surabaya",
        "yogyakarta",
        "semarang",
        "medan",
        "denpasar",
        "makassar",
        "jayapura",
    ]:
        for h_off in range(-18, 44):
            ts = now_dt + timedelta(hours=h_off)
            weather_rows.append(
                {
                    "city_slug": slug,
                    "hour_slot_utc": ts,
                    "temp_c": 25.0,
                    "apparent_temp_c": 26.0,
                    "rain_prob_pct": 10,
                    "precip_mm": 0.0,
                    "uv_index": 1.5,
                    "wind_kmh": 11.0,
                    "ingested_at_utc": now_dt,
                }
            )
            air_rows.append(
                {
                    "city_slug": slug,
                    "hour_slot_utc": ts,
                    "model_pm25_ugm3": 14.0,
                    "model_pm10_ugm3": 22.0,
                    "model_us_aqi": 55,
                    "ingested_at_utc": now_dt,
                }
            )

    # 1 healthy Jakarta sensor (varied readings within 25 km & <=3h) + 1 frozen Bandung sensor (stddev == 0)
    openaq_rows = [
        {
            "city_slug": "jakarta",
            "location_id": 101,
            "sensor_id": 1001,
            "station_name": "Bundaran HI",
            "provider_name": "BMKG",
            "station_lat": -6.1950,
            "station_lon": 106.8230,
            "distance_m": 2900.0,
            "hour_slot_utc": now_dt - timedelta(hours=2),
            "measured_at_utc": now_dt - timedelta(hours=2),
            "raw_pm25_ugm3": 18.4,
            "ingested_at_utc": now_dt,
        },
        {
            "city_slug": "jakarta",
            "location_id": 101,
            "sensor_id": 1001,
            "station_name": "Bundaran HI",
            "provider_name": "BMKG",
            "station_lat": -6.1950,
            "station_lon": 106.8230,
            "distance_m": 2900.0,
            "hour_slot_utc": now_dt - timedelta(hours=1),
            "measured_at_utc": now_dt - timedelta(hours=1),
            "raw_pm25_ugm3": 20.6,
            "ingested_at_utc": now_dt,
        },
        # Frozen sensor in Bandung (identical 25.0 twice -> stddev 0 -> must FAIL gate_unfrozen)
        {
            "city_slug": "bandung",
            "location_id": 202,
            "sensor_id": 2002,
            "station_name": "Dago Frozen",
            "provider_name": "OpenAQ",
            "station_lat": -6.9000,
            "station_lon": 107.6100,
            "distance_m": 2100.0,
            "hour_slot_utc": now_dt - timedelta(hours=2),
            "measured_at_utc": now_dt - timedelta(hours=2),
            "raw_pm25_ugm3": 25.0,
            "ingested_at_utc": now_dt,
        },
        {
            "city_slug": "bandung",
            "location_id": 202,
            "sensor_id": 2002,
            "station_name": "Dago Frozen",
            "provider_name": "OpenAQ",
            "station_lat": -6.9000,
            "station_lon": 107.6100,
            "distance_m": 2100.0,
            "hour_slot_utc": now_dt - timedelta(hours=1),
            "measured_at_utc": now_dt - timedelta(hours=1),
            "raw_pm25_ugm3": 25.0,
            "ingested_at_utc": now_dt,
        },
    ]

    duckdb_file = _run_dbt_build_isolated(
        tmp_path=tmp_path,
        weather_rows=weather_rows,
        air_rows=air_rows,
        openaq_rows=openaq_rows,
        pipeline_now_utc=now_str,
    )

    conn = duckdb.connect(str(duckdb_file), read_only=True)
    try:
        jkt = conn.execute(
            "SELECT active_source, active_station_count FROM gold_cities WHERE city_slug = 'jakarta'"
        ).fetchone()
        bdg = conn.execute(
            "SELECT active_source, active_station_count FROM gold_cities WHERE city_slug = 'bandung'"
        ).fetchone()
        assert jkt == ("sensor_fisik", 1)
        assert bdg == ("estimasi_model", 0)
    finally:
        conn.close()

    # Test automatic fallback from unreachable PostgreSQL to local SQLite
    sqlite_target = tmp_path / "serving_fallback.sqlite3"
    cfg = PipelineConfig(
        openaq_api_key="",
        duckdb_path=duckdb_file,
        database_url="postgresql://jamsejuk:down@127.0.0.1:59997/jamsejuk_serving",
        local_sqlite_path=sqlite_target,
        jamsejuk_env="development",
        fastapi_internal_base_url="",
        jamsejuk_cache_token="test_token",
    )
    sync_summary = run_sync(cfg=cfg)
    assert sync_summary["backend"] == "sqlite_local_fallback"
    assert sync_summary["gold_cities"] == 9
    assert sync_summary["gold_daily_decisions"] == 54

    # Insert 1 user feedback row into SQLite and test incremental watermark pull
    with sqlite3.connect(str(sqlite_target)) as sconn:
        sconn.execute(
            """
            INSERT INTO app_user_feedback (
                feedback_id, city_slug, activity, hour_slot_utc,
                is_comfortable, displayed_score, data_source_type,
                anon_client_id, created_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "fb_test_001",
                "jakarta",
                "olahraga_lari",
                "2026-12-16T08:00:00Z",
                1,
                88,
                "sensor_fisik",
                "anon-uuid-12345678",
                "2026-12-16T08:10:00Z",
            ),
        )
        sconn.commit()

    # Use short temp root to stay well below Windows MAX_PATH (260 chars) for dlt internal files
    with tempfile.TemporaryDirectory(prefix="js_") as short_tmp:
        fb_data_dir = Path(short_tmp) / "lake"
        pulled_first = pull_incremental_feedback(cfg=cfg, data_dir=fb_data_dir)
        pulled_second = pull_incremental_feedback(cfg=cfg, data_dir=fb_data_dir)
        assert pulled_first == 1
        assert pulled_second == 0
