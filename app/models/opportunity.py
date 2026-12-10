"""Canonical opportunity model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow
from app.models.enums import OpportunityStatus, StatusConfidence, db_enum

if TYPE_CHECKING:
    from app.models.opportunity_source import OpportunitySource


class Opportunity(TimestampMixin, Base):
    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(primary_key=True)
    canonical_url: Mapped[str] = mapped_column(String, unique=True)
    title: Mapped[str] = mapped_column(String(500))
    organization: Mapped[str | None] = mapped_column(String(250))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(80))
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

    source_links: Mapped[list[OpportunitySource]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan"
    )
