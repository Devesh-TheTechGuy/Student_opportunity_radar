"""Shared fixtures that isolate settings and ambient environment state."""

import os
from collections.abc import Iterator

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.base import Base
from app.db.session import create_engine_from_url
from app.models.enums import CollectionMethod, TrustTier
from app.models.source import Source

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


@pytest.fixture
def database_url(tmp_path) -> str:
    """A unique file-backed SQLite database; never the development database."""
    return f"sqlite+pysqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    engine = create_engine_from_url(database_url)
    # Test fixture shortcut only. Application schema is managed by Alembic.
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def source(session: Session) -> Source:
    source = Source(
        key="official-example",
        name="Official Example",
        homepage_url="https://example.edu/opportunities",
        collection_method=CollectionMethod.RSS,
        trust_tier=TrustTier.OFFICIAL,
    )
    session.add(source)
    session.flush()
    return source
