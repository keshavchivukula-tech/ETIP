"""Wave 4: Compliance Matrix, Proposal Versions/Sections, Rate Cards, WBS & Commercials.

Revision ID: 0004_wave4_proposal_commercials
Revises: 0003_wave3_analysis_matching_bidgate
Create Date: 2026-12-18 03:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_wave4_proposal_commercials"
down_revision: Union[str, None] = "0003_wave3_analysis_matching_bidgate"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "compliance_items",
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
        sa.Column(
            "compliance_status",
            sa.String(length=40),
            nullable=False,
            server_default="COMPLIANT_WITH_CLARIFICATION",
        ),
        sa.Column("response_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("evidence_refs_json", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("signed_off_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("signed_off_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_compliance_items_tender_id", "compliance_items", ["tender_id"])

    op.create_table(
        "proposal_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("template_code", sa.String(length=64), nullable=False, server_default="ESPIRIT_STD"),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_proposal_versions_tender_id", "proposal_versions", ["tender_id"])

    op.create_table(
        "proposal_sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "proposal_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("proposal_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_order", sa.Integer(), nullable=False),
        sa.Column("section_title", sa.String(length=255), nullable=False),
        sa.Column("content_md", sa.Text(), nullable=False, server_default=""),
        sa.Column("citations_json", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("grounding_status", sa.String(length=24), nullable=False, server_default="UNVERIFIED"),
        sa.Column("review_status", sa.String(length=24), nullable=False, server_default="DRAFT"),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_proposal_sections_proposal_version_id", "proposal_sections", ["proposal_version_id"])

    op.create_table(
        "rate_cards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "rate_card_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "rate_card_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rate_cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role_grade_code", sa.String(length=40), nullable=False),
        sa.Column("location_tier", sa.String(length=24), nullable=False, server_default="OFFSHORE"),
        sa.Column("hourly_cost_rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("hourly_bill_rate", sa.Numeric(12, 2), nullable=False),
    )
    op.create_index("ix_rate_card_items_rate_card_id", "rate_card_items", ["rate_card_id"])

    op.create_table(
        "wbs_effort_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phase_name", sa.String(length=120), nullable=False),
        sa.Column("task_name", sa.String(length=255), nullable=False),
        sa.Column("role_grade_code", sa.String(length=40), nullable=False),
        sa.Column("location_tier", sa.String(length=24), nullable=False, server_default="OFFSHORE"),
        sa.Column("estimated_hours", sa.Numeric(10, 2), nullable=False),
        sa.Column("assumptions", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_wbs_effort_items_tender_id", "wbs_effort_items", ["tender_id"])

    op.create_table(
        "commercial_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "rate_card_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rate_cards.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("pricing_model", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("fx_rate_to_base", sa.Numeric(12, 4), nullable=False),
        sa.Column("total_hours", sa.Numeric(12, 2), nullable=False),
        sa.Column("total_internal_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("gross_sell_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("overhead_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("contingency_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("net_sell_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_bid_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("gross_margin_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("gross_margin_pct", sa.Numeric(6, 2), nullable=False),
        sa.Column("below_margin_threshold", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_commercial_snapshots_tender_id", "commercial_snapshots", ["tender_id"])

    op.create_table(
        "commercial_line_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "snapshot_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("commercial_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "wbs_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("wbs_effort_items.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("quantity_hours", sa.Numeric(10, 2), nullable=False),
        sa.Column("applied_cost_rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("applied_bill_rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("line_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("line_sell", sa.Numeric(14, 2), nullable=False),
    )
    op.create_index("ix_commercial_line_items_snapshot_id", "commercial_line_items", ["snapshot_id"])


def downgrade() -> None:
    op.drop_table("commercial_line_items")
    op.drop_table("commercial_snapshots")
    op.drop_table("wbs_effort_items")
    op.drop_table("rate_card_items")
    op.drop_table("rate_cards")
    op.drop_table("proposal_sections")
    op.drop_table("proposal_versions")
    op.drop_table("compliance_items")
