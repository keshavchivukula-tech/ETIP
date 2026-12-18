"""ORM models for Modules 5, 6, and 9: Requirements, Briefs, Risks, and Bid Assessments."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TenderRequirement(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tender_requirements"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    req_code: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # MANDATORY_ELIGIBILITY | TECHNICAL | FUNCTIONAL | DELIVERY_TIMELINE | SLA_SUPPORT | SECURITY_COMPLIANCE | LEGAL | COMMERCIAL
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tender_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_clause_ref: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    verbatim_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), default="AI_SUGGESTED", index=True, nullable=False
    )  # AI_SUGGESTED | VERIFIED | MODIFIED | REJECTED | MANUALLY_ADDED
    eligibility_status: Mapped[str] = mapped_column(
        String(24), default="PENDING", nullable=False
    )  # PENDING | MET | NOT_MET | WAIVED
    needs_revalidation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TenderBrief(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tender_briefs"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    executive_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scope_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evaluation_criteria: Mapped[str] = mapped_column(Text, default="", nullable=False)
    submission_instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    key_dates_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), default="AI_SUGGESTED", nullable=False
    )
    verified_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TenderRisk(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tender_risks"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # TECHNICAL | COMMERCIAL | LEGAL | TIMELINE | SLA
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    likelihood: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    source_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tender_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    mitigation_plan: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), default="AI_SUGGESTED", nullable=False
    )
    verified_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)


class BidAssessment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bid_assessments"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    weighted_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    hard_gate_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_mandatory_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recommendation: Mapped[str] = mapped_column(String(24), default="NO_GO", nullable=False)
    decision: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)
    exception_justification: Mapped[str] = mapped_column(Text, default="", nullable=False)
    decided_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    score_items: Mapped[List["BidScoreItem"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan", lazy="selectin"
    )


class BidScoreItem(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "bid_score_items"

    assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bid_assessments.id", ondelete="CASCADE"), nullable=False
    )
    criterion_code: Mapped[str] = mapped_column(String(50), nullable=False)
    criterion_name: Mapped[str] = mapped_column(String(120), nullable=False)
    weight_pct: Mapped[float] = mapped_column(Float, nullable=False)
    raw_score: Mapped[float] = mapped_column(Float, nullable=False)
    weighted_value: Mapped[float] = mapped_column(Float, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)

    assessment: Mapped[BidAssessment] = relationship(back_populates="score_items")
