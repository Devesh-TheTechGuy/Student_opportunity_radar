"""Repository upsert, provenance, and source-run behaviour."""

from datetime import datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import (
    CollectionMethod, OpportunityStatus, RelationshipType, SourceRunStatus,
    TrustTier,
)
from app.models.opportunity import Opportunity
from app.models.opportunity_source import OpportunitySource
from app.models.source import Source
from app.repositories.opportunities import (
    get_opportunity_by_canonical_url, upsert_opportunity,
)
from app.repositories.source_runs import create_source_run, finish_source_run
from app.repositories.sources import get_source_by_key, list_enabled_sources


def test_source_queries(session: Session, source: Source) -> None:
    session.add_all([
        Source(
            key="z-disabled", name="Disabled", homepage_url="https://example.net",
            collection_method=CollectionMethod.MANUAL,
            trust_tier=TrustTier.AGGREGATOR, is_enabled=False,
        ),
        Source(
            key="a-enabled", name="Enabled", homepage_url="https://example.com",
            collection_method=CollectionMethod.JSON_API,
            trust_tier=TrustTier.OFFICIAL,
        ),
    ])
    session.flush()
    assert get_source_by_key(session, source.key) is source
    assert get_source_by_key(session, "missing") is None
    assert [item.key for item in list_enabled_sources(session)] == [
        "a-enabled", source.key
    ]


def test_upsert_is_idempotent_and_preserves_optional_values(
    session: Session, source: Source
) -> None:
    url = "https://example.edu/fellowship/apply"
    first_seen = datetime(2026, 1, 1, 8, 0)
    second_seen = datetime(2026, 1, 2, 9, 30)
    deadline = datetime(2026, 3, 31, 18, 29)
    published = datetime(2026, 1, 1, 7, 0)
    original, created = upsert_opportunity(
        session, source=source, canonical_url=url,
        source_url="https://example.edu/fellowship", title="Original title",
        organization="Example University", description="Original description",
        category="fellowship", deadline_at=deadline, published_at=published,
        observed_status=OpportunityStatus.UNKNOWN, observed_at=first_seen,
    )
    assert created is True
    original_id = original.id
    original_first_seen = original.first_seen_at
    repeated, created = upsert_opportunity(
        session, source=source, canonical_url=url,
        source_url="https://example.edu/fellowship/latest",
        title="Updated title", organization=None, description=None,
        category=None, deadline_at=None, published_at=None, status=None,
        observed_status=None, observed_at=second_seen,
    )
    assert created is False
    assert repeated.id == original_id
    assert get_opportunity_by_canonical_url(session, url) is repeated
    assert session.scalar(select(func.count(Opportunity.id))) == 1
    assert session.scalar(select(func.count(OpportunitySource.id))) == 1
    assert repeated.title == "Updated title"
    assert repeated.organization == "Example University"
    assert repeated.description == "Original description"
    assert repeated.category == "fellowship"
    assert repeated.deadline_at == deadline
    assert repeated.published_at == published
    assert repeated.status is OpportunityStatus.UNKNOWN
    assert repeated.first_seen_at == original_first_seen
    assert repeated.last_seen_at == second_seen
    assert repeated.source_links[0].source_url.endswith("/latest")
    assert repeated.source_links[0].last_seen_at == second_seen
    assert repeated.source_links[0].observed_status is OpportunityStatus.UNKNOWN


def test_upsert_adds_independent_official_provenance(
    session: Session, source: Source
) -> None:
    official = Source(
        key="official-verifier", name="Verifier",
        homepage_url="https://official.edu",
        collection_method=CollectionMethod.HTML, trust_tier=TrustTier.OFFICIAL,
    )
    session.add(official)
    session.flush()
    url = "https://official.edu/programme"
    opportunity, _ = upsert_opportunity(
        session, source=source, canonical_url=url, source_url=url, title="Programme"
    )
    verified_at = datetime(2026, 1, 3, 12, 0)
    same, created = upsert_opportunity(
        session, source=official, canonical_url=url, source_url=url,
        title="Programme", relationship_type=RelationshipType.OFFICIAL_VERIFICATION,
        observed_status=OpportunityStatus.OPEN, verified_at=verified_at,
    )
    assert created is False
    assert same is opportunity
    assert len(same.source_links) == 2
    assert {link.relationship_type for link in same.source_links} == {
        RelationshipType.DISCOVERY, RelationshipType.OFFICIAL_VERIFICATION
    }
    assert same.last_verified_at == verified_at



