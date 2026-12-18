"""ORM models for Modules 2, 3, and 4: Tenders, Documents, and Extracted Blocks."""

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Tender(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenders"

    tender_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    client_name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    client_sector: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    solicitation_type: Mapped[str] = mapped_column(
        String(32), default="RFP", nullable=False
    )  # RFP | RFQ | RFI | TENDER
    status: Mapped[str] = mapped_column(String(32), default="INTAKE", index=True, nullable=False)
    ai_policy: Mapped[str] = mapped_column(
        String(32), default="LOCAL_ONLY", nullable=False
    )  # LOCAL_ONLY | COMMERCIAL_ALLOWED
    submission_deadline: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    clarification_deadline: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    pricing_model: Mapped[str] = mapped_column(
        String(32), default="FIXED_PRICE", nullable=False
    )  # T_AND_M | FIXED_PRICE | MILESTONE | BOQ
    assigned_tm_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    outcome: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    outcome_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_value_band: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    documents: Mapped[List["TenderDocument"]] = relationship(
        back_populates="tender", cascade="all, delete-orphan", lazy="selectin"
    )


class TenderDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tender_documents"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    doc_category: Mapped[str] = mapped_column(
        String(32), default="MAIN_RFP", nullable=False
    )  # MAIN_RFP | BOQ | ADDENDUM | CORRIGENDUM | NDA | TEMPLATE
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    parent_doc_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tender_documents.id", ondelete="SET NULL"), nullable=True
    )
    parse_status: Mapped[str] = mapped_column(
        String(24), default="QUEUED", index=True, nullable=False
    )  # QUEUED | PROCESSING | COMPLETED | FAILED
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ocr_pages_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parse_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    tender: Mapped[Tender] = relationship(back_populates="documents")
    blocks: Mapped[List["DocumentBlock"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class DocumentBlock(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "document_blocks"

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tender_documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    page_number: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    section_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    block_order: Mapped[int] = mapped_column(Integer, nullable=False)
    block_type: Mapped[str] = mapped_column(String(32), default="paragraph", nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    qdrant_point_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    document: Mapped[TenderDocument] = relationship(back_populates="blocks")
