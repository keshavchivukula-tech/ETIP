"""FastAPI router for Module 8: AI-Powered Capability Matching."""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.modules.matching.schemas import CapabilityMatchResponse, CapabilityMatchUpdateRequest
from app.modules.matching.service import MatchingService
from app.ports.auth import AuthenticatedUser
from app.workers.ai_tasks import run_capability_matching_task

matching_router = APIRouter(prefix="/tenders/{tender_id}/capability-matches", tags=["Capability Matching"])


@matching_router.post("/run", status_code=202)
async def trigger_capability_matching(
    tender_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.TECH_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await MatchingService(db).ensure_tender(tender_id)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="CAPABILITY_MATCHING_TRIGGERED",
        entity_type="tender",
        entity_id=str(tender_id),
        tender_id=tender_id,
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    task = run_capability_matching_task.delay(str(tender_id), str(current_user.user_id))
    return {"job_id": task.id, "status_url": f"/api/v1/jobs/{task.id}"}


@matching_router.get("", response_model=List[CapabilityMatchResponse])
async def list_capability_matches(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[CapabilityMatchResponse]:
    return await MatchingService(db).list_matches(tender_id)


@matching_router.patch("/{match_id}", response_model=CapabilityMatchResponse)
async def update_capability_match(
    tender_id: UUID,
    match_id: UUID,
    payload: CapabilityMatchUpdateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> CapabilityMatchResponse:
    res = await MatchingService(db).update_match(tender_id, match_id, payload, current_user.user_id)
    await db.commit()
    return res
