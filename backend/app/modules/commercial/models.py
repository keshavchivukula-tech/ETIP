"""ORM models for Module 12: Restricted Rate Cards, WBS Effort, and Commercial Snapshots."""

import uuid
from datetime import date
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class RateCard(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Confidential resource rate card (restricted from non-commercial roles)."""

    __tablename__ = "rate_cards"

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    effective_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    items: Mapped[List["RateCardItem"]] = relationship(
        back_populates="rate_card", cascade="all, delete-orphan", lazy="selectin"
    )


class RateCardItem(Base, UUIDPrimaryKeyMixin):
    """Confidential hourly cost and bill rates per grade and location tier."""

    __tablename__ = "rate_card_items"

    rate_card_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("rate_cards.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role_grade_code: Mapped[str] = mapped_column(String(40), nullable=False)
    location_tier: Mapped[str] = mapped_column(
        String(24), default="OFFSHORE", nullable=False
    )  # OFFSHORE | ONSHORE | HYBRID
    hourly_cost_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    hourly_bill_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    rate_card: Mapped[RateCard] = relationship(back_populates="items")


class WBSEffortItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Rate-blind effort estimation items authored by Delivery/Project Managers."""

    __tablename__ = "wbs_effort_items"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    phase_name: Mapped[str] = mapped_column(String(120), nullable=False)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role_grade_code: Mapped[str] = mapped_column(String(40), nullable=False)
    location_tier: Mapped[str] = mapped_column(String(24), default="OFFSHORE", nullable=False)
    estimated_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    assumptions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)


class CommercialSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Deterministic commercial calculation snapshot."""

    __tablename__ = "commercial_snapshots"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rate_card_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("rate_cards.id", ondelete="RESTRICT"), nullable=False
    )
    pricing_model: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    total_hours: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_internal_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gross_sell_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    overhead_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    contingency_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    net_sell_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_bid_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gross_margin_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gross_margin_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    below_margin_threshold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    line_items: Mapped[List["CommercialLineItem"]] = relationship(
        back_populates="snapshot", cascade="all, delete-orphan", lazy="selectin"
    )


class CommercialLineItem(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "commercial_line_items"

    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("commercial_snapshots.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    wbs_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("wbs_effort_items.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    applied_cost_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    applied_bill_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    line_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    line_sell: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    snapshot: Mapped[CommercialSnapshot] = relationship(back_populates="line_items")
