"""FastAPI routers for Module 12: Rate Cards, WBS Effort, and Role-Isolated Commercials."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.commercial.schemas import (
    CommercialCalculateRequest,
    CommercialDetailResponse,
    CommercialSummaryResponse,
    RateCardCreateRequest,
    RateCardResponse,
    WBSEffortItemInput,
    WBSEffortResponse,
)
from app.modules.commercial.service import CommercialService, serialize_snapshot_for_role
from app.modules.iam.dependencies import require_roles
from app.modules.iam.rbac import RoleCode
from app.ports.auth import AuthenticatedUser

commercial_router = APIRouter(tags=["Effort & Commercial Pricing"])


@commercial_router.get("/rate-cards", response_model=list[RateCardResponse])
async def list_rate_cards(
    _: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.COMMERCIAL_REVIEWER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[RateCardResponse]:
    return await CommercialService(db, settings).list_rate_cards()


@commercial_router.post("/rate-cards", response_model=RateCardResponse, status_code=201)
async def create_rate_card(
    payload: RateCardCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.COMMERCIAL_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RateCardResponse:
    svc = CommercialService(db, settings)
    await svc.create_rate_card(payload)
    cards = await svc.list_rate_cards()
    created = next(c for c in cards if c.name == payload.name.strip())
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="RATE_CARD_CREATED",
        entity_type="rate_card",
        entity_id=str(created.id),
        after_json={"name": created.name, "currency": created.currency},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return created


@commercial_router.get("/tenders/{tender_id}/wbs", response_model=list[WBSEffortResponse])
async def list_wbs_effort(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.DELIVERY_PM,
            RoleCode.COMMERCIAL_REVIEWER,
            RoleCode.MGMT_APPROVER,
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[WBSEffortResponse]:
    return await CommercialService(db, settings).list_wbs(tender_id)


@commercial_router.put("/tenders/{tender_id}/wbs", response_model=list[WBSEffortResponse])
async def replace_wbs_effort(
    tender_id: UUID,
    items: list[WBSEffortItemInput],
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.DELIVERY_PM, RoleCode.COMMERCIAL_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[WBSEffortResponse]:
    rows = await CommercialService(db, settings).replace_wbs(tender_id, items, current_user.user_id)
    await db.commit()
    return rows


@commercial_router.post(
    "/tenders/{tender_id}/commercials/calculate", response_model=CommercialDetailResponse
)
async def calculate_commercials(
    tender_id: UUID,
    payload: CommercialCalculateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.COMMERCIAL_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CommercialDetailResponse:
    snapshot = await CommercialService(db, settings).calculate_snapshot(
        tender_id, payload, current_user.user_id
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="COMMERCIAL_SNAPSHOT_CALCULATED",
        entity_type="commercial_snapshot",
        entity_id=str(snapshot.id),
        tender_id=tender_id,
        after_json={
            "version_no": snapshot.version_no,
            "total_bid_value": str(snapshot.total_bid_value),
            "below_margin_threshold": snapshot.below_margin_threshold,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    res = serialize_snapshot_for_role(snapshot, include_details=True)
    if not isinstance(res, CommercialDetailResponse):
        raise TypeError("Expected CommercialDetailResponse")
    return res


@commercial_router.get(
    "/tenders/{tender_id}/commercials/snapshots",
    response_model=list[CommercialDetailResponse | CommercialSummaryResponse],
)
async def list_commercial_snapshots(
    tender_id: UUID,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.COMMERCIAL_REVIEWER,
            RoleCode.MGMT_APPROVER,
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[CommercialDetailResponse | CommercialSummaryResponse]:
    include_details = any(
        r in current_user.roles
        for r in (RoleCode.COMMERCIAL_REVIEWER.value, RoleCode.MGMT_APPROVER.value)
    )
    rows = await CommercialService(db, settings).list_snapshots(tender_id)
    return [serialize_snapshot_for_role(s, include_details=include_details) for s in rows]
