"""Canonical opportunity model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow
from app.models.enums import (
    OpportunityCategory,
    OpportunityMode,
    OpportunityStatus,
    RelationshipType,
    StatusConfidence,
    db_enum,
)

if TYPE_CHECKING:
    from app.models.opportunity_source import OpportunitySource
    from app.models.source import Source


class Opportunity(TimestampMixin, Base):
    __tablename__ = "opportunities"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="title_not_blank"),
        CheckConstraint(
            "(authoritative_source_id IS NULL AND "
            "authoritative_relationship_type IS NULL AND "
            "authoritative_observed_at IS NULL) OR "
            "(authoritative_source_id IS NOT NULL AND "
            "authoritative_relationship_type IS NOT NULL AND "
            "authoritative_observed_at IS NOT NULL)",
            name="authority_fields_complete",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    canonical_url: Mapped[str] = mapped_column(String, unique=True)
    title: Mapped[str] = mapped_column(String(500))
    organization: Mapped[str | None] = mapped_column(String(250))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[OpportunityCategory | None] = mapped_column(
        db_enum(OpportunityCategory, length=32)
    )
    eligibility_text: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[OpportunityMode] = mapped_column(
        db_enum(OpportunityMode), default=OpportunityMode.UNKNOWN
    )
    deadline_at: Mapped[datetime | None] = mapped_column(index=True)
    published_at: Mapped[datetime | None] = mapped_column()
    # A missing deadline or reachable page is never evidence of OPEN status.
    status: Mapped[OpportunityStatus] = mapped_column(
        db_enum(OpportunityStatus),
        default=OpportunityStatus.UNKNOWN,
        index=True,
    )
    status_confidence: Mapped[StatusConfidence] = mapped_column(
        db_enum(StatusConfidence), default=StatusConfidence.LOW
    )
    first_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_verified_at: Mapped[datetime | None] = mapped_column()
    authoritative_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"), index=True
    )
    authoritative_relationship_type: Mapped[RelationshipType | None] = (
        mapped_column(db_enum(RelationshipType))
    )
    authoritative_observed_at: Mapped[datetime | None] = mapped_column()

    authoritative_source: Mapped[Source | None] = relationship(
        foreign_keys=[authoritative_source_id]
    )

    source_links: Mapped[list[OpportunitySource]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan"
    )
