import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app
from app.repository import SqliteServingRepository


def _seed_test_database(db_path: Path, updated_at_utc: str = "2026-12-16T08:04:00Z") -> None:
    conn = sqlite3.connect(str(db_path))
    cities = [
        ("jakarta", "Jakarta", "DKI Jakarta", -6.2088, 106.8456, "Asia/Jakarta", "WIB", "sensor_fisik", 4, "OpenAQ + Open-Meteo", 1, updated_at_utc),
        ("bandung", "Bandung", "Jawa Barat", -6.9175, 107.6191, "Asia/Jakarta", "WIB", "sensor_fisik", 1, "OpenAQ (Dago) + Open-Meteo", 2, updated_at_utc),
        ("denpasar", "Denpasar", "Bali", -8.6705, 115.2126, "Asia/Makassar", "WITA", "estimasi_model", 0, "Open-Meteo", 7, updated_at_utc),
        ("jayapura", "Jayapura", "Papua", -2.5337, 140.7181, "Asia/Jayapura", "WIT", "estimasi_model", 0, "Open-Meteo", 9, updated_at_utc),
    ]
    conn.executemany(
        """
        INSERT INTO gold_cities (
            city_slug, city_name, province, latitude, longitude,
            timezone, tz_label, active_source, active_station_count,
            provider_summary, display_order, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        cities,
    )

    bandung_best_lari = [
        {
            "rank": 1,
            "start_local": "16:00",
            "end_local": "18:00",
            "hour_slot_utc": "2026-12-16T09:00:00Z",
            "comfort_score": 86,
            "reason_text": "Suhu mulai teduh & polusi sore menurun.",
            "metrics": {
                "apparent_temp_c": 26.4,
                "us_aqi": 58,
                "pm25_ugm3": 15.2,
                "rain_prob_pct": 10,
                "uv_index": 1.8,
                "wind_kmh": 12.0,
            },
        },
        {
            "rank": 2,
            "start_local": "06:00",
            "end_local": "08:00",
            "hour_slot_utc": "2026-12-15T23:00:00Z",
            "comfort_score": 81,
            "reason_text": "Udara pagi bersih & sinar UV masih ramah.",
            "metrics": {
                "apparent_temp_c": 24.8,
                "us_aqi": 64,
                "pm25_ugm3": 18.0,
                "rain_prob_pct": 15,
                "uv_index": 1.2,
                "wind_kmh": 8.5,
            },
        },
    ]
    bandung_best_motor = [
        {
            "rank": 1,
            "start_local": "07:00",
            "end_local": "09:00",
            "hour_slot_utc": "2026-12-16T00:00:00Z",
            "comfort_score": 91,
            "reason_text": "Jalanan kering minim peluang hujan & angin tenang.",
            "metrics": {
                "apparent_temp_c": 27.1,
                "us_aqi": 82,
                "pm25_ugm3": 26.5,
                "rain_prob_pct": 5,
                "uv_index": 2.4,
                "wind_kmh": 9.0,
            },
        }
    ]
    bandung_avoid = [
        {
            "start_local": "11:00",
            "end_local": "14:00",
            "worst_score": 32,
            "reason_text": "Hindari dulu: suhu siang menyengat & peluang hujan tinggi.",
        }
    ]

    denpasar_least_risk = {
        "rank": 1,
        "start_local": "05:00",
        "end_local": "07:00",
        "hour_slot_utc": "2026-12-15T21:00:00Z",
        "comfort_score": 35,
        "reason_text": "Hindari dulu: peluang hujan tinggi seharian.",
        "metrics": {
            "apparent_temp_c": 28.0,
            "us_aqi": 72,
            "pm25_ugm3": 22.0,
            "rain_prob_pct": 75,
            "uv_index": 0.5,
            "wind_kmh": 24.0,
        },
    }

    jayapura_besok_best = [
        {
            "rank": 1,
            "start_local": "06:00",
            "end_local": "08:00",
            "hour_slot_utc": "2026-12-16T21:00:00Z",
            "comfort_score": 89,
            "reason_text": "Udara pagi bersih & suhu terasa sejuk.",
            "metrics": {
                "apparent_temp_c": 25.2,
                "us_aqi": 38,
                "pm25_ugm3": 9.1,
                "rain_prob_pct": 10,
                "uv_index": 1.1,
                "wind_kmh": 10.0,
            },
        }
    ]

    decisions = [
        (
            "bandung",
            "olahraga_lari",
            "hari_ini",
            "2026-12-16",
            "ideal",
            "sensor_fisik",
            0,
            "Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo",
            json.dumps(bandung_best_lari),
            None,
            json.dumps(bandung_avoid),
            updated_at_utc,
        ),
        (
            "bandung",
            "komuter_motor",
            "hari_ini",
            "2026-12-16",
            "ideal",
            "sensor_fisik",
            0,
            "Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo",
            json.dumps(bandung_best_motor),
            None,
            json.dumps(bandung_avoid),
            updated_at_utc,
        ),
        (
            "denpasar",
            "olahraga_lari",
            "hari_ini",
            "2026-12-16",
            "no_ideal_window",
            "estimasi_model",
            1,
            "Estimasi Model Area (Open-Meteo)",
            json.dumps([]),
            json.dumps(denpasar_least_risk),
            json.dumps(bandung_avoid),
            updated_at_utc,
        ),
        (
            "jayapura",
            "olahraga_lari",
            "besok",
            "2026-12-17",
            "ideal",
            "estimasi_model",
            1,
            "Estimasi Model Area (Open-Meteo)",
            json.dumps(jayapura_besok_best),
            None,
            json.dumps([]),
            updated_at_utc,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO gold_daily_decisions (
            city_slug, activity, horizon_mode, target_date_local,
            decision_status, data_source_type, fallback_active,
            badge_text, best_windows_json, least_risk_window_json,
            avoid_windows_json, pipeline_updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        decisions,
    )

    hourly = [
        ("bandung", "olahraga_lari", "2026-12-16T09:00:00Z", "16:00", "2026-12-16", 1, 88, 0, None, "sensor_fisik", 26.6, 25.5, 56, 14.8, 10, 0.0, 2.0, 12.0, "Suhu mulai teduh & polusi sore menurun.", updated_at_utc),
        ("bandung", "olahraga_lari", "2026-12-16T10:00:00Z", "17:00", "2026-12-16", 1, 84, 0, None, "sensor_fisik", 26.2, 25.0, 60, 15.6, 10, 0.0, 1.5, 11.8, "Suhu mulai teduh & polusi sore menurun.", updated_at_utc),
    ]
    conn.executemany(
        """
        INSERT INTO gold_hourly_scores (
            city_slug, activity, hour_slot_utc, hour_local_label,
            local_date, is_active_window, comfort_score, is_safety_capped,
            safety_cap_reason, data_source_type, apparent_temp_c, temp_c,
            us_aqi, pm25_ugm3, rain_prob_pct, precip_mm, uv_index, wind_kmh,
            hour_reason_text, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        hourly,
    )
    conn.commit()
    conn.close()


@pytest.mark.asyncio
async def test_cities_and_activity_differentiation(tmp_path: Path) -> None:
    db_file = tmp_path / "serving.sqlite3"
    repo = SqliteServingRepository(db_file)
    await repo.connect()
    _seed_test_database(db_file)

    fixed_now = datetime(2026, 12, 16, 8, 22, 0, tzinfo=timezone.utc)  # 15:22 WIB, 17:22 WIT
    settings = Settings(
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JAMSEJUK_CACHE_TOKEN="secret_test_token_1234567890123456",
        JAMSEJUK_FEEDBACK_RATE_LIMIT_PER_MIN=3,
    )
    app = create_app(settings=settings, repo_override=repo, clock_fn=lambda: fixed_now)

    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # 1. GET /api/v1/cities
            res_cities = await client.get("/api/v1/cities")
            assert res_cities.status_code == 200
            assert "s-maxage=1800" in res_cities.headers["cache-control"]
            data_cities = res_cities.json()
            assert data_cities["default_city_slug"] == "jakarta"
            assert len(data_cities["cities"]) == 4

            # 2. AC-02: Differentiation between olahraga_lari and komuter_motor
            res_lari = await client.get(
                "/api/v1/cities/bandung/recommendations?activity=olahraga_lari"
            )
            res_motor = await client.get(
                "/api/v1/cities/bandung/recommendations?activity=komuter_motor"
            )
            assert res_lari.status_code == 200
            assert res_motor.status_code == 200
            lari_json = res_lari.json()
            motor_json = res_motor.json()
            assert lari_json["best_windows"][0]["comfort_score"] == 86
            assert motor_json["best_windows"][0]["comfort_score"] == 91
            assert lari_json["freshness"]["status"] == "fresh"
            assert lari_json["freshness"]["updated_time_short"] == "15:04 WIB"
            assert len(lari_json["hourly_strip"]) == 2


@pytest.mark.asyncio
async def test_edge_cases_no_ideal_timezone_night_and_staleness(tmp_path: Path) -> None:
    db_file = tmp_path / "serving_ec.sqlite3"
    repo = SqliteServingRepository(db_file)
    await repo.connect()
    _seed_test_database(db_file, updated_at_utc="2026-12-16T08:04:00Z")

    # At 12:30 UTC:
    # - Bandung (WIB, UTC+7) is 19:30 -> hari_ini (age = 266 min -> stale_warning!)
    # - Jayapura (WIT, UTC+9) is 21:30 -> besok ("Rekomendasi Besok"!)
    now_holder = [datetime(2026, 12, 16, 12, 30, 0, tzinfo=timezone.utc)]
    settings = Settings(DATABASE_URL=f"sqlite:///{db_file.as_posix()}")
    app = create_app(
        settings=settings, repo_override=repo, clock_fn=lambda: now_holder[0]
    )

    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # EC-01 & EC-02: Bad day all day + model fallback on Denpasar (WITA)
            res_bad = await client.get("/api/v1/cities/denpasar/recommendations")
            assert res_bad.status_code == 200
            bad_json = res_bad.json()
            assert bad_json["decision_status"] == "no_ideal_window"
            assert bad_json["best_windows"] == []
            assert bad_json["least_risk_window"] is not None
            assert bad_json["least_risk_window"]["comfort_score"] == 35
            assert bad_json["data_source"]["type"] == "estimasi_model"
            assert bad_json["data_source"]["fallback_active"] is True
            assert bad_json["freshness"]["status"] == "stale_warning"
            assert bad_json["freshness"]["updated_time_short"] == "16:04 WITA"

            # Share-meta on no_ideal_window
            res_share_bad = await client.get("/api/v1/cities/denpasar/share-meta")
            assert res_share_bad.status_code == 200
            share_bad = res_share_bad.json()
            assert "Belum ada jam ideal" in share_bad["share_card"]["whatsapp_text"]
            assert share_bad["seo"]["canonical_path"] == "/kota/denpasar"

            # EC-04 & EC-05: Jayapura WIT >= 21:00 shifts automatically to 'besok'
            res_wit = await client.get("/api/v1/cities/jayapura/recommendations")
            assert res_wit.status_code == 200
            wit_json = res_wit.json()
            assert wit_json["horizon"]["mode"] == "besok"
            assert wit_json["horizon"]["label"] == "Rekomendasi Besok"
            assert wit_json["city"]["tz_label"] == "WIT"

            # EC-03: Advance clock > 6 hours (15:00 UTC -> age = 416 min -> stale_critical)
            now_holder[0] = datetime(2026, 12, 16, 15, 0, 0, tzinfo=timezone.utc)
            res_crit = await client.get("/api/v1/cities/bandung/recommendations")
            assert res_crit.status_code == 200
            assert res_crit.json()["freshness"]["status"] == "stale_critical"


@pytest.mark.asyncio
async def test_feedback_idempotency_rate_limit_and_cache_warm(tmp_path: Path) -> None:
    db_file = tmp_path / "serving_fb.sqlite3"
    repo = SqliteServingRepository(db_file)
    await repo.connect()
    _seed_test_database(db_file)

    settings = Settings(
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JAMSEJUK_CACHE_TOKEN="secret_test_token_1234567890123456",
        JAMSEJUK_FEEDBACK_RATE_LIMIT_PER_MIN=3,
    )
    app = create_app(settings=settings, repo_override=repo)

    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            fb_payload = {
                "city_slug": "bandung",
                "activity": "olahraga_lari",
                "hour_slot_utc": "2026-12-16T09:00:00Z",
                "is_comfortable": True,
                "displayed_score": 86,
                "data_source_type": "sensor_fisik",
                "anon_client_id": "b7e2c1a0-94f1-4c3d-8a21-55f901e2d3c4",
            }
            # 1st click -> 201 Created
            r1 = await client.post("/api/v1/feedback", json=fb_payload)
            assert r1.status_code == 201
            assert r1.json()["recorded"] is True
            assert r1.json()["duplicate_ignored"] is False

            # 2nd identical click -> 200 OK idempotent duplicate ignored
            r2 = await client.post("/api/v1/feedback", json=fb_payload)
            assert r2.status_code == 200
            assert r2.json()["recorded"] is False
            assert r2.json()["duplicate_ignored"] is True

            # 3rd request -> unknown city 404
            bad_city = {**fb_payload, "city_slug": "atlantis"}
            r3 = await client.post("/api/v1/feedback", json=bad_city)
            assert r3.status_code == 404
            assert r3.json()["error"]["code"] == "CITY_NOT_FOUND"

            # 4th request within 1 minute from same IP -> 429 rate limited
            r4 = await client.post("/api/v1/feedback", json=fb_payload)
            assert r4.status_code == 429
            assert r4.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

            # Cache warm: unauthorized vs authorized
            r_unauth = await client.post("/api/v1/internal/cache/warm")
            assert r_unauth.status_code == 401

            r_warm = await client.post(
                "/api/v1/internal/cache/warm",
                headers={"X-JamSejuk-Token": "secret_test_token_1234567890123456"},
            )
            assert r_warm.status_code == 200
            assert r_warm.json()["status"] == "warmed"

            # Health check
            r_health = await client.get("/api/v1/health")
            assert r_health.status_code == 200
            assert r_health.json()["db_connected"] is True
