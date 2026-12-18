"""Wave 3: Requirements, Briefs, Risks, Capability Matches, and Bid/No-Bid Gate.

Revision ID: 0003_wave3_analysis_matching_bidgate
Revises: 0002_wave2_knowledge_tenders_docs
Create Date: 2026-12-18 02:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_wave3_analysis_matching_bidgate"
down_revision: Union[str, None] = "0002_wave2_knowledge_tenders_docs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tender_requirements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("req_code", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tender_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("source_clause_ref", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("verbatim_excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="AI_SUGGESTED"),
        sa.Column("eligibility_status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("needs_revalidation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tender_requirements_tender_id", "tender_requirements", ["tender_id"])
    op.create_index("ix_tender_requirements_category", "tender_requirements", ["category"])
    op.create_index("ix_tender_requirements_is_mandatory", "tender_requirements", ["is_mandatory"])
    op.create_index(
        "ix_tender_requirements_verification_status", "tender_requirements", ["verification_status"]
    )

    op.create_table(
        "tender_briefs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("executive_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("scope_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("evaluation_criteria", sa.Text(), nullable=False, server_default=""),
        sa.Column("submission_instructions", sa.Text(), nullable=False, server_default=""),
        sa.Column("key_dates_json", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="AI_SUGGESTED"),
        sa.Column("verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "tender_risks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default="MEDIUM"),
        sa.Column("likelihood", sa.String(length=20), nullable=False, server_default="MEDIUM"),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tender_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("mitigation_plan", sa.Text(), nullable=False, server_default=""),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="AI_SUGGESTED"),
        sa.Column("verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tender_risks_tender_id", "tender_risks", ["tender_id"])

    op.create_table(
        "bid_assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("weighted_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("hard_gate_passed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("failed_mandatory_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recommendation", sa.String(length=24), nullable=False, server_default="NO_GO"),
        sa.Column("decision", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("exception_justification", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_bid_assessments_tender_id", "bid_assessments", ["tender_id"])

    op.create_table(
        "bid_score_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "assessment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bid_assessments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("criterion_code", sa.String(length=50), nullable=False),
        sa.Column("criterion_name", sa.String(length=120), nullable=False),
        sa.Column("weight_pct", sa.Float(), nullable=False),
        sa.Column("raw_score", sa.Float(), nullable=False),
        sa.Column("weighted_value", sa.Float(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False, server_default=""),
    )

    op.create_table(
        "capability_matches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "requirement_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tender_requirements.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("match_level", sa.String(length=32), nullable=False, server_default="MISSING_EVIDENCE"),
        sa.Column(
            "primary_knowledge_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("knowledge_items.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("cited_knowledge_item_ids", postgresql.ARRAY(sa.String(length=64)), nullable=False, server_default="{}"),
        sa.Column("cited_chunk_ids", postgresql.ARRAY(sa.String(length=64)), nullable=False, server_default="{}"),
        sa.Column("rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column("gap_description", sa.Text(), nullable=False, server_default=""),
        sa.Column("grounding_warnings", postgresql.ARRAY(sa.String(length=255)), nullable=False, server_default="{}"),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="AI_SUGGESTED"),
        sa.Column("verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_capability_matches_tender_id", "capability_matches", ["tender_id"])
    op.create_index("ix_capability_matches_match_level", "capability_matches", ["match_level"])


def downgrade() -> None:
    op.drop_table("capability_matches")
    op.drop_table("bid_score_items")
    op.drop_table("bid_assessments")
    op.drop_table("tender_risks")
    op.drop_table("tender_briefs")
    op.drop_table("tender_requirements")
