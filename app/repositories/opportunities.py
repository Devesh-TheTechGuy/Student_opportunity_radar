"""Canonical opportunity and provenance upserts with authority rules."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.enums import (
    OpportunityCategory, OpportunityMode, OpportunityStatus, RelationshipType,
    StatusConfidence,
)
from app.models.opportunity import Opportunity
from app.models.opportunity_source import OpportunitySource
from app.models.source import Source
from app.repositories.opportunity_rules import (
    apply_authoritative_data, insert_ignore, legitimate_official_verification,
    optional_datetime, optional_text, should_replace_authoritative_data,
)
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
    relationship_type: RelationshipType | str = RelationshipType.DISCOVERY,
    organization: str | None = None,
    description: str | None = None,
    category: OpportunityCategory | str | None = None,
    eligibility_text: str | None = None,
    mode: OpportunityMode | str | None = None,
    deadline_at: datetime | None = None,
    published_at: datetime | None = None,
    status: OpportunityStatus | str | None = None,
    status_confidence: StatusConfidence | str | None = None,
    observed_status: OpportunityStatus | str | None = None,
    observed_at: datetime | None = None,
    verified_at: datetime | None = None,
) -> tuple[Opportunity, bool]:
    """Upsert one observation without committing the caller-owned session.

    Official verification requires an official-trust source. Higher authority
    wins regardless of age; within one authority level newer observations win.
    Optional blank values are absent. The raw valid ``source_url`` is retained.
    """
    canonical_url = canonicalize_url(canonical_url)
    canonicalize_url(source_url)  # Validate only; preserve the original string.
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Opportunity title must not be blank")
    relationship_type = RelationshipType(relationship_type)
    official = legitimate_official_verification(source, relationship_type)
    if (
        relationship_type is RelationshipType.OFFICIAL_VERIFICATION
        and not official
    ):
        raise ValueError("Only official-trust sources may officially verify")

    seen_at = optional_datetime(observed_at) or utcnow()
    category_text = optional_text(category)
    values = {
        "title": title.strip(),
        "organization": optional_text(organization),
        "description": optional_text(description),
        "category": OpportunityCategory(category_text) if category_text else None,
        "eligibility_text": optional_text(eligibility_text),
        "mode": OpportunityMode(mode) if mode is not None else None,
        "deadline_at": optional_datetime(deadline_at),
        "published_at": optional_datetime(published_at),
        "status": OpportunityStatus(status) if status is not None else None,
        "status_confidence": (
            StatusConfidence(status_confidence)
            if status_confidence is not None else None
        ),
    }
    observed = (
        OpportunityStatus(observed_status) if observed_status is not None else None
    )
    verification_time = optional_datetime(verified_at) if official else None
    session.flush()  # Persist a caller-added source and obtain its PK.

    opportunity = get_opportunity_by_canonical_url(session, canonical_url)
    created = False
    if opportunity is None:
        now = utcnow()
        created = insert_ignore(
            session,
            Opportunity,
            {
                **values,
                "canonical_url": canonical_url,
                "status": values["status"] or OpportunityStatus.UNKNOWN,
                "status_confidence": (
                    values["status_confidence"] or StatusConfidence.LOW
                ),
                "mode": values["mode"] or OpportunityMode.UNKNOWN,
                "first_seen_at": seen_at,
                "last_seen_at": seen_at,
                "last_verified_at": verification_time,
                "created_at": now,
                "updated_at": now,
                "authoritative_source_id": source.id,
                "authoritative_relationship_type": relationship_type,
                "authoritative_observed_at": seen_at,
            },
            ["canonical_url"],
        )
        opportunity = get_opportunity_by_canonical_url(session, canonical_url)
        if opportunity is None:
            raise RuntimeError("Conflicting opportunity insert is not yet visible")
    else:
        opportunity.first_seen_at = min(opportunity.first_seen_at, seen_at)
        opportunity.last_seen_at = max(opportunity.last_seen_at, seen_at)
        if should_replace_authoritative_data(
            opportunity, incoming_official=official, observed_at=seen_at
        ):
            apply_authoritative_data(
                opportunity, values, source=source,
                relationship_type=relationship_type, observed_at=seen_at,
            )
        if verification_time is not None:
            opportunity.last_verified_at = max(
                opportunity.last_verified_at or verification_time, verification_time
            )

    link = session.scalar(
        select(OpportunitySource).where(
            OpportunitySource.opportunity_id == opportunity.id,
            OpportunitySource.source_id == source.id,
        )
    )
    if link is None:
        insert_ignore(
            session,
            OpportunitySource,
            {
                "opportunity_id": opportunity.id,
                "source_id": source.id,
                "source_url": source_url,
                "relationship_type": relationship_type,
                "observed_status": observed,
                "first_seen_at": seen_at,
                "last_seen_at": seen_at,
                "last_verified_at": verification_time,
            },
            ["opportunity_id", "source_id"],
        )
        link = session.scalar(
            select(OpportunitySource).where(
                OpportunitySource.opportunity_id == opportunity.id,
                OpportunitySource.source_id == source.id,
            )
        )
        if link is None:
            raise RuntimeError("Conflicting provenance insert is not yet visible")
    else:
        link.first_seen_at = min(link.first_seen_at, seen_at)
        if seen_at >= link.last_seen_at:
            link.source_url = source_url
            if observed is not None:
                link.observed_status = observed
            link.last_seen_at = seen_at
        if (
            relationship_type is RelationshipType.OFFICIAL_VERIFICATION
            and link.relationship_type is RelationshipType.DISCOVERY
        ):
            link.relationship_type = RelationshipType.OFFICIAL_VERIFICATION
        if verification_time is not None:
            link.last_verified_at = max(
                link.last_verified_at or verification_time, verification_time
            )

    session.flush()
    return opportunity, created
