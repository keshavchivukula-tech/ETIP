"""FastAPI routers for Module 18: Audit Logs & AI Usage Monitoring."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.schemas import (
    AIUsageLogResponse,
    AIUsageSummaryResponse,
    AuditLogResponse,
    PaginatedAIUsageLogs,
    PaginatedAuditLogs,
)
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import require_roles
from app.modules.iam.rbac import RoleCode
from app.ports.auth import AuthenticatedUser

audit_router = APIRouter(tags=["Audit & AI Monitoring"])


@audit_router.get("/audit-logs", response_model=PaginatedAuditLogs)
async def list_audit_logs(
    user_id: Optional[UUID] = None,
    tender_id: Optional[UUID] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN, RoleCode.MGMT_APPROVER)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAuditLogs:
    rows, total = await AuditService(db).query_audit_logs(
        user_id=user_id,
        tender_id=tender_id,
        action=action,
        entity_type=entity_type,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return PaginatedAuditLogs(
        items=[
            AuditLogResponse(
                id=r.id,
                occurred_at=r.occurred_at,
                actor_user_id=r.actor_user_id,
                actor_roles=r.actor_roles,
                action=r.action,
                entity_type=r.entity_type,
                entity_id=r.entity_id,
                tender_id=r.tender_id,
                before_json=r.before_json,
                after_json=r.after_json,
                ip_address=r.ip_address,
                correlation_id=r.correlation_id,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@audit_router.get("/ai-usage/summary", response_model=AIUsageSummaryResponse)
async def ai_usage_summary(
    tender_id: Optional[UUID] = None,
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN, RoleCode.MGMT_APPROVER)),
    db: AsyncSession = Depends(get_db),
) -> AIUsageSummaryResponse:
    return await AuditService(db).get_ai_usage_summary(tender_id=tender_id)


@audit_router.get("/ai-usage/logs", response_model=PaginatedAIUsageLogs)
async def ai_usage_logs(
    tender_id: Optional[UUID] = None,
    task_type: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN, RoleCode.MGMT_APPROVER)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAIUsageLogs:
    rows, total = await AuditService(db).query_ai_usage_logs(
        tender_id=tender_id, task_type=task_type, page=page, page_size=page_size
    )
    return PaginatedAIUsageLogs(
        items=[
            AIUsageLogResponse(
                id=r.id,
                occurred_at=r.occurred_at,
                tender_id=r.tender_id,
                user_id=r.user_id,
                task_type=r.task_type,
                provider_id=r.provider_id,
                provider_name=r.provider_name,
                model_name=r.model_name,
                prompt_tokens=r.prompt_tokens,
                completion_tokens=r.completion_tokens,
                latency_ms=r.latency_ms,
                estimated_cost_usd=r.estimated_cost_usd,
                status=r.status,
                error_code=r.error_code,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
