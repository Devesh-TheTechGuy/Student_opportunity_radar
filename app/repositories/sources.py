"""Read queries for registered sources."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.source import Source


def get_source_by_key(session: Session, key: str) -> Source | None:
    return session.scalar(select(Source).where(Source.key == key))


def list_enabled_sources(session: Session) -> list[Source]:
    """Return enabled sources in stable key order for deterministic jobs."""
    return list(
        session.scalars(
            select(Source).where(Source.is_enabled.is_(True)).order_by(Source.key)
        )
    )
