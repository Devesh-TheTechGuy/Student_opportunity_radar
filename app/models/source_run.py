"""Bounded operational history for one source collection attempt."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow
from app.models.enums import SourceRunStatus, db_enum
from app.models.source import Source


class SourceRun(Base):
    __tablename__ = "source_runs"
    __table_args__ = (
        CheckConstraint("items_seen >= 0", name="items_seen_nonnegative"),
        CheckConstraint("items_created >= 0", name="items_created_nonnegative"),
        CheckConstraint("items_updated >= 0", name="items_updated_nonnegative"),
        CheckConstraint("items_skipped >= 0", name="items_skipped_nonnegative"),
        CheckConstraint(
            "error_summary IS NULL OR length(error_summary) <= 2000",
            name="error_summary_bounded",
        ),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at",
            name="finished_after_start",
        ),
        CheckConstraint(
            "(status = 'running' AND finished_at IS NULL) OR "
            "(status <> 'running' AND finished_at IS NOT NULL)",
            name="status_matches_finish_time",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[SourceRunStatus] = mapped_column(db_enum(SourceRunStatus))
    started_at: Mapped[datetime] = mapped_column()
    finished_at: Mapped[datetime | None] = mapped_column()
    items_seen: Mapped[int] = mapped_column(Integer, default=0)
    items_created: Mapped[int] = mapped_column(Integer, default=0)
    items_updated: Mapped[int] = mapped_column(Integer, default=0)
    items_skipped: Mapped[int] = mapped_column(Integer, default=0)
    http_status_code: Mapped[int | None] = mapped_column(Integer)
    # Callers supply concise summaries only: never response bodies or headers.
    # The repository applies secret redaction and enforces the 2,000-char cap.
    error_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    source: Mapped[Source] = relationship(back_populates="runs")
