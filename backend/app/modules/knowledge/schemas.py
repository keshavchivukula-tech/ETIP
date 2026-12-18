"""Pydantic schemas for Module 7: Knowledge Repository & Resource Profiles."""

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class KnowledgeItemType(str, Enum):
    COMPANY_PROFILE = "COMPANY_PROFILE"
    SERVICE_CAPABILITY = "SERVICE_CAPABILITY"
    CASE_STUDY = "CASE_STUDY"
    POLICY_CERT = "POLICY_CERT"
    PAST_PROPOSAL = "PAST_PROPOSAL"
    BOILERPLATE = "BOILERPLATE"


class KnowledgeFileResponse(BaseModel):
    id: UUID
    filename: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    index_status: str
    chunk_count: int
    index_error: Optional[str] = None
    created_at: datetime


class KnowledgeItemCreateRequest(BaseModel):
    item_type: KnowledgeItemType
    title: str = Field(min_length=2, max_length=255)
    summary: str = Field(default="")
    domain_tags: List[str] = Field(default_factory=list)
    tech_tags: List[str] = Field(default_factory=list)
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    valid_from: Optional[date] = None
    valid_until: Optional[date] = None
    is_referenceable: bool = True
    confidentiality_level: str = Field(default="INTERNAL", max_length=32)


class KnowledgeItemUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    summary: Optional[str] = None
    domain_tags: Optional[List[str]] = None
    tech_tags: Optional[List[str]] = None
    metadata_json: Optional[Dict[str, Any]] = None
    valid_from: Optional[date] = None
    valid_until: Optional[date] = None
    is_referenceable: Optional[bool] = None
    status: Optional[str] = None


class KnowledgeItemResponse(BaseModel):
    id: UUID
    item_type: str
    title: str
    summary: str
    domain_tags: List[str]
    tech_tags: List[str]
    metadata_json: Dict[str, Any]
    valid_from: Optional[date]
    valid_until: Optional[date]
    is_expired: bool
    is_expiring_soon: bool
    is_referenceable: bool
    confidentiality_level: str
    status: str
    files: List[KnowledgeFileResponse]
    updated_at: datetime


class ResourceProfileCreateRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=160)
    role_title: str = Field(min_length=2, max_length=120)
    grade_code: str = Field(min_length=1, max_length=40)
    skills: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    experience_years: int = Field(default=0, ge=0, le=60)
    availability_status: str = Field(default="AVAILABLE", max_length=32)
    available_from: Optional[date] = None
    cv_knowledge_item_id: Optional[UUID] = None


class ResourceProfileResponse(BaseModel):
    id: UUID
    display_name: str
    role_title: str
    grade_code: str
    skills: List[str]
    certifications: List[str]
    experience_years: int
    availability_status: str
    available_from: Optional[date]
    cv_knowledge_item_id: Optional[UUID]
    updated_at: datetime


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    item_types: Optional[List[KnowledgeItemType]] = None
    include_expired: bool = False
    limit: int = Field(default=8, ge=1, le=25)


class KnowledgeSearchHit(BaseModel):
    knowledge_item_id: UUID
    item_type: str
    title: str
    chunk_id: Optional[str] = None
    score: float
    excerpt: str
    page_number: Optional[int] = None
    section_path: str = ""
    valid_until: Optional[date] = None


class KnowledgeSearchResponse(BaseModel):
    mode: str  # "HYBRID_VECTOR" | "KEYWORD_FALLBACK"
    hits: List[KnowledgeSearchHit]
