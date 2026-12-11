from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    CollectionMethod, Opportunity, OpportunitySource, OpportunityStatus,
    RelationshipType, Source, SourceRun, SourceRunStatus, StatusConfidence,
    TrustTier,
)
from app.repositories.opportunities import upsert_opportunity
from app.repositories.source_runs import create_source_run, finish_source_run


T1 = datetime(2026, 1, 1, 12)
T2 = T1 + timedelta(hours=1)
T3 = T1 + timedelta(hours=2)


def make_source(session: Session, key: str, tier: TrustTier) -> Source:
    source = Source(
        key=key, name=key, homepage_url="https://example.edu",
        collection_method=CollectionMethod.MANUAL, trust_tier=tier,
    )
    session.add(source)
    session.flush()
    return source


def observe(
    session: Session, source: Source, when: datetime, title: str, **fields
) -> Opportunity:
    opportunity, _ = upsert_opportunity(
        session, canonical_url="https://example.edu/programme",
        source=source, source_url="https://example.edu/programme",
        title=title, observed_at=when, **fields,
    )
    return opportunity


@pytest.mark.parametrize("tier", [TrustTier.AGGREGATOR, TrustTier.COMMUNITY])
def test_official_verification_survives_newer_lower_tiers(session, source, tier):
    official = observe(
        session, source, T1, "Official", relationship_type="official_verification",
        status=OpportunityStatus.CLOSED, status_confidence=StatusConfidence.HIGH,
        verified_at=T1,
    )
    lower = make_source(session, f"lower-{tier.value}", tier)
    repeated = observe(
        session, lower, T2, "Rewrite", relationship_type="discovery",
        status=OpportunityStatus.OPEN, status_confidence=StatusConfidence.LOW,
    )
    assert repeated.id == official.id
    assert official.title == "Official"
    assert official.status == OpportunityStatus.CLOSED
    assert official.status_confidence == StatusConfidence.HIGH
    assert official.authoritative_source_id == source.id
    assert official.authoritative_relationship_type == RelationshipType.OFFICIAL_VERIFICATION
    assert official.authoritative_observed_at == T1
    assert official.first_seen_at == T1
    assert official.last_seen_at == T2
    assert official.last_verified_at == T1


@pytest.mark.parametrize("tier", [TrustTier.AGGREGATOR, TrustTier.COMMUNITY])
def test_only_official_sources_can_verify(session, tier):
    lower = make_source(session, f"not-official-{tier.value}", tier)
    with pytest.raises(ValueError, match="official-trust sources"):
        observe(session, lower, T1, "Fake", relationship_type="official_verification")
    assert session.scalar(select(func.count(Opportunity.id))) == 0


def test_higher_authority_wins_even_when_older(session, source):
    observe(session, source, T2, "Provisional", relationship_type="discovery")
    opportunity = observe(
        session, source, T1, "Verified", relationship_type="official_verification",
        status=OpportunityStatus.CLOSED, status_confidence=StatusConfidence.HIGH,
        verified_at=T1,
    )
    assert opportunity.title == "Verified"
    assert opportunity.status == OpportunityStatus.CLOSED
    assert opportunity.first_seen_at == T1
    assert opportunity.last_seen_at == T2
    assert opportunity.authoritative_observed_at == T1


def test_same_authority_ignores_stale_data_and_tracks_seen_bounds(session):
    community = make_source(session, "community-stale", TrustTier.COMMUNITY)
    observe(
        session, community, T2, "Newest", status=OpportunityStatus.OPEN,
        status_confidence=StatusConfidence.MEDIUM,
    )
    opportunity = observe(
        session, community, T1, "Stale", status=OpportunityStatus.CLOSED,
        status_confidence=StatusConfidence.HIGH,
    )
    assert opportunity.title == "Newest"
    assert opportunity.status == OpportunityStatus.OPEN
    assert opportunity.status_confidence == StatusConfidence.MEDIUM
    assert opportunity.first_seen_at == T1
    assert opportunity.last_seen_at == T2


def test_changed_status_without_new_confidence_becomes_low(session):
    community = make_source(session, "community-status", TrustTier.COMMUNITY)
    observe(
        session, community, T1, "Before", status=OpportunityStatus.OPEN,
        status_confidence=StatusConfidence.HIGH,
    )
    opportunity = observe(
        session, community, T2, "After", status=OpportunityStatus.CLOSED,
    )
    assert opportunity.status == OpportunityStatus.CLOSED
    assert opportunity.status_confidence == StatusConfidence.LOW


def test_verification_timestamp_never_moves_backwards(session, source):
    other = make_source(session, "official-two", TrustTier.OFFICIAL)
    observe(
        session, source, T2, "First official",
        relationship_type="official_verification", verified_at=T3,
    )
    opportunity = observe(
        session, other, T3, "New observation, older verification",
        relationship_type="official_verification", verified_at=T1,
    )
    assert opportunity.title == "New observation, older verification"
    assert opportunity.last_verified_at == T3
    observe(session, other, T1, "Old observation", relationship_type="official_verification")
    assert opportunity.last_verified_at == T3


def test_blank_optional_fields_do_not_erase_authoritative_values(session, source):
    observe(
        session, source, T1, "Before", relationship_type="official_verification",
        organization="University", description="Details", eligibility_text="Students",
    )
    opportunity = observe(
        session, source, T2, "After", relationship_type="official_verification",
        organization=" ", description="", eligibility_text=None,
    )
    assert opportunity.title == "After"
    assert opportunity.organization == "University"
    assert opportunity.description == "Details"
    assert opportunity.eligibility_text == "Students"


