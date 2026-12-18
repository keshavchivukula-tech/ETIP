"""Pydantic schemas for Modules 10 and 11: Compliance Matrix and Technical Proposals."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    PARTIALLY_COMPLIANT = "PARTIALLY_COMPLIANT"
    COMPLIANT_WITH_CLARIFICATION = "COMPLIANT_WITH_CLARIFICATION"
    NON_COMPLIANT = "NON_COMPLIANT"


class ComplianceItemUpdateRequest(BaseModel):
    compliance_status: Optional[ComplianceStatus] = None
    response_text: Optional[str] = None
    evidence_refs_json: Optional[List[Dict[str, Any]]] = None
    sign_off: bool = False


class ComplianceItemResponse(BaseModel):
    id: UUID
    tender_id: UUID
    requirement_id: UUID
    req_code: str
    requirement_title: str
    source_page_number: Optional[int]
    source_clause_ref: str
    is_mandatory: bool
    compliance_status: str
    response_text: str
    evidence_refs_json: List[Dict[str, Any]]
    signed_off_by: Optional[UUID]
    signed_off_at: Optional[datetime]


class ProposalSectionCreateInput(BaseModel):
    section_title: str = Field(min_length=2, max_length=255)
    content_md: str = ""


class ProposalVersionCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    template_code: str = Field(default="ESPIRIT_STD", max_length=64)
    sections: Optional[List[ProposalSectionCreateInput]] = None


class ProposalSectionUpdateRequest(BaseModel):
    section_title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    content_md: Optional[str] = None
    mark_reviewed: bool = False


class ProposalSectionResponse(BaseModel):
    id: UUID
    section_order: int
    section_title: str
    content_md: str
    citations_json: List[Dict[str, Any]]
    grounding_status: str
    review_status: str
    reviewed_by: Optional[UUID]


class ProposalVersionResponse(BaseModel):
    id: UUID
    tender_id: UUID
    version_no: int
    title: str
    template_code: str
    is_locked: bool
    locked_at: Optional[datetime]
    sections: List[ProposalSectionResponse]
    created_at: datetime
