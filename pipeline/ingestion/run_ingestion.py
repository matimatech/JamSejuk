from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import dlt
import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.config import BRONZE_DIR, DATA_DIR, PipelineConfig, load_cities_v1
from ingestion.feedback_puller import (
    build_bronze_dlt_pipeline,
    ensure_empty_feedback_parquet,
    pull_incremental_feedback,
)
from ingestion.openaq_client import fetch_openaq_all_cities
from ingestion.openmeteo_client import fetch_openmeteo_all_cities

logger = logging.getLogger("jamsejuk.ingestion.runner")

OPENAQ_ARROW_SCHEMA = pa.schema(
    [
        pa.field("city_slug", pa.string()),
        pa.field("location_id", pa.int64()),
        pa.field("sensor_id", pa.int64()),
        pa.field("station_name", pa.string()),
        pa.field("provider_name", pa.string()),
        pa.field("station_lat", pa.float64()),
        pa.field("station_lon", pa.float64()),
        pa.field("distance_m", pa.float64()),
        pa.field("hour_slot_utc", pa.timestamp("us", tz="UTC")),
        pa.field("measured_at_utc", pa.timestamp("us", tz="UTC")),
        pa.field("raw_pm25_ugm3", pa.float64()),
        pa.field("ingested_at_utc", pa.timestamp("us", tz="UTC")),
    ]
)


def ensure_empty_openaq_parquet(bronze_dir: Path = BRONZE_DIR) -> Path:
    openaq_root = bronze_dir / "openaq_sensors"
    existing = list(openaq_root.rglob("*.parquet")) if openaq_root.exists() else []
    if existing:
        return existing[0]

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    target = openaq_root / f"ingest_date={today_str}" / "empty_openaq_schema.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    empty_tbl = pa.Table.from_pylist([], schema=OPENAQ_ARROW_SCHEMA)
    pq.write_table(empty_tbl, target, compression="zstd")
    return target


def run_hourly_ingestion(
    with_feedback: bool = False,
    cfg: PipelineConfig | None = None,
    data_dir: Path = DATA_DIR,
) -> dict[str, Any]:
    config = cfg or PipelineConfig.from_env()
    bronze_dir = data_dir / "bronze"
    bronze_dir.mkdir(parents=True, exist_ok=True)

    ingested_at_utc = datetime.now(timezone.utc)
    cities = load_cities_v1()

    logger.info(
        "LEVEL=INFO event=ingestion_started cities=%d openaq_key_present=%s",
        len(cities),
        bool(config.openaq_api_key),
    )

    weather_rows, air_rows = fetch_openmeteo_all_cities(
        cities=cities,
        ingested_at_utc=ingested_at_utc,
    )
    openaq_rows, openaq_status = fetch_openaq_all_cities(
        cities=cities,
        api_key=config.openaq_api_key,
        ingested_at_utc=ingested_at_utc,
    )

    pipeline = build_bronze_dlt_pipeline("jamsejuk_hourly_bronze", data_dir)

    @dlt.resource(
        name="openmeteo_weather",
        write_disposition="replace",
        primary_key=["city_slug", "hour_slot_utc"],
    )
    def weather_resource(items: list[dict[str, Any]]):
        yield items

    @dlt.resource(
        name="openmeteo_air",
        write_disposition="replace",
        primary_key=["city_slug", "hour_slot_utc"],
    )
    def air_resource(items: list[dict[str, Any]]):
        yield items

    resources_to_load = [
        weather_resource(weather_rows),
        air_resource(air_rows),
    ]

    if openaq_rows:
        @dlt.resource(
            name="openaq_sensors",
            write_disposition="append",
            primary_key=["city_slug", "location_id", "sensor_id", "hour_slot_utc"],
        )
        def openaq_resource(items: list[dict[str, Any]]):
            yield items

        resources_to_load.append(openaq_resource(openaq_rows))

    load_info = pipeline.run(resources_to_load, loader_file_format="parquet")
    load_info.raise_on_failed_jobs()

    if not openaq_rows:
        ensure_empty_openaq_parquet(bronze_dir)

    feedback_count = 0
    if with_feedback:
        feedback_count = pull_incremental_feedback(cfg=config, data_dir=data_dir)
    else:
        ensure_empty_feedback_parquet(bronze_dir)

    summary = {
        "cities_count": len(cities),
        "weather_rows": len(weather_rows),
        "air_rows": len(air_rows),
        "openaq_rows": len(openaq_rows),
        "openaq_status": openaq_status,
        "feedback_rows": feedback_count,
        "ingested_at_utc": ingested_at_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    logger.info("LEVEL=INFO event=ingestion_completed summary=%s", summary)
    return summary


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(message)s",
    )
    parser = argparse.ArgumentParser(description="JamSejuk Hourly dlt Bronze Ingestion")
    parser.add_argument(
        "--with-feedback",
        action="store_true",
        help="Tarik juga umpan balik baru dari app_user_feedback berbasis watermark.",
    )
    args = parser.parse_args()
    run_hourly_ingestion(with_feedback=args.with_feedback)


if __name__ == "__main__":
    main()
