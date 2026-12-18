"""Pydantic schemas for Modules 10 and 11: Compliance Matrix and Technical Proposals."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    PARTIALLY_COMPLIANT = "PARTIALLY_COMPLIANT"
    COMPLIANT_WITH_CLARIFICATION = "COMPLIANT_WITH_CLARIFICATION"
    NON_COMPLIANT = "NON_COMPLIANT"


class ComplianceItemUpdateRequest(BaseModel):
    compliance_status: ComplianceStatus | None = None
    response_text: str | None = None
    evidence_refs_json: list[dict[str, Any]] | None = None
    sign_off: bool = False


class ComplianceItemResponse(BaseModel):
    id: UUID
    tender_id: UUID
    requirement_id: UUID
    req_code: str
    requirement_title: str
    source_page_number: int | None
    source_clause_ref: str
    is_mandatory: bool
    compliance_status: str
    response_text: str
    evidence_refs_json: list[dict[str, Any]]
    signed_off_by: UUID | None
    signed_off_at: datetime | None


class ProposalSectionCreateInput(BaseModel):
    section_title: str = Field(min_length=2, max_length=255)
    content_md: str = ""


class ProposalVersionCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    template_code: str = Field(default="ESPIRIT_STD", max_length=64)
    sections: list[ProposalSectionCreateInput] | None = None


class ProposalSectionUpdateRequest(BaseModel):
    section_title: str | None = Field(default=None, min_length=2, max_length=255)
    content_md: str | None = None
    mark_reviewed: bool = False


class ProposalSectionResponse(BaseModel):
    id: UUID
    section_order: int
    section_title: str
    content_md: str
    citations_json: list[dict[str, Any]]
    grounding_status: str
    review_status: str
    reviewed_by: UUID | None


class ProposalVersionResponse(BaseModel):
    id: UUID
    tender_id: UUID
    version_no: int
    title: str
    template_code: str
    is_locked: bool
    locked_at: datetime | None
    sections: list[ProposalSectionResponse]
    created_at: datetime
