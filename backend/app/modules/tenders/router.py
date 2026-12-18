"""FastAPI routers for Modules 2, 3, and 4: Tenders, Document Pipeline & Job Status."""

from typing import List, Optional
from uuid import UUID

from celery.result import AsyncResult
from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.analysis.service import AnalysisService
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.modules.tenders.schemas import (
    DocCategory,
    DocumentPageResponse,
    JobStatusResponse,
    TenderCreateRequest,
    TenderDocumentResponse,
    TenderResponse,
    TenderTransitionRequest,
    TenderUpdateRequest,
)
from app.modules.tenders.service import TenderService
from app.modules.tenders.state_machine import TenderStatus
from app.ports.auth import AuthenticatedUser
from app.workers.celery_app import celery_app
from app.workers.ingestion import process_tender_document_task

tenders_router = APIRouter(prefix="/tenders", tags=["Tenders & Documents"])
jobs_router = APIRouter(prefix="/jobs", tags=["Background Jobs"])


@tenders_router.get("", response_model=List[TenderResponse])
async def list_tenders(
    status: Optional[str] = None,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[TenderResponse]:
    rows = await TenderService(db, settings).list_tenders(status=status)
    return [TenderService.to_tender_response(t) for t in rows]


@tenders_router.post("", response_model=TenderResponse, status_code=201)
async def create_tender(
    payload: TenderCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TenderResponse:
    tender = await TenderService(db, settings).create_tender(payload, current_user.user_id)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="TENDER_CREATED",
        entity_type="tender",
        entity_id=str(tender.id),
        tender_id=tender.id,
        after_json={
            "tender_code": tender.tender_code,
            "ai_policy": tender.ai_policy,
            "status": tender.status,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return TenderService.to_tender_response(tender)


@tenders_router.get("/{tender_id}", response_model=TenderResponse)
async def get_tender(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TenderResponse:
    tender = await TenderService(db, settings).get_tender(tender_id)
    return TenderService.to_tender_response(tender)


@tenders_router.patch("/{tender_id}", response_model=TenderResponse)
async def update_tender(
    tender_id: UUID,
    payload: TenderUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TenderResponse:
    updated = await TenderService(db, settings).update_tender(tender_id, payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="TENDER_UPDATED",
        entity_type="tender",
        entity_id=str(updated.id),
        tender_id=updated.id,
        after_json={"title": updated.title, "ai_policy": updated.ai_policy},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return TenderService.to_tender_response(updated)


@tenders_router.post("/{tender_id}/transition", response_model=TenderResponse)
async def transition_tender(
    tender_id: UUID,
    payload: TenderTransitionRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TenderResponse:
    service = TenderService(db, settings)
    prev = await service.get_tender(tender_id)
    prev_status = prev.status
    if payload.target_status == TenderStatus.PROPOSAL_DRAFTING:
        await AnalysisService(db, settings).enforce_drafting_gate(tender_id)
    updated = await service.transition_status(tender_id, payload.target_status)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="TENDER_STAGE_TRANSITION",
        entity_type="tender",
        entity_id=str(updated.id),
        tender_id=updated.id,
        before_json={"status": prev_status},
        after_json={"status": updated.status, "reason": payload.reason},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return TenderService.to_tender_response(updated)


@tenders_router.post(
    "/{tender_id}/documents", response_model=List[TenderDocumentResponse], status_code=202
)
async def upload_tender_documents(
    tender_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    doc_category: DocCategory = Form(default=DocCategory.MAIN_RFP),
    parent_doc_id: Optional[UUID] = Form(default=None),
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[TenderDocumentResponse]:
    raw_bytes = await file.read()
    docs = await TenderService(db, settings).upload_documents(
        tender_id=tender_id,
        filename=file.filename or "upload.bin",
        mime_type=file.content_type or "application/octet-stream",
        raw_bytes=raw_bytes,
        doc_category=doc_category,
        user_id=current_user.user_id,
        parent_doc_id=parent_doc_id,
    )
    if doc_category in {DocCategory.CORRIGENDUM, DocCategory.ADDENDUM}:
        await AnalysisService(db, settings).flag_revalidation_for_corrigendum(tender_id)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="TENDER_DOCUMENT_UPLOADED",
        entity_type="tender",
        entity_id=str(tender_id),
        tender_id=tender_id,
        after_json={"documents": [d.filename for d in docs], "doc_category": doc_category.value},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()

    for d in docs:
        process_tender_document_task.delay(str(d.id))

    return [TenderService.to_doc_response(d) for d in docs]


@tenders_router.get("/{tender_id}/documents", response_model=List[TenderDocumentResponse])
async def list_tender_documents(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[TenderDocumentResponse]:
    tender = await TenderService(db, settings).get_tender(tender_id)
    return [TenderService.to_doc_response(d) for d in (tender.documents or [])]


@tenders_router.get(
    "/{tender_id}/documents/{doc_id}/page/{page_no}", response_model=DocumentPageResponse
)
async def get_document_page(
    tender_id: UUID,
    doc_id: UUID,
    page_no: int,
    include_image: bool = Query(default=True),
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DocumentPageResponse:
    return await TenderService(db, settings).get_document_page(
        tender_id=tender_id,
        doc_id=doc_id,
        page_number=page_no,
        include_image=include_image,
    )


@tenders_router.post("/{tender_id}/documents/{doc_id}/reprocess", status_code=202)
async def reprocess_tender_document(
    tender_id: UUID,
    doc_id: UUID,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    doc = await TenderService(db, settings).get_document(tender_id, doc_id)
    doc.parse_status = "QUEUED"
    doc.parse_error = None
    await db.commit()
    task = process_tender_document_task.delay(str(doc.id))
    return {"job_id": task.id, "status_url": f"/api/v1/jobs/{task.id}"}


@jobs_router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    _: AuthenticatedUser = Depends(get_current_user),
) -> JobStatusResponse:
    res = AsyncResult(job_id, app=celery_app)
    result_data = res.result if res.successful() and isinstance(res.result, dict) else None
    error_str = str(res.result) if res.failed() else None
    return JobStatusResponse(
        job_id=job_id,
        status=res.status,
        result=result_data,
        error=error_str,
    )
