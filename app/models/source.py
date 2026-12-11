"""Source registry model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import CollectionMethod, TrustTier, db_enum

if TYPE_CHECKING:
    from app.models.opportunity_source import OpportunitySource
    from app.models.source_run import SourceRun


class Source(TimestampMixin, Base):
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "poll_interval_minutes > 0", name="poll_interval_positive"
        ),
        CheckConstraint(
            "consecutive_failures >= 0", name="consecutive_failures_nonnegative"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    homepage_url: Mapped[str] = mapped_column(String)
    feed_url: Mapped[str | None] = mapped_column(String)
    collection_method: Mapped[CollectionMethod] = mapped_column(
        db_enum(CollectionMethod)
    )
    trust_tier: Mapped[TrustTier] = mapped_column(db_enum(TrustTier))
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, index=True
    )
    poll_interval_minutes: Mapped[int] = mapped_column(
        Integer, default=360
    )
    robots_allowed: Mapped[bool | None] = mapped_column(Boolean)
    robots_checked_at: Mapped[datetime | None] = mapped_column()
    terms_allowed: Mapped[bool | None] = mapped_column(Boolean)
    terms_reviewed_at: Mapped[datetime | None] = mapped_column()
    etag: Mapped[str | None] = mapped_column(String)
    last_modified: Mapped[str | None] = mapped_column(String)
    last_attempt_at: Mapped[datetime | None] = mapped_column()
    last_success_at: Mapped[datetime | None] = mapped_column()
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)

    opportunity_links: Mapped[list[OpportunitySource]] = relationship(
        back_populates="source", cascade="save-update, merge",
        passive_deletes=True,
    )
    runs: Mapped[list[SourceRun]] = relationship(
        back_populates="source", cascade="save-update, merge",
        passive_deletes=True,
    )
