"""Pydantic schemas for Module 7: Knowledge Repository & Resource Profiles."""

from datetime import date, datetime
from enum import Enum
from typing import Any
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
    index_error: str | None = None
    created_at: datetime


class KnowledgeItemCreateRequest(BaseModel):
    item_type: KnowledgeItemType
    title: str = Field(min_length=2, max_length=255)
    summary: str = Field(default="")
    domain_tags: list[str] = Field(default_factory=list)
    tech_tags: list[str] = Field(default_factory=list)
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    valid_from: date | None = None
    valid_until: date | None = None
    is_referenceable: bool = True
    confidentiality_level: str = Field(default="INTERNAL", max_length=32)


class KnowledgeItemUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    summary: str | None = None
    domain_tags: list[str] | None = None
    tech_tags: list[str] | None = None
    metadata_json: dict[str, Any] | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    is_referenceable: bool | None = None
    status: str | None = None


class KnowledgeItemResponse(BaseModel):
    id: UUID
    item_type: str
    title: str
    summary: str
    domain_tags: list[str]
    tech_tags: list[str]
    metadata_json: dict[str, Any]
    valid_from: date | None
    valid_until: date | None
    is_expired: bool
    is_expiring_soon: bool
    is_referenceable: bool
    confidentiality_level: str
    status: str
    files: list[KnowledgeFileResponse]
    updated_at: datetime


class ResourceProfileCreateRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=160)
    role_title: str = Field(min_length=2, max_length=120)
    grade_code: str = Field(min_length=1, max_length=40)
    skills: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    experience_years: int = Field(default=0, ge=0, le=60)
    availability_status: str = Field(default="AVAILABLE", max_length=32)
    available_from: date | None = None
    cv_knowledge_item_id: UUID | None = None


class ResourceProfileResponse(BaseModel):
    id: UUID
    display_name: str
    role_title: str
    grade_code: str
    skills: list[str]
    certifications: list[str]
    experience_years: int
    availability_status: str
    available_from: date | None
    cv_knowledge_item_id: UUID | None
    updated_at: datetime


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    item_types: list[KnowledgeItemType] | None = None
    include_expired: bool = False
    limit: int = Field(default=8, ge=1, le=25)


class KnowledgeSearchHit(BaseModel):
    knowledge_item_id: UUID
    item_type: str
    title: str
    chunk_id: str | None = None
    score: float
    excerpt: str
    page_number: int | None = None
    section_path: str = ""
    valid_until: date | None = None


class KnowledgeSearchResponse(BaseModel):
    mode: str  # "HYBRID_VECTOR" | "KEYWORD_FALLBACK"
    hits: list[KnowledgeSearchHit]
