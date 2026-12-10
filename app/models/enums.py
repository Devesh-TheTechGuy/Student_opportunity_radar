"""Portable database enums and their SQLAlchemy type factory."""

from enum import Enum

from sqlalchemy import Enum as SqlEnum


class ValueEnum(str, Enum):
    """String-valued enum stored portably as VARCHAR, not a native DB enum."""


class CollectionMethod(ValueEnum):
    RSS = "rss"
    JSON_API = "json_api"
    HTML = "html"
    MANUAL = "manual"


class TrustTier(ValueEnum):
    OFFICIAL = "official"
    AGGREGATOR = "aggregator"
    COMMUNITY = "community"


class OpportunityStatus(ValueEnum):
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class StatusConfidence(ValueEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RelationshipType(ValueEnum):
    DISCOVERY = "discovery"
    OFFICIAL_VERIFICATION = "official_verification"


class SourceRunStatus(ValueEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"


def db_enum(enum_class: type[ValueEnum], length: int = 32) -> SqlEnum:
    """Build a validated, portable enum column using values, not member names."""
    return SqlEnum(
        enum_class,
        native_enum=False,
        length=length,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )
