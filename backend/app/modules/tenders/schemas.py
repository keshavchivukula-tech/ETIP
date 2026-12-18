"""Pydantic schemas for Modules 2, 3, and 4: Tenders, Documents, and Page Provenance."""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.adapters.llm.gateway import AIPolicy
from app.modules.tenders.state_machine import TenderStatus


class SolicitationType(str, Enum):
    RFP = "RFP"
    RFQ = "RFQ"
    RFI = "RFI"
    TENDER = "TENDER"


class PricingModel(str, Enum):
    T_AND_M = "T_AND_M"
    FIXED_PRICE = "FIXED_PRICE"
    MILESTONE = "MILESTONE"
    BOQ = "BOQ"


class DocCategory(str, Enum):
    MAIN_RFP = "MAIN_RFP"
    BOQ = "BOQ"
    ADDENDUM = "ADDENDUM"
    CORRIGENDUM = "CORRIGENDUM"
    NDA = "NDA"
    TEMPLATE = "TEMPLATE"


class TenderCreateRequest(BaseModel):
    tender_code: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=3, max_length=255)
    client_name: str = Field(min_length=2, max_length=200)
    client_sector: str = Field(default="", max_length=120)
    solicitation_type: SolicitationType = SolicitationType.RFP
    ai_policy: AIPolicy = AIPolicy.LOCAL_ONLY
    submission_deadline: Optional[datetime] = None
    clarification_deadline: Optional[datetime] = None
    currency: str = Field(default="INR", min_length=3, max_length=3)
    pricing_model: PricingModel = PricingModel.FIXED_PRICE
    assigned_tm_id: Optional[UUID] = None
    estimated_value_band: str = Field(default="", max_length=64)


class TenderUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    client_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    client_sector: Optional[str] = None
    ai_policy: Optional[AIPolicy] = None
    submission_deadline: Optional[datetime] = None
    clarification_deadline: Optional[datetime] = None
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    pricing_model: Optional[PricingModel] = None
    assigned_tm_id: Optional[UUID] = None
    estimated_value_band: Optional[str] = None


class TenderTransitionRequest(BaseModel):
    target_status: TenderStatus
    reason: str = Field(default="", max_length=500)


class TenderDocumentResponse(BaseModel):
    id: UUID
    tender_id: UUID
    filename: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    doc_category: str
    version_no: int
    parent_doc_id: Optional[UUID]
    parse_status: str
    page_count: int
    ocr_pages_count: int
    parse_error: Optional[str] = None
    created_at: datetime


class TenderResponse(BaseModel):
    id: UUID
    tender_code: str
    title: str
    client_name: str
    client_sector: str
    solicitation_type: str
    status: str
    ai_policy: str
    submission_deadline: Optional[datetime]
    clarification_deadline: Optional[datetime]
    currency: str
    pricing_model: str
    assigned_tm_id: Optional[UUID]
    estimated_value_band: str
    documents: List[TenderDocumentResponse]
    created_at: datetime
    updated_at: datetime


class DocumentBlockResponse(BaseModel):
    id: UUID
    page_number: Optional[int]
    section_path: str
    block_order: int
    block_type: str
    content_text: str
    content_md: str


class DocumentPageResponse(BaseModel):
    document_id: UUID
    filename: str
    page_number: int
    total_pages: int
    blocks: List[DocumentBlockResponse]
    image_base64: Optional[str] = None


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: Optional[dict] = None
    error: Optional[str] = None
