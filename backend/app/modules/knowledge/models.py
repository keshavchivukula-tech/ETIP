"""ORM models for Module 7: Espirit Knowledge Repository & Resource Profiles."""

import uuid
from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class KnowledgeItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "knowledge_items"

    item_type: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # COMPANY_PROFILE | SERVICE_CAPABILITY | CASE_STUDY | POLICY_CERT | PAST_PROPOSAL | BOILERPLATE
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    domain_tags: Mapped[List[str]] = mapped_column(ARRAY(String(80)), default=list, nullable=False)
    tech_tags: Mapped[List[str]] = mapped_column(ARRAY(String(80)), default=list, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    valid_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    valid_until: Mapped[Optional[date]] = mapped_column(Date, index=True, nullable=True)
    is_referenceable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    confidentiality_level: Mapped[str] = mapped_column(
        String(32), default="INTERNAL", nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", index=True, nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    files: Mapped[List["KnowledgeFile"]] = relationship(
        back_populates="knowledge_item", cascade="all, delete-orphan", lazy="selectin"
    )


class KnowledgeFile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "knowledge_files"

    knowledge_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    index_status: Mapped[str] = mapped_column(String(24), default="QUEUED", nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    index_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    knowledge_item: Mapped[KnowledgeItem] = relationship(back_populates="files")


class ResourceProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Team technical skills and availability profiles (strictly NO salary or rate data)."""

    __tablename__ = "resource_profiles"

    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_title: Mapped[str] = mapped_column(String(120), nullable=False)
    grade_code: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    skills: Mapped[List[str]] = mapped_column(ARRAY(String(80)), default=list, nullable=False)
    certifications: Mapped[List[str]] = mapped_column(ARRAY(String(120)), default=list, nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    availability_status: Mapped[str] = mapped_column(
        String(32), default="AVAILABLE", index=True, nullable=False
    )  # AVAILABLE | PARTIALLY_ALLOCATED | COMMITTED
    available_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    cv_knowledge_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_items.id", ondelete="SET NULL"), nullable=True
    )
