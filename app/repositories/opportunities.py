"""Canonical opportunity and provenance upserts."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.enums import (
    OpportunityStatus,
    RelationshipType,
    StatusConfidence,
)
from app.models.opportunity import Opportunity
from app.models.opportunity_source import OpportunitySource
from app.models.source import Source
from app.utils.urls import canonicalize_url


def get_opportunity_by_canonical_url(
    session: Session, canonical_url: str
) -> Opportunity | None:
    return session.scalar(
        select(Opportunity).where(Opportunity.canonical_url == canonical_url)
    )


def upsert_opportunity(
    session: Session,
    *,
    source: Source,
    canonical_url: str,
    source_url: str,
    title: str,
    relationship_type: RelationshipType = RelationshipType.DISCOVERY,
    organization: str | None = None,
    description: str | None = None,
    category: str | None = None,
    deadline_at: datetime | None = None,
    published_at: datetime | None = None,
    status: OpportunityStatus | None = None,
    status_confidence: StatusConfidence | None = None,
    observed_status: OpportunityStatus | None = None,
    observed_at: datetime | None = None,
    verified_at: datetime | None = None,
) -> tuple[Opportunity, bool]:
    """Insert/update one URL and its source link; return ``(record, created)``.

    Repeat ingestion updates ``last_seen_at`` and never replaces an existing
    optional value with ``None``. No title/fingerprint matching or status
    inference occurs here. The function flushes but does not commit.
    """
    canonical_url = canonicalize_url(canonical_url)
    seen_at = observed_at or utcnow()
    opportunity = get_opportunity_by_canonical_url(session, canonical_url)
    created = opportunity is None

    if opportunity is None:
        opportunity = Opportunity(
            canonical_url=canonical_url,
            title=title,
            organization=organization,
            description=description,
            category=category,
            deadline_at=deadline_at,
            published_at=published_at,
            status=status or OpportunityStatus.UNKNOWN,
            status_confidence=status_confidence or StatusConfidence.LOW,
            first_seen_at=seen_at,
            last_seen_at=seen_at,
            last_verified_at=verified_at,
        )
        session.add(opportunity)
        # Assign the PK before associating provenance without relying on a
        # second implicit lookup or committing the transaction.
        session.flush()
    else:
        opportunity.title = title
        optional_values = {
            "organization": organization,
            "description": description,
            "category": category,
            "deadline_at": deadline_at,
            "published_at": published_at,
            "status": status,
            "status_confidence": status_confidence,
            "last_verified_at": verified_at,
        }
        for field, value in optional_values.items():
            if value is not None:
                setattr(opportunity, field, value)
        opportunity.last_seen_at = seen_at

    link = session.scalar(
        select(OpportunitySource).where(
            OpportunitySource.opportunity_id == opportunity.id,
            OpportunitySource.source_id == source.id,
        )
    )
    if link is None:
        link = OpportunitySource(
            opportunity=opportunity,
            source=source,
            source_url=source_url,
            relationship_type=relationship_type,
            observed_status=observed_status,
            first_seen_at=seen_at,
            last_seen_at=seen_at,
            last_verified_at=verified_at,
        )
        session.add(link)
    else:
        link.source_url = source_url
        # Provenance can gain stronger evidence but must never lose it when a
        # later ingestion uses the default DISCOVERY relationship.
        if (
            link.relationship_type is RelationshipType.DISCOVERY
            and relationship_type is RelationshipType.OFFICIAL_VERIFICATION
        ):
            link.relationship_type = RelationshipType.OFFICIAL_VERIFICATION
        if observed_status is not None:
            link.observed_status = observed_status
        if verified_at is not None:
            link.last_verified_at = verified_at
        link.last_seen_at = seen_at

    session.flush()
    return opportunity, created
