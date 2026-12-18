"""ORM model for Module 14: Submission Packages & Manual Submission Proof."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SubmissionPackage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "submission_packages"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    checklist_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    bundle_storage_key: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    submission_channel: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    acknowledgement_ref: Mapped[str] = mapped_column(String(160), default="", nullable=False)
