"""Pydantic schemas for Module 14: Submission Package Management."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ChecklistItemInput(BaseModel):
    code: str
    label: str
    required: bool = True
    completed: bool = False
    notes: str = ""


class ChecklistUpdateRequest(BaseModel):
    items: List[ChecklistItemInput] = Field(min_length=1)


class ManualSubmissionRecordRequest(BaseModel):
    submission_channel: str = Field(min_length=2, max_length=120)
    acknowledgement_ref: str = Field(min_length=2, max_length=160)
    submitted_at: Optional[datetime] = None


class SubmissionPackageResponse(BaseModel):
    id: UUID
    tender_id: UUID
    version_no: int
    checklist_json: List[Dict[str, Any]]
    bundle_ready: bool
    manifest_json: Dict[str, Any]
    submitted_at: Optional[datetime]
    submitted_by: Optional[UUID]
    submission_channel: str
    acknowledgement_ref: str
    updated_at: datetime
