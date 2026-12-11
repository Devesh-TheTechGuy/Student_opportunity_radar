"""Internal validation and authority rules for opportunity upserts."""

from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.base import as_utc_naive
from app.models.enums import (
    OpportunityStatus,
    RelationshipType,
    StatusConfidence,
    TrustTier,
)
from app.models.opportunity import Opportunity
from app.models.source import Source


def optional_text(value: str | None) -> str | None:
    """Blank optional strings are absent; nonblank text remains verbatim."""
    if value is None or not value.strip():
        return None
    return value


def optional_datetime(value: datetime | None) -> datetime | None:
    return as_utc_naive(value) if value is not None else None


def insert_ignore(
    session: Session, model: type[Any], values: dict[str, Any],
    conflict_columns: list[str],
) -> bool:
    """Atomically insert if possible; return False on a uniqueness conflict."""
    dialect = session.get_bind().dialect.name
    if dialect == "sqlite":
        statement = sqlite_insert(model)
    elif dialect == "postgresql":
        statement = postgresql_insert(model)
    else:
        raise RuntimeError(f"Unsupported upsert dialect: {dialect}")
    result = session.execute(
        statement.values(**values).on_conflict_do_nothing(
            index_elements=conflict_columns
        )
    )
    return result.rowcount == 1


def legitimate_official_verification(
    source: Source, relationship_type: RelationshipType
) -> bool:
    return (
        source.trust_tier is TrustTier.OFFICIAL
        and relationship_type is RelationshipType.OFFICIAL_VERIFICATION
    )


def should_replace_authoritative_data(
    opportunity: Opportunity,
    *,
    incoming_official: bool,
    observed_at: datetime,
) -> bool:
    if opportunity.authoritative_source_id is None:
        return True
    current_official = (
        opportunity.authoritative_relationship_type
        is RelationshipType.OFFICIAL_VERIFICATION
    )
    if incoming_official != current_official:
        return incoming_official
    current_time = opportunity.authoritative_observed_at
    return current_time is None or observed_at >= current_time


def apply_authoritative_data(
    opportunity: Opportunity,
    values: dict[str, Any],
    *,
    source: Source,
    relationship_type: RelationshipType,
    observed_at: datetime,
) -> None:
    """Apply one winning observation and record its explicit ownership."""
    opportunity.title = values["title"]
    for field in (
        "organization", "description", "category", "eligibility_text",
        "deadline_at", "published_at", "mode",
    ):
        value = values[field]
        if value is not None:
            setattr(opportunity, field, value)

    new_status: OpportunityStatus | None = values["status"]
    new_confidence: StatusConfidence | None = values["status_confidence"]
    if new_status is not None:
        status_changed = new_status is not opportunity.status
        opportunity.status = new_status
        if status_changed:
            # A different status is new evidence: never carry stale HIGH forward.
            opportunity.status_confidence = new_confidence or StatusConfidence.LOW
        elif new_confidence is not None:
            opportunity.status_confidence = new_confidence
    elif new_confidence is not None:
        opportunity.status_confidence = new_confidence

    opportunity.authoritative_source_id = source.id
    opportunity.authoritative_relationship_type = relationship_type
    opportunity.authoritative_observed_at = observed_at
