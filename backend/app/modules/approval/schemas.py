"""Pydantic schemas for Module 13: Proposal Review & Approval."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.approval.workflow import ApprovalStatus


class ApprovalSubmitRequest(BaseModel):
    proposal_version_id: Optional[UUID] = None
    commercial_snapshot_id: Optional[UUID] = None


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalStatus
    comments: str = Field(default="", max_length=2000)


class ApprovalRequestResponse(BaseModel):
    id: UUID
    tender_id: UUID
    stage: str
    proposal_version_id: Optional[UUID]
    commercial_snapshot_id: Optional[UUID]
    status: str
    assigned_role: str
    decided_by: Optional[UUID]
    decided_at: Optional[datetime]
    comments: str
    updated_at: datetime


class ReviewCommentCreateRequest(BaseModel):
    target_type: str = Field(min_length=2, max_length=32)
    target_id: UUID
    body: str = Field(min_length=1, max_length=3000)


class ReviewCommentResponse(BaseModel):
    id: UUID
    tender_id: UUID
    target_type: str
    target_id: UUID
    author_id: UUID
    body: str
    is_resolved: bool
    created_at: datetime
