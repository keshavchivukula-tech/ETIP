"""ORM models for Modules 10 and 11: Compliance Matrix and Technical Proposals."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ComplianceItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "compliance_items"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tender_requirements.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    compliance_status: Mapped[str] = mapped_column(
        String(40), default="COMPLIANT_WITH_CLARIFICATION", nullable=False
    )  # COMPLIANT | PARTIALLY_COMPLIANT | COMPLIANT_WITH_CLARIFICATION | NON_COMPLIANT
    response_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence_refs_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    owner_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    signed_off_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    signed_off_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ProposalVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "proposal_versions"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    template_code: Mapped[str] = mapped_column(String(64), default="ESPIRIT_STD", nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    sections: Mapped[List["ProposalSection"]] = relationship(
        back_populates="proposal_version",
        cascade="all, delete-orphan",
        order_by="ProposalSection.section_order.asc()",
        lazy="selectin",
    )


class ProposalSection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "proposal_sections"

    proposal_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("proposal_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    section_order: Mapped[int] = mapped_column(Integer, nullable=False)
    section_title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_md: Mapped[str] = mapped_column(Text, default="", nullable=False)
    citations_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    grounding_status: Mapped[str] = mapped_column(
        String(24), default="UNVERIFIED", nullable=False
    )  # PASSED | WARNINGS | UNVERIFIED
    review_status: Mapped[str] = mapped_column(
        String(24), default="DRAFT", nullable=False
    )  # DRAFT | AI_SUGGESTED | REVIEWED
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    proposal_version: Mapped[ProposalVersion] = relationship(back_populates="sections")
