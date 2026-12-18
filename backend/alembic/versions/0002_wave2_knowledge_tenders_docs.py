"""Wave 2: Knowledge Repository, Resource Profiles, Tenders, Documents, and Blocks.

Revision ID: 0002_wave2_knowledge_tenders_docs
Revises: 0001_wave1_foundation
Create Date: 2026-12-18 01:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_wave2_knowledge_tenders_docs"
down_revision: Union[str, None] = "0001_wave1_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "knowledge_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("item_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("domain_tags", postgresql.ARRAY(sa.String(length=80)), nullable=False, server_default="{}"),
        sa.Column("tech_tags", postgresql.ARRAY(sa.String(length=80)), nullable=False, server_default="{}"),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("is_referenceable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("confidentiality_level", sa.String(length=32), nullable=False, server_default="INTERNAL"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_knowledge_items_item_type", "knowledge_items", ["item_type"])
    op.create_index("ix_knowledge_items_valid_until", "knowledge_items", ["valid_until"])
    op.create_index("ix_knowledge_items_status", "knowledge_items", ["status"])

    op.create_table(
        "knowledge_files",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "knowledge_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("knowledge_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False, server_default="application/octet-stream"),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("index_status", sa.String(length=24), nullable=False, server_default="QUEUED"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("index_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_knowledge_files_knowledge_item_id", "knowledge_files", ["knowledge_item_id"])

    op.create_table(
        "resource_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("role_title", sa.String(length=120), nullable=False),
        sa.Column("grade_code", sa.String(length=40), nullable=False),
        sa.Column("skills", postgresql.ARRAY(sa.String(length=80)), nullable=False, server_default="{}"),
        sa.Column("certifications", postgresql.ARRAY(sa.String(length=120)), nullable=False, server_default="{}"),
        sa.Column("experience_years", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("availability_status", sa.String(length=32), nullable=False, server_default="AVAILABLE"),
        sa.Column("available_from", sa.Date(), nullable=True),
        sa.Column(
            "cv_knowledge_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("knowledge_items.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_resource_profiles_grade_code", "resource_profiles", ["grade_code"])
    op.create_index("ix_resource_profiles_availability_status", "resource_profiles", ["availability_status"])

    op.create_table(
        "tenders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tender_code", sa.String(length=64), nullable=False, unique=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("client_name", sa.String(length=200), nullable=False),
        sa.Column("client_sector", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("solicitation_type", sa.String(length=32), nullable=False, server_default="RFP"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="INTAKE"),
        sa.Column("ai_policy", sa.String(length=32), nullable=False, server_default="LOCAL_ONLY"),
        sa.Column("submission_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("clarification_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("pricing_model", sa.String(length=32), nullable=False, server_default="FIXED_PRICE"),
        sa.Column(
            "assigned_tm_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("outcome", sa.String(length=24), nullable=True),
        sa.Column("outcome_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("estimated_value_band", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tenders_tender_code", "tenders", ["tender_code"], unique=True)
    op.create_index("ix_tenders_client_name", "tenders", ["client_name"])
    op.create_index("ix_tenders_status", "tenders", ["status"])
    op.create_index("ix_tenders_submission_deadline", "tenders", ["submission_deadline"])

    op.create_table(
        "tender_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False, server_default="application/octet-stream"),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("doc_category", sa.String(length=32), nullable=False, server_default="MAIN_RFP"),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "parent_doc_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tender_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("parse_status", sa.String(length=24), nullable=False, server_default="QUEUED"),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ocr_pages_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("parse_error", sa.Text(), nullable=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tender_documents_tender_id", "tender_documents", ["tender_id"])
    op.create_index("ix_tender_documents_sha256_hash", "tender_documents", ["sha256_hash"])
    op.create_index("ix_tender_documents_parse_status", "tender_documents", ["parse_status"])

    op.create_table(
        "document_blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tender_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "tender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_path", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("block_order", sa.Integer(), nullable=False),
        sa.Column("block_type", sa.String(length=32), nullable=False, server_default="paragraph"),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column("qdrant_point_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_document_blocks_document_id", "document_blocks", ["document_id"])
    op.create_index("ix_document_blocks_tender_id", "document_blocks", ["tender_id"])
    op.create_index("ix_document_blocks_page_number", "document_blocks", ["page_number"])
    op.create_index(
        "ix_document_blocks_tender_doc_page",
        "document_blocks",
        ["tender_id", "document_id", "page_number"],
    )


def downgrade() -> None:
    op.drop_table("document_blocks")
    op.drop_table("tender_documents")
    op.drop_table("tenders")
    op.drop_table("resource_profiles")
    op.drop_table("knowledge_files")
    op.drop_table("knowledge_items")
