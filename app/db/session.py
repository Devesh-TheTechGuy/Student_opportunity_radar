"""Synchronous SQLAlchemy engine/session construction.

Importing this module does not connect to the database or create tables.
Alembic migrations are the only schema authority for the application.
"""

from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _: Any) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        # Wait for short concurrent writers instead of failing immediately.
        cursor.execute("PRAGMA busy_timeout=30000")
    finally:
        cursor.close()


def create_engine_from_url(database_url: str, **engine_options: Any) -> Engine:
    """Create an engine and enforce foreign keys on every SQLite connection."""
    options: dict[str, Any] = {"pool_pre_ping": True, **engine_options}
    if database_url.startswith("sqlite"):
        options.setdefault("connect_args", {})["check_same_thread"] = False
    engine = create_engine(database_url, **options)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


engine = create_engine_from_url(get_settings().database_url)
SessionLocal = sessionmaker(
    bind=engine, class_=Session, autoflush=False, expire_on_commit=False
)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a caller-owned synchronous session.

    Request handlers/services control commits. The dependency always closes
    the session, which rolls back any uncommitted transaction on failure.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