@pytest.mark.parametrize(
    ("initial_type", "incoming_type", "expected_type"),
    [
        (
            RelationshipType.DISCOVERY,
            RelationshipType.DISCOVERY,
            RelationshipType.DISCOVERY,
        ),
        (
            RelationshipType.DISCOVERY,
            RelationshipType.OFFICIAL_VERIFICATION,
            RelationshipType.OFFICIAL_VERIFICATION,
        ),
        (
            RelationshipType.OFFICIAL_VERIFICATION,
            RelationshipType.DISCOVERY,
            RelationshipType.OFFICIAL_VERIFICATION,
        ),
        (
            RelationshipType.OFFICIAL_VERIFICATION,
            RelationshipType.OFFICIAL_VERIFICATION,
            RelationshipType.OFFICIAL_VERIFICATION,
        ),
    ],
)
def test_provenance_relationship_precedence(
    session: Session,
    source: Source,
    initial_type: RelationshipType,
    incoming_type: RelationshipType,
    expected_type: RelationshipType,
) -> None:
    url = "https://example.edu/provenance-precedence"
    opportunity, _ = upsert_opportunity(
        session, source=source, canonical_url=url, source_url=url,
        title="Programme", relationship_type=initial_type,
    )
    repeated, created = upsert_opportunity(
        session, source=source, canonical_url=url, source_url=url,
        title="Programme", relationship_type=incoming_type,
    )

    assert created is False
    assert repeated is opportunity
    assert len(repeated.source_links) == 1
    assert repeated.source_links[0].relationship_type is expected_type


def test_provenance_preserves_optional_values_when_incoming_values_are_none(
    session: Session, source: Source
) -> None:
    first_seen = datetime(2026, 1, 1, 8, 0)
    second_seen = datetime(2026, 1, 2, 9, 30)
    verified_at = datetime(2026, 1, 1, 9, 0)
    url = "https://example.edu/preserved-provenance"
    opportunity, _ = upsert_opportunity(
        session, source=source, canonical_url=url, source_url=url,
        title="Programme", relationship_type=RelationshipType.OFFICIAL_VERIFICATION,
        observed_status=OpportunityStatus.OPEN, observed_at=first_seen,
        verified_at=verified_at,
    )
    link = opportunity.source_links[0]

    upsert_opportunity(
        session, source=source, canonical_url=url, source_url=url,
        title="Programme", relationship_type=RelationshipType.OFFICIAL_VERIFICATION,
        observed_status=None, observed_at=second_seen, verified_at=None,
    )

    assert link.observed_status is OpportunityStatus.OPEN
    assert link.last_verified_at == verified_at
    assert link.first_seen_at == first_seen
    assert link.last_seen_at == second_seen
    assert link.relationship_type is RelationshipType.OFFICIAL_VERIFICATION


def test_repositories_do_not_commit_caller_session(
    session: Session, source: Source
) -> None:
    upsert_opportunity(
        session, source=source, canonical_url="https://example.edu/rollback",
        source_url="https://example.edu/rollback", title="Rollback",
    )
    assert session.in_transaction()
    session.rollback()
    assert get_opportunity_by_canonical_url(
        session, "https://example.edu/rollback"
    ) is None
    assert get_source_by_key(session, source.key) is None


def test_create_and_finish_source_run(session: Session, source: Source) -> None:
    started = datetime(2026, 1, 1, 10, 0)
    finished = datetime(2026, 1, 1, 10, 1)
    run = create_source_run(session, source=source, started_at=started)
    assert run.status is SourceRunStatus.RUNNING
    assert run.started_at == started
    assert run.finished_at is None
    assert run.items_seen == 0
    finished_run = finish_source_run(
        session, run, status=SourceRunStatus.PARTIAL, finished_at=finished,
        items_seen=8, items_created=3, items_updated=2, items_skipped=3,
        http_status_code=200,
        error_summary=(
            "request failed Authorization: Bearer source-run-secret "
            "password='two words'"
        ),
    )
    assert finished_run is run
    assert run.status is SourceRunStatus.PARTIAL
    assert run.finished_at == finished
    assert (
        run.items_seen, run.items_created, run.items_updated, run.items_skipped
    ) == (8, 3, 2, 3)
    assert run.http_status_code == 200
    assert "source-run-secret" not in run.error_summary
    assert "two words" not in run.error_summary
    assert source.runs == [run]


def test_source_run_error_summary_is_bounded(
    session: Session, source: Source
) -> None:
    run = create_source_run(session, source=source)
    finish_source_run(
        session, run, status=SourceRunStatus.FAILED, error_summary="x" * 2500
    )
    assert len(run.error_summary) == 2000
