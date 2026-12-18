"""Pydantic schemas for Module 8: Capability Matching."""

from uuid import UUID

from pydantic import BaseModel

from app.modules.analysis.schemas import VerificationStatus
from app.modules.matching.grounding import MatchLevel


class CapabilityMatchUpdateRequest(BaseModel):
    match_level: MatchLevel | None = None
    primary_knowledge_item_id: UUID | None = None
    cited_knowledge_item_ids: list[UUID] | None = None
    rationale: str | None = None
    gap_description: str | None = None
    verification_status: VerificationStatus | None = None


class CapabilityMatchResponse(BaseModel):
    id: UUID
    tender_id: UUID
    requirement_id: UUID
    req_code: str = ""
    requirement_title: str = ""
    is_mandatory: bool = False
    match_level: str
    primary_knowledge_item_id: UUID | None
    cited_knowledge_item_ids: list[str]
    cited_chunk_ids: list[str]
    rationale: str
    gap_description: str
    grounding_warnings: list[str]
    verification_status: str
    verified_by: UUID | None
