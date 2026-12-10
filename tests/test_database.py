"""Schema, constraints, sessions, and transaction isolation tests."""

from datetime import datetime

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db import session as db_session
from app.db.session import create_engine_from_url
from app.models.enums import (
    CollectionMethod, OpportunityStatus, RelationshipType, SourceRunStatus,
    StatusConfidence, TrustTier,
)
from app.models.opportunity import Opportunity
from app.models.opportunity_source import OpportunitySource
from app.models.source import Source
from app.models.source_run import SourceRun


def make_source(key: str = "another-source", **overrides) -> Source:
    values = {
        "key": key, "name": "Another Source",
        "homepage_url": "https://example.org/",
        "collection_method": CollectionMethod.HTML,
        "trust_tier": TrustTier.COMMUNITY,
    }
    values.update(overrides)
    return Source(**values)


def test_schema_creation_and_session_lifecycle(engine) -> None:
    assert set(inspect(engine).get_table_names()) == {
        "sources", "opportunities", "opportunity_sources", "source_runs"
    }
    with Session(engine) as session:
        assert session.scalar(text("SELECT 1")) == 1
        assert session.in_transaction()


def test_get_db_yields_and_closes_session(engine, monkeypatch) -> None:
    monkeypatch.setattr(db_session, "SessionLocal", sessionmaker(bind=engine))
    dependency = db_session.get_db()
    session = next(dependency)
    assert session.scalar(text("SELECT 1")) == 1
    original_close = session.close
    closed = False

    def track_close() -> None:
        nonlocal closed
        closed = True
        original_close()

    monkeypatch.setattr(session, "close", track_close)
    dependency.close()
    assert closed is True


def test_sqlite_foreign_keys_are_enforced(session: Session) -> None:
    assert session.scalar(text("PRAGMA foreign_keys")) == 1
    with pytest.raises(IntegrityError):
        session.execute(text(
            "INSERT INTO source_runs "
            "(source_id, status, started_at, items_seen, items_created, "
            "items_updated, items_skipped) "
            "VALUES (999, 'running', '2026-01-01', 0, 0, 0, 0)"
        ))
    session.rollback()


def test_source_defaults_and_unique_keys(session: Session, source: Source) -> None:
    assert source.is_enabled is True
    assert source.poll_interval_minutes == 360
    assert source.consecutive_failures == 0
    assert source.created_at.tzinfo is None
    session.add(make_source(key=source.key))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_source_check_constraints(session: Session) -> None:
    session.add(make_source(poll_interval_minutes=0))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()
    session.add(make_source(consecutive_failures=-1))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_opportunity_unknown_defaults_and_unique_url(session: Session) -> None:
    opportunity = Opportunity(
        canonical_url="https://example.edu/program/apply", title="Programme"
    )
    session.add(opportunity)
    session.flush()
    assert opportunity.status is OpportunityStatus.UNKNOWN
    assert opportunity.status_confidence is StatusConfidence.LOW
    assert opportunity.deadline_at is None
    assert opportunity.published_at is None
    assert opportunity.first_seen_at.tzinfo is None
    session.add(Opportunity(
        canonical_url=opportunity.canonical_url, title="Duplicate"
    ))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_provenance_unique_pair_and_relationships(
    session: Session, source: Source
) -> None:
    opportunity = Opportunity(
        canonical_url="https://example.edu/research", title="Research"
    )
    link = OpportunitySource(
        opportunity=opportunity, source=source,
        source_url="https://example.edu/research",
        relationship_type=RelationshipType.DISCOVERY,
    )
    session.add(link)
    session.flush()
    assert opportunity.source_links == [link]
    assert source.opportunity_links == [link]
    session.add(OpportunitySource(
        opportunity_id=opportunity.id, source_id=source.id,
        source_url="https://example.edu/duplicate",
        relationship_type=RelationshipType.OFFICIAL_VERIFICATION,
    ))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


@pytest.mark.parametrize(
    "field", ["items_seen", "items_created", "items_updated", "items_skipped"]
)
def test_source_run_counters_cannot_be_negative(
    session: Session, source: Source, field: str
) -> None:
    run = SourceRun(
        source=source, status=SourceRunStatus.FAILED,
        started_at=datetime(2026, 1, 1), **{field: -1},
    )
    session.add(run)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_rollback_does_not_persist_uncommitted_records(engine) -> None:
    with Session(engine) as session:
        session.add(make_source())
        session.flush()
        session.rollback()
    with Session(engine) as session:
        assert session.query(Source).count() == 0


def test_database_url_comes_from_environment(database_url, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    configured_engine = create_engine_from_url(get_settings().database_url)
    try:
        assert get_settings().database_url == database_url
        assert configured_engine.url == make_url(database_url)
        with configured_engine.connect() as connection:
            assert connection.scalar(text("PRAGMA foreign_keys")) == 1
    finally:
        configured_engine.dispose()
