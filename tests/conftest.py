"""Shared fixtures that isolate settings and ambient environment state."""

import os
from collections.abc import Iterator

import pytest

from app.config import get_settings

_SETTINGS_ENV_KEYS = (
    "APP_ENV",
    "APP_SECRET_KEY",
    "DATABASE_URL",
    "DEFAULT_TIMEZONE",
    "LOG_LEVEL",
    "FIRECRAWL_API_KEY",
    "OPTIONAL_LLM_API_KEY",
)


@pytest.fixture(autouse=True)
def isolate_settings_environment() -> Iterator[None]:
    """Give each test clean settings and restore the real environment.

    This prevents a developer's shell environment, or a test that enables
    production mode, from leaking into unrelated tests. Tests may freely use
    monkeypatch and get_settings(); both are reset after each test.
    """
    saved = {key: os.environ.get(key) for key in _SETTINGS_ENV_KEYS}
    for key in _SETTINGS_ENV_KEYS:
        os.environ.pop(key, None)
    get_settings.cache_clear()
    yield
    for key, value in saved.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    get_settings.cache_clear()
