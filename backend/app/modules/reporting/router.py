"""FastAPI routers for Modules 1 & 15: Dashboard, Outcomes, and History Reporting."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.modules.reporting.schemas import (
    DashboardOverviewResponse,
    TenderHistoryResponse,
    TenderOutcomeRequest,
)
from app.modules.reporting.service import ReportingService
from app.modules.tenders.schemas import TenderResponse
from app.modules.tenders.service import TenderService
from app.ports.auth import AuthenticatedUser

reporting_router = APIRouter(tags=["Dashboard & Reporting"])


@reporting_router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
async def dashboard_overview(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardOverviewResponse:
    return await ReportingService(db).get_dashboard_overview(current_user)


@reporting_router.post("/tenders/{tender_id}/outcome", response_model=TenderResponse)
async def record_tender_outcome(
    tender_id: UUID,
    payload: TenderOutcomeRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
) -> TenderResponse:
    updated = await ReportingService(db).record_outcome(
        tender_id, payload, current_user.user_id
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="TENDER_OUTCOME_RECORDED",
        entity_type="tender",
        entity_id=str(tender_id),
        tender_id=tender_id,
        after_json={
            "outcome": updated.outcome,
            "promoted_lesson": payload.promote_lesson_to_knowledge,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return TenderService.to_tender_response(updated)


@reporting_router.get("/reports/tender-history", response_model=TenderHistoryResponse)
async def list_tender_history(
    client: Optional[str] = None,
    outcome: Optional[str] = None,
    status: Optional[str] = None,
    _: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
) -> TenderHistoryResponse:
    return await ReportingService(db).get_tender_history(
        client=client, outcome=outcome, status=status
    )


@reporting_router.get("/reports/export")
async def export_tender_history(
    _: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    csv_bytes = await ReportingService(db).export_history_csv()
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="etip_tender_history.csv"'},
    )
