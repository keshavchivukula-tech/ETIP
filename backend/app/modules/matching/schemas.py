"""Pydantic schemas for Module 8: Capability Matching."""

from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.analysis.schemas import VerificationStatus
from app.modules.matching.grounding import MatchLevel


class CapabilityMatchUpdateRequest(BaseModel):
    match_level: Optional[MatchLevel] = None
    primary_knowledge_item_id: Optional[UUID] = None
    cited_knowledge_item_ids: Optional[List[UUID]] = None
    rationale: Optional[str] = None
    gap_description: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None


class CapabilityMatchResponse(BaseModel):
    id: UUID
    tender_id: UUID
    requirement_id: UUID
    req_code: str = ""
    requirement_title: str = ""
    is_mandatory: bool = False
    match_level: str
    primary_knowledge_item_id: Optional[UUID]
    cited_knowledge_item_ids: List[str]
    cited_chunk_ids: List[str]
    rationale: str
    gap_description: str
    grounding_warnings: List[str]
    verification_status: str
    verified_by: Optional[UUID]
