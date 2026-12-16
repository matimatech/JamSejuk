from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import dlt
import fsspec.implementations.local as fsspec_local
import psycopg
import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.config import (
    BRONZE_DIR,
    DATA_DIR,
    PipelineConfig,
    resolve_sqlite_url_to_path,
)
from ingestion.schemas import BronzeUserFeedbackRecord, normalize_utc_timestamp

logger = logging.getLogger("jamsejuk.ingestion.feedback")

DEFAULT_WATERMARK_ISO = "1970-01-01T00:00:00Z"

FEEDBACK_ARROW_SCHEMA = pa.schema(
    [
        pa.field("feedback_id", pa.string()),
        pa.field("city_slug", pa.string()),
        pa.field("activity", pa.string()),
        pa.field("hour_slot_utc", pa.timestamp("us", tz="UTC")),
        pa.field("is_comfortable", pa.bool_()),
        pa.field("displayed_score", pa.int32()),
        pa.field("data_source_type", pa.string()),
        pa.field("anon_client_id", pa.string()),
        pa.field("created_at_utc", pa.timestamp("us", tz="UTC")),
    ]
)


def patch_fsspec_local_makedirs_idempotent() -> None:
    """Ensure fsspec>=2026 LocalFileSystem.makedirs defaults exist_ok=True for dlt create_dataset()."""
    orig_makedirs = fsspec_local.LocalFileSystem.makedirs
    if getattr(orig_makedirs, "_jamsejuk_patched", False):
        return

    def _safe_makedirs(self: Any, path: str, exist_ok: bool = True) -> None:
        return orig_makedirs(self, path, exist_ok=True)

    _safe_makedirs._jamsejuk_patched = True  # type: ignore[attr-defined]
    fsspec_local.LocalFileSystem.makedirs = _safe_makedirs  # type: ignore[method-assign]


def build_bronze_dlt_pipeline(pipeline_name: str, data_dir: Path) -> dlt.Pipeline:
    patch_fsspec_local_makedirs_idempotent()
    data_dir.mkdir(parents=True, exist_ok=True)
    state_dir = data_dir / ".dlt_state"
    state_dir.mkdir(parents=True, exist_ok=True)
    dest = dlt.destinations.filesystem(
        bucket_url=data_dir.as_uri(),
        layout="{table_name}/ingest_date={YYYY}-{MM}-{DD}/{load_id}.{file_id}.{ext}",
    )
    return dlt.pipeline(
        pipeline_name=pipeline_name,
        pipelines_dir=str(state_dir),
        destination=dest,
        dataset_name="bronze",
    )


def _watermark_path(bronze_dir: Path = BRONZE_DIR) -> Path:
    return bronze_dir / "user_feedback" / "_watermark.json"


def read_feedback_watermark(bronze_dir: Path = BRONZE_DIR) -> datetime:
    wm_file = _watermark_path(bronze_dir)
    if not wm_file.is_file():
        return normalize_utc_timestamp(DEFAULT_WATERMARK_ISO)
    try:
        payload = json.loads(wm_file.read_text(encoding="utf-8"))
        return normalize_utc_timestamp(payload.get("last_created_at_utc", DEFAULT_WATERMARK_ISO))
    except Exception:
        return normalize_utc_timestamp(DEFAULT_WATERMARK_ISO)


def write_feedback_watermark(last_dt: datetime, bronze_dir: Path = BRONZE_DIR) -> None:
    wm_file = _watermark_path(bronze_dir)
    wm_file.parent.mkdir(parents=True, exist_ok=True)
    iso_str = last_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    wm_file.write_text(
        json.dumps({"last_created_at_utc": iso_str}, indent=2) + "\n",
        encoding="utf-8",
    )


def ensure_empty_feedback_parquet(bronze_dir: Path = BRONZE_DIR) -> Path:
    fb_root = bronze_dir / "user_feedback"
    existing = list(fb_root.rglob("*.parquet")) if fb_root.exists() else []
    if existing:
        return existing[0]

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    target = fb_root / f"ingest_date={today_str}" / "empty_feedback_schema.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    empty_tbl = pa.Table.from_pylist([], schema=FEEDBACK_ARROW_SCHEMA)
    pq.write_table(empty_tbl, target, compression="zstd")
    return target


