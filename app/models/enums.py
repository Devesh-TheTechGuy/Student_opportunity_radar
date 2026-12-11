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


class OpportunityMode(ValueEnum):
    REMOTE = "remote"
    ONSITE = "onsite"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class OpportunityCategory(ValueEnum):
    RESEARCH = "research"
    INTERNSHIP = "internship"
    OPEN_SOURCE = "open_source"
    HACKATHON = "hackathon"
    SCHOLARSHIP = "scholarship"
    FELLOWSHIP = "fellowship"
    GRANT = "grant"
    SUMMER_SCHOOL = "summer_school"
    WORKSHOP = "workshop"
    CHALLENGE = "challenge"
    OTHER = "other"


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
        create_constraint=True,
    )
