"""Pydantic schemas for Module 12 with explicit role-isolated summary vs detail DTOs."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class RateCardItemInput(BaseModel):
    role_grade_code: str = Field(min_length=1, max_length=40)
    location_tier: str = Field(default="OFFSHORE", max_length=24)
    hourly_cost_rate: Decimal = Field(ge=0)
    hourly_bill_rate: Decimal = Field(ge=0)


class RateCardCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    items: List[RateCardItemInput] = Field(min_length=1)


class RateCardItemResponse(BaseModel):
    id: UUID
    role_grade_code: str
    location_tier: str
    hourly_cost_rate: Decimal
    hourly_bill_rate: Decimal


class RateCardResponse(BaseModel):
    id: UUID
    name: str
    currency: str
    effective_from: Optional[date]
    effective_to: Optional[date]
    is_active: bool
    items: List[RateCardItemResponse]


class WBSEffortItemInput(BaseModel):
    phase_name: str = Field(min_length=1, max_length=120)
    task_name: str = Field(min_length=1, max_length=255)
    role_grade_code: str = Field(min_length=1, max_length=40)
    location_tier: str = Field(default="OFFSHORE", max_length=24)
    estimated_hours: Decimal = Field(gt=0)
    assumptions: str = ""


class WBSEffortResponse(BaseModel):
    """Rate-blind WBS response safe for Delivery PM."""

    id: UUID
    tender_id: UUID
    phase_name: str
    task_name: str
    role_grade_code: str
    location_tier: str
    estimated_hours: Decimal
    assumptions: str


class CommercialCalculateRequest(BaseModel):
    rate_card_id: UUID
    pricing_model: Optional[str] = None
    overhead_pct: Decimal = Field(default=Decimal("10.00"), ge=0, le=100)
    contingency_pct: Decimal = Field(default=Decimal("5.00"), ge=0, le=100)
    discount_pct: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    tax_profile_code: str = Field(default="GST_18")


class CommercialLineItemResponse(BaseModel):
    id: UUID
    wbs_item_id: Optional[UUID]
    description: str
    quantity_hours: Decimal
    applied_cost_rate: Decimal
    applied_bill_rate: Decimal
    line_cost: Decimal
    line_sell: Decimal


class CommercialSummaryResponse(BaseModel):
    """Summary-only DTO for Tender Manager (excludes unit rates, internal cost, and margin %)."""

    id: UUID
    tender_id: UUID
    version_no: int
    pricing_model: str
    currency: str
    total_hours: Decimal
    net_sell_price: Decimal
    tax_amount: Decimal
    total_bid_value: Decimal
    below_margin_threshold: bool
    is_locked: bool
    created_at: datetime


class CommercialDetailResponse(CommercialSummaryResponse):
    """Full restricted DTO for Commercial Reviewer and Management Approver."""

    rate_card_id: UUID
    fx_rate_to_base: Decimal
    total_internal_cost: Decimal
    gross_sell_price: Decimal
    overhead_amount: Decimal
    contingency_amount: Decimal
    discount_amount: Decimal
    gross_margin_amount: Decimal
    gross_margin_pct: Decimal
    line_items: List[CommercialLineItemResponse]
