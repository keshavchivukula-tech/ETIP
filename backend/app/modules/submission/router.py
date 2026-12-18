"""FastAPI router for Module 14: Submission Package Management."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.modules.submission.schemas import (
    ChecklistUpdateRequest,
    ManualSubmissionRecordRequest,
    SubmissionPackageResponse,
)
from app.modules.submission.service import SubmissionService
from app.ports.auth import AuthenticatedUser

submission_router = APIRouter(
    prefix="/tenders/{tender_id}/submission-package", tags=["Submission Package"]
)


@submission_router.get("", response_model=SubmissionPackageResponse)
async def get_submission_package(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SubmissionPackageResponse:
    pkg = await SubmissionService(db, settings).get_or_init_package(tender_id)
    await db.commit()
    return SubmissionService.to_response(pkg)


@submission_router.put("/checklist", response_model=SubmissionPackageResponse)
async def update_submission_checklist(
    tender_id: UUID,
    payload: ChecklistUpdateRequest,
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SubmissionPackageResponse:
    pkg = await SubmissionService(db, settings).update_checklist(tender_id, payload)
    await db.commit()
    return SubmissionService.to_response(pkg)


@submission_router.post("/build", response_model=SubmissionPackageResponse)
async def build_submission_package(
    tender_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SubmissionPackageResponse:
    pkg = await SubmissionService(db, settings).build_bundle(tender_id)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="SUBMISSION_PACKAGE_BUILT",
        entity_type="submission_package",
        entity_id=str(pkg.id),
        tender_id=tender_id,
        after_json={
            "version_no": pkg.version_no,
            "artifacts": pkg.manifest_json.get("artifacts", []),
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return SubmissionService.to_response(pkg)


@submission_router.get("/download/{pkg_id}")
async def download_submission_package(
    tender_id: UUID,
    pkg_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    data, filename = await SubmissionService(db, settings).download_bundle(tender_id, pkg_id)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@submission_router.post("/record-manual", response_model=SubmissionPackageResponse)
async def record_manual_submission(
    tender_id: UUID,
    payload: ManualSubmissionRecordRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SubmissionPackageResponse:
    pkg = await SubmissionService(db, settings).record_manual_submission(
        tender_id, payload, current_user.user_id
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="TENDER_MANUALLY_SUBMITTED",
        entity_type="tender",
        entity_id=str(tender_id),
        tender_id=tender_id,
        after_json={
            "channel": pkg.submission_channel,
            "acknowledgement_ref": pkg.acknowledgement_ref,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return SubmissionService.to_response(pkg)
