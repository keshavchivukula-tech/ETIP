"""Pydantic schemas for Modules 1 and 15: Dashboard & Tender History Reporting."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class TenderOutcome(str, Enum):
    WON = "WON"
    LOST = "LOST"
    NO_BID = "NO_BID"
    CANCELLED = "CANCELLED"


class TenderOutcomeRequest(BaseModel):
    outcome: TenderOutcome
    outcome_notes: str = Field(default="", max_length=3000)
    promote_lesson_to_knowledge: bool = False
    lesson_title: str | None = Field(default=None, max_length=255)


class UpcomingDeadlineItem(BaseModel):
    tender_id: UUID
    tender_code: str
    title: str
    submission_deadline: datetime
    hours_remaining: int
    status: str


class PendingApprovalItem(BaseModel):
    approval_id: UUID
    tender_id: UUID
    tender_code: str
    stage: str
    assigned_role: str


class DashboardOverviewResponse(BaseModel):
    active_tenders_count: int
    tenders_by_stage: dict[str, int]
    upcoming_deadlines_7d: list[UpcomingDeadlineItem]
    pending_approvals_for_me: list[PendingApprovalItem]
    missing_evidence_count: int
    expiring_certs_60d_count: int
    win_rate_pct: float
    pipeline_bid_total: str | None = None  # Hidden from non-commercial roles


class TenderHistoryItem(BaseModel):
    id: UUID
    tender_code: str
    title: str
    client_name: str
    client_sector: str
    status: str
    outcome: str | None
    outcome_notes: str
    currency: str
    pricing_model: str
    created_at: datetime
    updated_at: datetime


class TenderHistoryKPIResponse(BaseModel):
    total_tenders: int
    active_count: int
    won_count: int
    lost_count: int
    no_bid_count: int
    win_rate_pct: float


class TenderHistoryResponse(BaseModel):
    kpis: TenderHistoryKPIResponse
    items: list[TenderHistoryItem]
