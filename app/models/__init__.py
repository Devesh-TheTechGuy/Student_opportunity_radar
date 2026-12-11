"""Import all models so SQLAlchemy metadata and Alembic see every table."""

from app.models.enums import (
    CollectionMethod,
    OpportunityCategory,
    OpportunityMode,
    OpportunityStatus,
    RelationshipType,
    SourceRunStatus,
    StatusConfidence,
    TrustTier,
)
from app.models.opportunity import Opportunity
from app.models.opportunity_source import OpportunitySource
from app.models.source import Source
from app.models.source_run import SourceRun

__all__ = [
    "CollectionMethod",
    "Opportunity",
    "OpportunityCategory",
    "OpportunityMode",
    "OpportunitySource",
    "OpportunityStatus",
    "RelationshipType",
    "Source",
    "SourceRun",
    "SourceRunStatus",
    "StatusConfidence",
    "TrustTier",
]
