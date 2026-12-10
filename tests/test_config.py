"""Tests for typed settings loading."""

import pytest
from pydantic import ValidationError

from app.config import DEFAULT_SECRET_KEY, Settings, get_settings


def test_defaults_ignore_env_file() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.default_timezone == "Asia/Kolkata"
    assert settings.database_url.startswith("sqlite:///")
    assert settings.log_level == "INFO"
    assert settings.is_production is False
    assert settings.firecrawl_api_key is None
    assert settings.optional_llm_api_key is None


def test_environment_variables_override_defaults(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_SECRET_KEY", "test-only-non-default-secret")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test_override.db")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.app_env == "production"
        assert settings.log_level == "DEBUG"
        assert settings.database_url == "sqlite:///./test_override.db"
        assert settings.is_production is True
    finally:
        get_settings.cache_clear()


def test_settings_are_cached() -> None:
    get_settings.cache_clear()
    try:
        assert get_settings() is get_settings()
    finally:
        get_settings.cache_clear()


def test_production_rejects_default_secret_key() -> None:
    with pytest.raises(ValidationError, match="APP_SECRET_KEY"):
        Settings(_env_file=None, app_env="production")


def test_production_rejects_explicit_default_and_empty_secret() -> None:
    with pytest.raises(ValidationError, match="APP_SECRET_KEY"):
        Settings(
            _env_file=None, app_env="production",
            app_secret_key=DEFAULT_SECRET_KEY,
        )
    with pytest.raises(ValidationError, match="APP_SECRET_KEY"):
        Settings(_env_file=None, app_env="production", app_secret_key="   ")


def test_production_accepts_non_default_secret_key() -> None:
    settings = Settings(
        _env_file=None, app_env="production",
        app_secret_key="test-only-non-default-secret",
    )
    assert settings.is_production is True


def test_development_allows_placeholder_secret_key() -> None:
    settings = Settings(_env_file=None, app_env="development")
    assert settings.app_secret_key == DEFAULT_SECRET_KEY