@pytest.mark.parametrize("title", ["", " ", "\n\t"])
def test_blank_titles_are_rejected(session, source, title):
    with pytest.raises(ValueError, match="title must not be blank"):
        observe(session, source, T1, title)
    assert session.scalar(select(func.count(Opportunity.id))) == 0


@pytest.mark.parametrize("url", ["", "javascript:alert(1)", "https://u:p@example.edu/a", "/relative"])
def test_invalid_source_urls_are_rejected(session, source, url):
    with pytest.raises(ValueError):
        upsert_opportunity(
            session, canonical_url="https://example.edu/valid", source=source,
            source_url=url, title="Valid title", observed_at=T1,
        )
    assert session.scalar(select(func.count(OpportunitySource.id))) == 0


def test_aware_datetimes_are_stored_as_normalized_utc(session, source):
    indian_time = timezone(timedelta(hours=5, minutes=30))
    eastern_time = timezone(timedelta(hours=-5))
    opportunity = observe(
        session, source, datetime(2026, 1, 1, 12, tzinfo=indian_time), "Aware",
        deadline_at=datetime(2026, 2, 1, 9, tzinfo=eastern_time),
        published_at=datetime(2025, 12, 1, 9, tzinfo=eastern_time),
    )
    assert opportunity.first_seen_at == datetime(2026, 1, 1, 6, 30)
    assert opportunity.deadline_at == datetime(2026, 2, 1, 14)
    assert opportunity.published_at == datetime(2025, 12, 1, 14)
    run = create_source_run(
        session, source=source, started_at=datetime(2026, 1, 1, 12, tzinfo=indian_time)
    )
    finish_source_run(
        session, run=run, status=SourceRunStatus.SUCCEEDED,
        finished_at=datetime(2026, 1, 1, 7, tzinfo=timezone.utc),
    )
    assert run.started_at == datetime(2026, 1, 1, 6, 30)
    assert run.finished_at == datetime(2026, 1, 1, 7)


def test_source_run_rejects_invalid_or_repeated_finish(session, source):
    early = create_source_run(session, source=source, started_at=T2)
    with pytest.raises(ValueError, match="cannot precede started_at"):
        finish_source_run(session, run=early, status=SourceRunStatus.FAILED, finished_at=T1)
    assert early.status == SourceRunStatus.RUNNING
    with pytest.raises(ValueError, match="back into RUNNING"):
        finish_source_run(session, run=early, status=SourceRunStatus.RUNNING, finished_at=T3)
    finished = finish_source_run(
        session, run=early, status=SourceRunStatus.SUCCEEDED, finished_at=T3,
    )
    with pytest.raises(ValueError, match="only be finished once"):
        finish_source_run(session, run=finished, status=SourceRunStatus.FAILED, finished_at=T3)
    assert finished.status == SourceRunStatus.SUCCEEDED
    assert finished.finished_at == T3


def test_source_with_provenance_and_runs_cannot_be_deleted(session, source):
    observe(session, source, T1, "Keep history")
    create_source_run(session, source=source, started_at=T1)
    source_id = source.id
    session.commit()
    session.delete(source)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()
    assert session.get(Source, source_id) is not None
    assert session.scalar(select(func.count(OpportunitySource.id))) == 1
    assert session.scalar(select(func.count(SourceRun.id))) == 1


def test_database_rejects_raw_enum_bypass(session):
    with pytest.raises(IntegrityError):
        session.connection().exec_driver_sql("""
            INSERT INTO opportunities (
                canonical_url, title, status, status_confidence, first_seen_at,
                last_seen_at, created_at, updated_at, mode
            ) VALUES (
                'https://example.edu/raw', 'Raw', 'not-a-status', 'low',
                '2026-01-01', '2026-01-01', '2026-01-01', '2026-01-01', 'unknown'
            )
        """)
    session.rollback()
    assert session.scalar(select(func.count(Opportunity.id))) == 0


def test_threaded_upserts_converge_without_duplicate_rows(engine):
    with Session(engine) as setup:
        source = Source(
            key="concurrent", name="Concurrent", homepage_url="https://example.edu",
            collection_method=CollectionMethod.MANUAL, trust_tier=TrustTier.OFFICIAL,
        )
        setup.add(source)
        setup.commit()
        source_id = source.id

    workers = 4
    barrier = Barrier(workers)

    def write(index: int) -> tuple[int, bool]:
        barrier.wait(timeout=10)
        with Session(engine) as worker:
            source = worker.get(Source, source_id)
            opportunity, created = upsert_opportunity(
                worker, canonical_url="https://example.edu/same", source=source,
                source_url="https://example.edu/same", title=f"Writer {index}",
                observed_at=T1,
            )
            worker.commit()
            return opportunity.id, created

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(write, range(workers)))

    assert len({opportunity_id for opportunity_id, _ in results}) == 1
    assert sum(created for _, created in results) == 1
    with Session(engine) as check:
        assert check.scalar(select(func.count(Opportunity.id))) == 1
        assert check.scalar(select(func.count(OpportunitySource.id))) == 1
        opportunity = check.scalar(select(Opportunity))
        assert opportunity.first_seen_at == T1
        assert opportunity.last_seen_at == T1
