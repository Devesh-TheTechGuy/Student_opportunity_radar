"""Typed application settings loaded from environment variables.

Values are read from environment variables (case-insensitive) and, for local
development, from a ``.env`` file in the project root. ``.env`` is
git-ignored; ``.env.example`` documents the available keys with placeholders
only. Never commit real secrets.
"""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET_KEY = "replace-me-before-deployment"


class Settings(BaseSettings):
    """Application configuration.

    Defaults are safe for local development with SQLite. Production
    deployments must override at least ``APP_ENV``, ``APP_SECRET_KEY`` and
    ``DATABASE_URL`` through the environment.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_secret_key: str = DEFAULT_SECRET_KEY
    database_url: str = "sqlite:///./student_opportunity_radar.db"
    default_timezone: str = "Asia/Kolkata"
    log_level: str = "INFO"

    # Optional integrations. Disabled unless deliberately configured.
    firecrawl_api_key: str | None = None
    optional_llm_api_key: str | None = None

    @model_validator(mode="after")
    def reject_default_secret_in_production(self) -> "Settings":
        """Fail fast rather than run production with a public placeholder."""
        if self.is_production and (
            not self.app_secret_key.strip()
            or self.app_secret_key == DEFAULT_SECRET_KEY
        ):
            raise ValueError(
                "APP_SECRET_KEY must be set to a non-default, non-empty "
                "value when APP_ENV=production"
            )
        return self

    @property
    def is_production(self) -> bool:
        """True when running with ``APP_ENV=production``."""
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (one per process).

    Tests that change environment variables must call
    ``get_settings.cache_clear()`` before and after.
    """
    return Settings()
