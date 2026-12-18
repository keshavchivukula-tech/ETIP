"""FastAPI routers for Module 7: Espirit Knowledge Repository."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.modules.knowledge.schemas import (
    KnowledgeFileResponse,
    KnowledgeItemCreateRequest,
    KnowledgeItemResponse,
    KnowledgeItemUpdateRequest,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ResourceProfileCreateRequest,
    ResourceProfileResponse,
)
from app.modules.knowledge.service import KnowledgeService
from app.ports.auth import AuthenticatedUser
from app.workers.ingestion import index_knowledge_file_task

knowledge_router = APIRouter(prefix="/knowledge", tags=["Espirit Knowledge Repository"])


@knowledge_router.get("/items", response_model=List[KnowledgeItemResponse])
async def list_knowledge_items(
    item_type: Optional[str] = None,
    status: Optional[str] = "ACTIVE",
    q: Optional[str] = None,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[KnowledgeItemResponse]:
    items = await KnowledgeService(db, settings).list_items(
        item_type=item_type, status=status, q=q
    )
    return [KnowledgeService.to_item_response(i) for i in items]


@knowledge_router.post("/items", response_model=KnowledgeItemResponse, status_code=201)
async def create_knowledge_item(
    payload: KnowledgeItemCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.DELIVERY_PM)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KnowledgeItemResponse:
    created = await KnowledgeService(db, settings).create_item(payload, current_user.user_id)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="KNOWLEDGE_ITEM_CREATED",
        entity_type="knowledge_item",
        entity_id=str(created.id),
        after_json={"item_type": created.item_type, "title": created.title},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return KnowledgeService.to_item_response(created)


@knowledge_router.patch("/items/{item_id}", response_model=KnowledgeItemResponse)
async def update_knowledge_item(
    item_id: UUID,
    payload: KnowledgeItemUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.DELIVERY_PM)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KnowledgeItemResponse:
    updated = await KnowledgeService(db, settings).update_item(item_id, payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="KNOWLEDGE_ITEM_UPDATED",
        entity_type="knowledge_item",
        entity_id=str(updated.id),
        after_json={"title": updated.title, "status": updated.status},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return KnowledgeService.to_item_response(updated)


@knowledge_router.post(
    "/items/{item_id}/files", response_model=List[KnowledgeFileResponse], status_code=202
)
async def upload_knowledge_file(
    item_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.DELIVERY_PM)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[KnowledgeFileResponse]:
    raw_bytes = await file.read()
    files = await KnowledgeService(db, settings).attach_file(
        item_id=item_id,
        filename=file.filename or "document.bin",
        mime_type=file.content_type or "application/octet-stream",
        raw_bytes=raw_bytes,
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="KNOWLEDGE_FILE_UPLOADED",
        entity_type="knowledge_item",
        entity_id=str(item_id),
        after_json={"files": [f.filename for f in files]},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()

    for f in files:
        index_knowledge_file_task.delay(str(f.id))

    return [
        KnowledgeFileResponse(
            id=f.id,
            filename=f.filename,
            mime_type=f.mime_type,
            file_size_bytes=f.file_size_bytes,
            sha256_hash=f.sha256_hash,
            index_status=f.index_status,
            chunk_count=f.chunk_count,
            index_error=f.index_error,
            created_at=f.created_at,
        )
        for f in files
    ]


@knowledge_router.get("/expiring", response_model=List[KnowledgeItemResponse])
async def list_expiring_knowledge(
    within_days: int = Query(default=60, ge=1, le=365),
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[KnowledgeItemResponse]:
    items = await KnowledgeService(db, settings).list_expiring_items(within_days=within_days)
    return [KnowledgeService.to_item_response(i) for i in items]


@knowledge_router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KnowledgeSearchResponse:
    return await KnowledgeService(db, settings).hybrid_search(payload)


@knowledge_router.get("/resources", response_model=List[ResourceProfileResponse])
async def list_resources(
    skill: Optional[str] = None,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[ResourceProfileResponse]:
    rows = await KnowledgeService(db, settings).list_resources(skill=skill)
    return [
        ResourceProfileResponse(
            id=r.id,
            display_name=r.display_name,
            role_title=r.role_title,
            grade_code=r.grade_code,
            skills=list(r.skills or []),
            certifications=list(r.certifications or []),
            experience_years=r.experience_years,
            availability_status=r.availability_status,
            available_from=r.available_from,
            cv_knowledge_item_id=r.cv_knowledge_item_id,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@knowledge_router.post("/resources", response_model=ResourceProfileResponse, status_code=201)
async def create_resource(
    payload: ResourceProfileCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.DELIVERY_PM)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ResourceProfileResponse:
    created = await KnowledgeService(db, settings).create_resource(payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="RESOURCE_PROFILE_CREATED",
        entity_type="resource_profile",
        entity_id=str(created.id),
        after_json={"display_name": created.display_name, "grade_code": created.grade_code},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return ResourceProfileResponse(
        id=created.id,
        display_name=created.display_name,
        role_title=created.role_title,
        grade_code=created.grade_code,
        skills=list(created.skills or []),
        certifications=list(created.certifications or []),
        experience_years=created.experience_years,
        availability_status=created.availability_status,
        available_from=created.available_from,
        cv_knowledge_item_id=created.cv_knowledge_item_id,
        updated_at=created.updated_at,
    )