def _fetch_from_sqlite(sqlite_path: Path, watermark_dt: datetime) -> list[dict[str, Any]]:
    if not sqlite_path.is_file():
        return []
    wm_iso = watermark_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(str(sqlite_path), timeout=10.0) as conn:
        conn.row_factory = sqlite3.Row
        table_check = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='app_user_feedback'"
        ).fetchone()
        if table_check is None:
            return []
        rows = conn.execute(
            """
            SELECT feedback_id, city_slug, activity, hour_slot_utc,
                   is_comfortable, displayed_score, data_source_type,
                   anon_client_id, created_at_utc
            FROM app_user_feedback
            WHERE created_at_utc > ?
            ORDER BY created_at_utc ASC
            """,
            (wm_iso,),
        ).fetchall()
        return [
            BronzeUserFeedbackRecord(
                feedback_id=str(r["feedback_id"]),
                city_slug=str(r["city_slug"]),
                activity=str(r["activity"]),
                hour_slot_utc=r["hour_slot_utc"],
                is_comfortable=bool(r["is_comfortable"]),
                displayed_score=int(r["displayed_score"]),
                data_source_type=str(r["data_source_type"]),
                anon_client_id=str(r["anon_client_id"]),
                created_at_utc=r["created_at_utc"],
            ).model_dump()
            for r in rows
        ]


def _fetch_from_postgres(database_url: str, watermark_dt: datetime) -> list[dict[str, Any]]:
    with psycopg.connect(database_url, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT feedback_id, city_slug, activity, hour_slot_utc,
                       is_comfortable, displayed_score, data_source_type,
                       anon_client_id, created_at_utc
                FROM app_user_feedback
                WHERE created_at_utc > %(last_watermark_utc)s
                ORDER BY created_at_utc ASC
                """,
                {"last_watermark_utc": watermark_dt},
            )
            cols = [desc.name for desc in (cur.description or [])]
            records: list[dict[str, Any]] = []
            for row in cur.fetchall():
                mapped = dict(zip(cols, row))
                records.append(BronzeUserFeedbackRecord(**mapped).model_dump())
            return records


def pull_incremental_feedback(
    cfg: PipelineConfig | None = None,
    data_dir: Path = DATA_DIR,
) -> int:
    config = cfg or PipelineConfig.from_env()
    bronze_dir = data_dir / "bronze"
    watermark_dt = read_feedback_watermark(bronze_dir)

    rows: list[dict[str, Any]] = []
    db_url = config.database_url.strip()

    if db_url.startswith(("postgresql://", "postgres://")):
        try:
            rows = _fetch_from_postgres(db_url, watermark_dt)
        except Exception as exc:
            if config.jamsejuk_env.lower() != "production":
                logger.warning(
                    "LEVEL=WARNING event=feedback_pg_unreachable_fallback err=%s sqlite=%s",
                    exc,
                    config.local_sqlite_path,
                )
                rows = _fetch_from_sqlite(config.local_sqlite_path, watermark_dt)
            else:
                raise
    elif db_url.startswith("sqlite:///"):
        sqlite_path = resolve_sqlite_url_to_path(db_url, config.local_sqlite_path)
        rows = _fetch_from_sqlite(sqlite_path, watermark_dt)

    if not rows:
        ensure_empty_feedback_parquet(bronze_dir)
        logger.info("LEVEL=INFO event=feedback_pull_noop new_rows=0")
        return 0

    @dlt.resource(
        name="user_feedback",
        write_disposition="append",
        primary_key="feedback_id",
    )
    def feedback_resource(items: list[dict[str, Any]]):
        yield items

    pipe = build_bronze_dlt_pipeline("js_fb", data_dir)
    load_info = pipe.run(feedback_resource(rows), loader_file_format="parquet")
    load_info.raise_on_failed_jobs()

    max_created = max(r["created_at_utc"] for r in rows)
    write_feedback_watermark(max_created, bronze_dir)
    logger.info("LEVEL=INFO event=feedback_pull_completed new_rows=%d", len(rows))
    return len(rows)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(message)s",
    )
    pull_incremental_feedback()
