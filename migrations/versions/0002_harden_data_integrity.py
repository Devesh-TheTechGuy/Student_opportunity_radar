"""Harden data integrity, authority metadata, enums and source history.

Revision ID: 0002
Revises: 0001
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _check(batch, name: str, column: str, values: list[str]) -> None:
    literals = ", ".join(f"'{value}'" for value in values)
    batch.create_check_constraint(name, f"{column} IN ({literals})")


STATUS = ["open", "closed", "cancelled", "unknown"]


def upgrade() -> None:
    with op.batch_alter_table("sources", recreate="always") as batch:
        _check(batch, "collectionmethod", "collection_method",
               ["rss", "json_api", "html", "manual"])
        _check(batch, "trusttier", "trust_tier",
               ["official", "aggregator", "community"])

    with op.batch_alter_table("opportunities", recreate="always") as batch:
        batch.add_column(sa.Column("eligibility_text", sa.Text(), nullable=True))
        batch.add_column(sa.Column(
            "mode",
            sa.Enum("remote", "onsite", "hybrid", "unknown",
                    name="opportunitymode", native_enum=False, length=32),
            server_default="unknown", nullable=False,
        ))

    with op.batch_alter_table("opportunities", recreate="always") as batch:
        batch.alter_column("mode", server_default=None)
        batch.add_column(sa.Column("authoritative_source_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column(
            "authoritative_relationship_type",
            sa.Enum("discovery", "official_verification",
                    name="relationshiptype", native_enum=False, length=32),
            nullable=True,
        ))
        batch.add_column(sa.Column("authoritative_observed_at", sa.DateTime(), nullable=True))
        batch.alter_column(
            "category", existing_type=sa.String(length=80),
            type_=sa.Enum(
                "research", "internship", "open_source", "hackathon",
                "scholarship", "fellowship", "grant", "summer_school",
                "workshop", "challenge", "other",
                name="opportunitycategory", native_enum=False, length=32,
            ),
            existing_nullable=True,
        )
        _check(batch, "opportunitystatus", "status", STATUS)
        _check(batch, "statusconfidence", "status_confidence", ["high", "medium", "low"])
        _check(batch, "opportunitymode", "mode", ["remote", "onsite", "hybrid", "unknown"])
        _check(batch, "relationshiptype", "authoritative_relationship_type",
               ["discovery", "official_verification"])
        _check(batch, "opportunitycategory", "category", [
            "research", "internship", "open_source", "hackathon", "scholarship",
            "fellowship", "grant", "summer_school", "workshop", "challenge", "other",
        ])
        batch.create_check_constraint("title_not_blank", "length(trim(title)) > 0")
        batch.create_check_constraint(
            "authority_fields_complete",
            "(authoritative_source_id IS NULL AND authoritative_relationship_type IS NULL "
            "AND authoritative_observed_at IS NULL) OR "
            "(authoritative_source_id IS NOT NULL AND authoritative_relationship_type IS NOT NULL "
            "AND authoritative_observed_at IS NOT NULL)",
        )
        batch.create_foreign_key(
            "fk_opportunities_authoritative_source_id_sources", "sources",
            ["authoritative_source_id"], ["id"], ondelete="RESTRICT",
        )
        batch.create_index(
            "ix_opportunities_authoritative_source_id", ["authoritative_source_id"]
        )

    with op.batch_alter_table("opportunity_sources", recreate="always") as batch:
        batch.drop_constraint(
            "fk_opportunity_sources_source_id_sources", type_="foreignkey"
        )
        batch.create_foreign_key(
            "fk_opportunity_sources_source_id_sources", "sources",
            ["source_id"], ["id"], ondelete="RESTRICT",
        )
        _check(batch, "relationshiptype", "relationship_type",
               ["discovery", "official_verification"])
        _check(batch, "opportunitystatus", "observed_status", STATUS)

    with op.batch_alter_table("source_runs", recreate="always") as batch:
        batch.drop_constraint("fk_source_runs_source_id_sources", type_="foreignkey")
        batch.create_foreign_key(
            "fk_source_runs_source_id_sources", "sources",
            ["source_id"], ["id"], ondelete="RESTRICT",
        )
        _check(batch, "sourcerunstatus", "status",
               ["running", "succeeded", "partial", "failed"])
        batch.create_check_constraint(
            "finished_after_start", "finished_at IS NULL OR finished_at >= started_at"
        )
        batch.create_check_constraint(
            "status_matches_finish_time",
            "(status = 'running' AND finished_at IS NULL) OR "
            "(status <> 'running' AND finished_at IS NOT NULL)",
        )


def downgrade() -> None:
    with op.batch_alter_table("source_runs", recreate="always") as batch:
        for name in (
            "sourcerunstatus", "finished_after_start", "status_matches_finish_time",
        ):
            batch.drop_constraint(name, type_="check")
        batch.drop_constraint("fk_source_runs_source_id_sources", type_="foreignkey")
        batch.create_foreign_key(
            "fk_source_runs_source_id_sources", "sources",
            ["source_id"], ["id"], ondelete="CASCADE",
        )

    with op.batch_alter_table("opportunity_sources", recreate="always") as batch:
        for name in (
            "relationshiptype", "opportunitystatus",
        ):
            batch.drop_constraint(name, type_="check")
        batch.drop_constraint(
            "fk_opportunity_sources_source_id_sources", type_="foreignkey"
        )
        batch.create_foreign_key(
            "fk_opportunity_sources_source_id_sources", "sources",
            ["source_id"], ["id"], ondelete="CASCADE",
        )

    with op.batch_alter_table("opportunities", recreate="always") as batch:
        batch.drop_index("ix_opportunities_authoritative_source_id")
        batch.drop_constraint(
            "fk_opportunities_authoritative_source_id_sources", type_="foreignkey"
        )
        for name in (
            "opportunitystatus", "statusconfidence", "opportunitymode",
            "relationshiptype", "opportunitycategory", "title_not_blank",
            "authority_fields_complete",
        ):
            batch.drop_constraint(name, type_="check")
        for name in (
            "authoritative_observed_at", "authoritative_relationship_type",
            "authoritative_source_id", "mode", "eligibility_text",
        ):
            batch.drop_column(name)
        batch.alter_column(
            "category", existing_type=sa.String(length=32),
            type_=sa.String(length=80), existing_nullable=True,
        )

    with op.batch_alter_table("sources", recreate="always") as batch:
        for name in ("collectionmethod", "trusttier"):
            batch.drop_constraint(name, type_="check")

