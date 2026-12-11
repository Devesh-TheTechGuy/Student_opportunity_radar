"""Provenance link between an opportunity and one observing source."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow
from app.models.enums import OpportunityStatus, RelationshipType, db_enum

if TYPE_CHECKING:
    from app.models.opportunity import Opportunity
    from app.models.source import Source


class OpportunitySource(Base):
    __tablename__ = "opportunity_sources"
    __table_args__ = (
        UniqueConstraint(
            "opportunity_id", "source_id", name="uq_opportunity_source_pair"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"), index=True
    )
    source_url: Mapped[str] = mapped_column(String)
    relationship_type: Mapped[RelationshipType] = mapped_column(
        db_enum(RelationshipType)
    )
    observed_status: Mapped[OpportunityStatus | None] = mapped_column(
        db_enum(OpportunityStatus)
    )
    first_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_verified_at: Mapped[datetime | None] = mapped_column()

    opportunity: Mapped[Opportunity] = relationship(
        back_populates="source_links"
    )
    source: Mapped[Source] = relationship(back_populates="opportunity_links")
