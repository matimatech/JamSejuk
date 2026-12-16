from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from pathlib import Path

from ingestion.schemas import CityReference

PIPELINE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PIPELINE_DIR.parent
DATA_DIR = PIPELINE_DIR / "data"
BRONZE_DIR = DATA_DIR / "bronze"
SEEDS_DIR = PIPELINE_DIR / "dbt" / "seeds"
CITIES_SEED_PATH = SEEDS_DIR / "cities_v1.csv"

DEFAULT_DUCKDB_PATH = DATA_DIR / "jamsejuk_warehouse.duckdb"
DEFAULT_SQLITE_PATH = DATA_DIR / "jamsejuk_serving_local.sqlite3"

USER_AGENT = "JamSejuk-DataPipeline/1.0 (Educational Non-Commercial)"
CONNECT_TIMEOUT_SEC = 5.0
READ_TIMEOUT_SEC = 15.0
MAX_RETRIES = 3
BASE_BACKOFF_SEC = 2.0

OPENMETEO_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
OPENMETEO_AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
OPENAQ_BASE_URL = "https://api.openaq.org/v3"
OPENAQ_PM25_PARAMETER_ID = 2
OPENAQ_RADIUS_METERS = 25000
OPENAQ_MIN_REMAINING_QUOTA = 5


def load_dotenv_defaults() -> dict[str, str]:
    """Read key=value pairs from repo/.env or pipeline/.env without overriding OS env."""
    loaded: dict[str, str] = {}
    for candidate in (REPO_ROOT / ".env", PIPELINE_DIR / ".env"):
        if not candidate.is_file():
            continue
        for raw_line in candidate.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in loaded:
                loaded[key] = val
    return loaded


def get_env_setting(name: str, default: str = "") -> str:
    if name in os.environ:
        return os.environ[name]
    dotenv_map = load_dotenv_defaults()
    return dotenv_map.get(name, default)


def resolve_repo_or_pipeline_path(raw_path: str, default_path: Path) -> Path:
    cleaned = raw_path.strip()
    if not cleaned:
        return default_path
    p = Path(cleaned)
    if p.is_absolute():
        return p
    norm = cleaned.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if norm.startswith("../pipeline/"):
        return (REPO_ROOT / norm[3:]).resolve()
    if norm.startswith("pipeline/"):
        return (REPO_ROOT / norm).resolve()
    cwd_candidate = (Path.cwd() / p).resolve()
    if cwd_candidate.parent.exists():
        return cwd_candidate
    return (PIPELINE_DIR / p).resolve()


@dataclass(frozen=True)
class PipelineConfig:
    openaq_api_key: str
    duckdb_path: Path
    database_url: str
    local_sqlite_path: Path
    jamsejuk_env: str
    fastapi_internal_base_url: str
    jamsejuk_cache_token: str

    @classmethod
    def from_env(cls) -> "PipelineConfig":
        raw_duckdb = get_env_setting("DUCKDB_PATH", "")
        duckdb_path = resolve_repo_or_pipeline_path(raw_duckdb, DEFAULT_DUCKDB_PATH)

        raw_sqlite = get_env_setting("JAMSEJUK_LOCAL_SQLITE_PATH", "")
        local_sqlite_path = resolve_repo_or_pipeline_path(raw_sqlite, DEFAULT_SQLITE_PATH)

        default_db_url = f"sqlite:///{local_sqlite_path.as_posix()}"
        raw_db_url = get_env_setting("DATABASE_URL", "").strip()
        database_url = raw_db_url if raw_db_url else default_db_url

        return cls(
            openaq_api_key=get_env_setting("OPENAQ_API_KEY", "").strip(),
            duckdb_path=duckdb_path,
            database_url=database_url,
            local_sqlite_path=local_sqlite_path,
            jamsejuk_env=get_env_setting("JAMSEJUK_ENV", "development").strip() or "development",
            fastapi_internal_base_url=get_env_setting(
                "FASTAPI_INTERNAL_BASE_URL", "http://localhost:8000"
            ).strip(),
            jamsejuk_cache_token=get_env_setting(
                "JAMSEJUK_CACHE_TOKEN", "jamsejuk_dev_cache_token_local_only_32c"
            ).strip(),
        )


def resolve_sqlite_url_to_path(database_url: str, fallback_path: Path) -> Path:
    url = database_url.strip()
    if not url.startswith("sqlite:///"):
        return fallback_path
    raw_target = url[len("sqlite:///") :]
    return resolve_repo_or_pipeline_path(raw_target, fallback_path)


def load_cities_v1(seed_path: Path = CITIES_SEED_PATH) -> list[CityReference]:
    if not seed_path.is_file():
        raise FileNotFoundError(f"Seed cities_v1.csv tidak ditemukan di {seed_path}")
    cities: list[CityReference] = []
    with seed_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            cities.append(
                CityReference(
                    city_slug=row["city_slug"].strip(),
                    city_name=row["city_name"].strip(),
                    province=row["province"].strip(),
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                    timezone=row["timezone"].strip(),
                    tz_label=row["tz_label"].strip(),
                    search_radius_km=float(row["search_radius_km"]),
                    display_order=int(row["display_order"]),
                )
            )
    cities.sort(key=lambda c: c.display_order)
    return cities
