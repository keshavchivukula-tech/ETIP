"""Service layer for Module 18: Audit Trail and AI Telemetry."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import correlation_id_ctx
from app.modules.audit.models import AIUsageLog, AuditLog
from app.modules.audit.sanitizer import sanitize_audit_payload
from app.modules.audit.schemas import AIUsageBreakdownItem, AIUsageSummaryResponse


class AuditService:
    """Records immutable audit events and AI usage telemetry."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def record(
        self,
        *,
        actor_user_id: Optional[UUID],
        actor_roles: List[str],
        action: str,
        entity_type: str,
        entity_id: str,
        tender_id: Optional[UUID] = None,
        before_json: Optional[Dict[str, Any]] = None,
        after_json: Optional[Dict[str, Any]] = None,
        ip_address: str = "",
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            actor_roles=list(actor_roles),
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            tender_id=tender_id,
            before_json=sanitize_audit_payload(before_json),
            after_json=sanitize_audit_payload(after_json),
            ip_address=ip_address,
            correlation_id=correlation_id_ctx.get(),
        )
        self._db.add(entry)
        await self._db.flush()
        return entry

    async def query_audit_logs(
        self,
        *,
        user_id: Optional[UUID] = None,
        tender_id: Optional[UUID] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[List[AuditLog], int]:
        conditions = []
        if user_id:
            conditions.append(AuditLog.actor_user_id == user_id)
        if tender_id:
            conditions.append(AuditLog.tender_id == tender_id)
        if action:
            conditions.append(AuditLog.action == action)
        if entity_type:
            conditions.append(AuditLog.entity_type == entity_type)
        if date_from:
            conditions.append(AuditLog.occurred_at >= date_from)
        if date_to:
            conditions.append(AuditLog.occurred_at <= date_to)

        where_clause = and_(*conditions) if conditions else True
        total = (
            await self._db.execute(select(func.count()).select_from(AuditLog).where(where_clause))
        ).scalar_one()

        stmt = (
            select(AuditLog)
            .where(where_clause)
            .order_by(AuditLog.occurred_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self._db.execute(stmt)).scalars().all())
        return rows, int(total)

    async def record_ai_usage(
        self,
        *,
        tender_id: Optional[UUID],
        user_id: Optional[UUID],
        task_type: str,
        provider_id: Optional[UUID],
        provider_name: str,
        model_name: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
        estimated_cost_usd: float,
        status: str = "SUCCESS",
        error_code: Optional[str] = None,
    ) -> AIUsageLog:
        entry = AIUsageLog(
            tender_id=tender_id,
            user_id=user_id,
            task_type=task_type,
            provider_id=provider_id,
            provider_name=provider_name,
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            estimated_cost_usd=estimated_cost_usd,
            status=status,
            error_code=error_code,
        )
        self._db.add(entry)
        await self._db.flush()
        return entry

    async def query_ai_usage_logs(
        self,
        *,
        tender_id: Optional[UUID] = None,
        task_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[List[AIUsageLog], int]:
        conditions = []
        if tender_id:
            conditions.append(AIUsageLog.tender_id == tender_id)
        if task_type:
            conditions.append(AIUsageLog.task_type == task_type)

        where_clause = and_(*conditions) if conditions else True
        total = (
            await self._db.execute(select(func.count()).select_from(AIUsageLog).where(where_clause))
        ).scalar_one()
        stmt = (
            select(AIUsageLog)
            .where(where_clause)
            .order_by(AIUsageLog.occurred_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self._db.execute(stmt)).scalars().all())
        return rows, int(total)

    async def get_ai_usage_summary(self, tender_id: Optional[UUID] = None) -> AIUsageSummaryResponse:
        where_clause = AIUsageLog.tender_id == tender_id if tender_id else True
        rows = list((await self._db.execute(select(AIUsageLog).where(where_clause))).scalars().all())

        total_requests = len(rows)
        failed_requests = sum(1 for r in rows if r.status != "SUCCESS")
        total_prompt = sum(r.prompt_tokens for r in rows)
        total_completion = sum(r.completion_tokens for r in rows)
        total_cost = round(sum(r.estimated_cost_usd for r in rows), 6)
        avg_latency = round(sum(r.latency_ms for r in rows) / total_requests, 2) if total_requests else 0.0

        by_provider_map: Dict[str, AIUsageBreakdownItem] = {}
        by_task_map: Dict[str, AIUsageBreakdownItem] = {}
        for row in rows:
            for bucket, key in ((by_provider_map, row.provider_name), (by_task_map, row.task_type)):
                prev = bucket.get(key)
                if prev is None:
                    bucket[key] = AIUsageBreakdownItem(
                        key=key,
                        request_count=1,
                        prompt_tokens=row.prompt_tokens,
                        completion_tokens=row.completion_tokens,
                        estimated_cost_usd=round(row.estimated_cost_usd, 6),
                    )
                else:
                    bucket[key] = AIUsageBreakdownItem(
                        key=key,
                        request_count=prev.request_count + 1,
                        prompt_tokens=prev.prompt_tokens + row.prompt_tokens,
                        completion_tokens=prev.completion_tokens + row.completion_tokens,
                        estimated_cost_usd=round(prev.estimated_cost_usd + row.estimated_cost_usd, 6),
                    )

        return AIUsageSummaryResponse(
            total_requests=total_requests,
            failed_requests=failed_requests,
            total_prompt_tokens=total_prompt,
            total_completion_tokens=total_completion,
            total_estimated_cost_usd=total_cost,
            avg_latency_ms=avg_latency,
            by_provider=list(by_provider_map.values()),
            by_task=list(by_task_map.values()),
        )
