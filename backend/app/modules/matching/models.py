"""ORM model for Module 8: Evidence-Grounded Capability Matches."""

import uuid
from typing import List, Optional

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CapabilityMatch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "capability_matches"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tender_requirements.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    match_level: Mapped[str] = mapped_column(
        String(32), default="MISSING_EVIDENCE", index=True, nullable=False
    )  # FULL | PARTIAL | MISSING_EVIDENCE | CLARIFICATION_REQUIRED
    primary_knowledge_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_items.id", ondelete="SET NULL"), nullable=True
    )
    cited_knowledge_item_ids: Mapped[List[str]] = mapped_column(
        ARRAY(String(64)), default=list, nullable=False
    )
    cited_chunk_ids: Mapped[List[str]] = mapped_column(
        ARRAY(String(64)), default=list, nullable=False
    )
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    gap_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    grounding_warnings: Mapped[List[str]] = mapped_column(
        ARRAY(String(255)), default=list, nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(24), default="AI_SUGGESTED", nullable=False
    )
    verified_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
