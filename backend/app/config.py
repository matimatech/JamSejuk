from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_SQLITE_PATH = (
    Path(__file__).resolve().parents[2]
    / "pipeline"
    / "data"
    / "jamsejuk_serving_local.sqlite3"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jamsejuk_env: str = Field(default="development", alias="JAMSEJUK_ENV")
    database_url: str = Field(
        default=f"sqlite:///{_DEFAULT_SQLITE_PATH.as_posix()}",
        alias="DATABASE_URL",
    )
    local_sqlite_fallback_path: str = Field(
        default=str(_DEFAULT_SQLITE_PATH),
        alias="JAMSEJUK_LOCAL_SQLITE_PATH",
    )
    jamsejuk_cache_token: str = Field(
        default="jamsejuk_dev_cache_token_local_only_32c",
        alias="JAMSEJUK_CACHE_TOKEN",
    )
    jamsejuk_cache_ttl_seconds: int = Field(
        default=600,
        alias="JAMSEJUK_CACHE_TTL_SECONDS",
    )
    jamsejuk_cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="JAMSEJUK_CORS_ORIGINS",
    )
    public_site_url: str = Field(
        default="https://jamsejuk.id",
        alias="NEXT_PUBLIC_SITE_URL",
    )
    feedback_rate_limit_per_min: int = Field(
        default=10,
        alias="JAMSEJUK_FEEDBACK_RATE_LIMIT_PER_MIN",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.jamsejuk_cors_origins.split(",")
            if origin.strip()
        ]


def get_settings() -> Settings:
    return Settings()
