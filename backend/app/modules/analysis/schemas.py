"""Pydantic schemas for Modules 5, 6, and 9."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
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
    req_code: Optional[str] = Field(default=None, max_length=32)
    category: RequirementCategory
    is_mandatory: bool = False
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(default="")
    source_document_id: Optional[UUID] = None
    source_page_number: Optional[int] = Field(default=None, ge=1)
    source_clause_ref: str = Field(default="", max_length=120)
    verbatim_excerpt: str = Field(default="")


class RequirementUpdateRequest(BaseModel):
    category: Optional[RequirementCategory] = None
    is_mandatory: Optional[bool] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = None
    source_clause_ref: Optional[str] = None
    source_page_number: Optional[int] = Field(default=None, ge=1)
    verification_status: Optional[VerificationStatus] = None
    eligibility_status: Optional[EligibilityStatus] = None
    needs_revalidation: Optional[bool] = None


class RequirementResponse(BaseModel):
    id: UUID
    tender_id: UUID
    req_code: str
    category: str
    is_mandatory: bool
    title: str
    description: str
    source_document_id: Optional[UUID]
    source_page_number: Optional[int]
    source_clause_ref: str
    verbatim_excerpt: str
    verification_status: str
    eligibility_status: str
    needs_revalidation: bool
    verified_by: Optional[UUID]
    verified_at: Optional[datetime]


class TenderBriefResponse(BaseModel):
    id: UUID
    tender_id: UUID
    executive_summary: str
    scope_summary: str
    evaluation_criteria: str
    submission_instructions: str
    key_dates_json: Dict[str, Any]
    verification_status: str
    verified_by: Optional[UUID]
    verified_at: Optional[datetime]


class TenderBriefUpdateRequest(BaseModel):
    executive_summary: Optional[str] = None
    scope_summary: Optional[str] = None
    evaluation_criteria: Optional[str] = None
    submission_instructions: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None


class RiskCreateRequest(BaseModel):
    category: str = Field(default="TECHNICAL", max_length=40)
    title: str = Field(min_length=2, max_length=255)
    description: str = ""
    severity: str = Field(default="MEDIUM", max_length=20)
    likelihood: str = Field(default="MEDIUM", max_length=20)
    source_document_id: Optional[UUID] = None
    source_page_number: Optional[int] = Field(default=None, ge=1)
    mitigation_plan: str = ""


class RiskUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    severity: Optional[str] = None
    likelihood: Optional[str] = None
    mitigation_plan: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None


class RiskResponse(BaseModel):
    id: UUID
    tender_id: UUID
    category: str
    title: str
    description: str
    severity: str
    likelihood: str
    source_document_id: Optional[UUID]
    source_page_number: Optional[int]
    mitigation_plan: str
    verification_status: str
    verified_by: Optional[UUID]


class BidScoreInputSchema(BaseModel):
    criterion_code: str
    raw_score: float = Field(ge=0.0, le=10.0)
    rationale: str = ""


class BidAssessmentUpsertRequest(BaseModel):
    scores: List[BidScoreInputSchema]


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
    decided_by: Optional[UUID]
    decided_at: Optional[datetime]
    score_items: List[BidScoreItemResponse]
