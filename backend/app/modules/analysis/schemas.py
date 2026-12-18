"""Pydantic schemas for Modules 5, 6, and 9."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.analysis.bid_gate import BidDecision, EligibilityStatus


class RequirementCategory(str, Enum):
    MANDATORY_ELIGIBILITY = "MANDATORY_ELIGIBILITY"
    TECHNICAL = "TECHNICAL"
    FUNCTIONAL = "FUNCTIONAL"
    DELIVERY_TIMELINE = "DELIVERY_TIMELINE"
    SLA_SUPPORT = "SLA_SUPPORT"
    SECURITY_COMPLIANCE = "SECURITY_COMPLIANCE"
    LEGAL = "LEGAL"
    COMMERCIAL = "COMMERCIAL"


class VerificationStatus(str, Enum):
    AI_SUGGESTED = "AI_SUGGESTED"
    VERIFIED = "VERIFIED"
    MODIFIED = "MODIFIED"
    REJECTED = "REJECTED"
    MANUALLY_ADDED = "MANUALLY_ADDED"


class RequirementCreateRequest(BaseModel):
    req_code: str | None = Field(default=None, max_length=32)
    category: RequirementCategory
    is_mandatory: bool = False
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(default="")
    source_document_id: UUID | None = None
    source_page_number: int | None = Field(default=None, ge=1)
    source_clause_ref: str = Field(default="", max_length=120)
    verbatim_excerpt: str = Field(default="")


class RequirementUpdateRequest(BaseModel):
    category: RequirementCategory | None = None
    is_mandatory: bool | None = None
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    source_clause_ref: str | None = None
    source_page_number: int | None = Field(default=None, ge=1)
    verification_status: VerificationStatus | None = None
    eligibility_status: EligibilityStatus | None = None
    needs_revalidation: bool | None = None


class RequirementResponse(BaseModel):
    id: UUID
    tender_id: UUID
    req_code: str
    category: str
    is_mandatory: bool
    title: str
    description: str
    source_document_id: UUID | None
    source_page_number: int | None
    source_clause_ref: str
    verbatim_excerpt: str
    verification_status: str
    eligibility_status: str
    needs_revalidation: bool
    verified_by: UUID | None
    verified_at: datetime | None


class TenderBriefResponse(BaseModel):
    id: UUID
    tender_id: UUID
    executive_summary: str
    scope_summary: str
    evaluation_criteria: str
    submission_instructions: str
    key_dates_json: dict[str, Any]
    verification_status: str
    verified_by: UUID | None
    verified_at: datetime | None


class TenderBriefUpdateRequest(BaseModel):
    executive_summary: str | None = None
    scope_summary: str | None = None
    evaluation_criteria: str | None = None
    submission_instructions: str | None = None
    verification_status: VerificationStatus | None = None


class RiskCreateRequest(BaseModel):
    category: str = Field(default="TECHNICAL", max_length=40)
    title: str = Field(min_length=2, max_length=255)
    description: str = ""
    severity: str = Field(default="MEDIUM", max_length=20)
    likelihood: str = Field(default="MEDIUM", max_length=20)
    source_document_id: UUID | None = None
    source_page_number: int | None = Field(default=None, ge=1)
    mitigation_plan: str = ""


class RiskUpdateRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    severity: str | None = None
    likelihood: str | None = None
    mitigation_plan: str | None = None
    verification_status: VerificationStatus | None = None


class RiskResponse(BaseModel):
    id: UUID
    tender_id: UUID
    category: str
    title: str
    description: str
    severity: str
    likelihood: str
    source_document_id: UUID | None
    source_page_number: int | None
    mitigation_plan: str
    verification_status: str
    verified_by: UUID | None


class BidScoreInputSchema(BaseModel):
    criterion_code: str
    raw_score: float = Field(ge=0.0, le=10.0)
    rationale: str = ""


class BidAssessmentUpsertRequest(BaseModel):
    scores: list[BidScoreInputSchema]


class BidDecisionRequest(BaseModel):
    decision: BidDecision
    exception_justification: str = Field(default="", max_length=2000)


class BidScoreItemResponse(BaseModel):
    criterion_code: str
    criterion_name: str
    weight_pct: float
    raw_score: float
    weighted_value: float
    rationale: str


class BidAssessmentResponse(BaseModel):
    id: UUID
    tender_id: UUID
    version_no: int
    weighted_score: float
    hard_gate_passed: bool
    failed_mandatory_count: int
    recommendation: str
    decision: str
    exception_justification: str
    decided_by: UUID | None
    decided_at: datetime | None
    score_items: list[BidScoreItemResponse]
