"""Create and complete bounded source-run audit records."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.db.base import as_utc_naive, utcnow
from app.logging_config import redact
from app.models.enums import SourceRunStatus
from app.models.source import Source
from app.models.source_run import SourceRun

ERROR_SUMMARY_MAX_LENGTH = 2000


def create_source_run(
    session: Session, *, source: Source, started_at: datetime | None = None
) -> SourceRun:
    run = SourceRun(
        source=source,
        status=SourceRunStatus.RUNNING,
        started_at=as_utc_naive(started_at) if started_at else utcnow(),
    )
    session.add(run)
    session.flush()
    return run


def finish_source_run(
    session: Session,
    run: SourceRun,
    *,
    status: SourceRunStatus,
    finished_at: datetime | None = None,
    items_seen: int = 0,
    items_created: int = 0,
    items_updated: int = 0,
    items_skipped: int = 0,
    http_status_code: int | None = None,
    error_summary: str | None = None,
) -> SourceRun:
    """Update a run without committing the caller-owned session.

    ``error_summary`` must be a concise exception/status summary supplied by
    the collector, never raw headers or a response body. Secret-like values
    are redacted here as defence in depth and the result is bounded to 2,000
    characters before persistence.
    """
    status = SourceRunStatus(status)
    if status is SourceRunStatus.RUNNING:
        raise ValueError("A run cannot be finished back into RUNNING")
    if run.status is not SourceRunStatus.RUNNING or run.finished_at is not None:
        raise ValueError("A SourceRun can only be finished once")
    finished_at = as_utc_naive(finished_at) if finished_at else utcnow()
    if finished_at < run.started_at:
        raise ValueError("SourceRun finished_at cannot precede started_at")

    run.status = status
    run.finished_at = finished_at
    run.items_seen = items_seen
    run.items_created = items_created
    run.items_updated = items_updated
    run.items_skipped = items_skipped
    run.http_status_code = http_status_code
    run.error_summary = (
        redact(error_summary)[:ERROR_SUMMARY_MAX_LENGTH]
        if error_summary is not None
        else None
    )
    session.flush()
    return run
