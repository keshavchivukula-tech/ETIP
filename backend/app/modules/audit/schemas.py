"""Pydantic schemas for Module 18: Audit Logs & AI Usage Monitoring."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: UUID
    occurred_at: datetime
    actor_user_id: UUID | None
    actor_roles: list[str]
    action: str
    entity_type: str
    entity_id: str
    tender_id: UUID | None
    before_json: dict[str, Any] | None
    after_json: dict[str, Any] | None
    ip_address: str
    correlation_id: str


class PaginatedAuditLogs(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int


class AIUsageLogResponse(BaseModel):
    id: UUID
    occurred_at: datetime
    tender_id: UUID | None
    user_id: UUID | None
    task_type: str
    provider_id: UUID | None
    provider_name: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    estimated_cost_usd: float
    status: str
    error_code: str | None


class PaginatedAIUsageLogs(BaseModel):
    items: list[AIUsageLogResponse]
    total: int
    page: int
    page_size: int


class AIUsageBreakdownItem(BaseModel):
    key: str
    request_count: int
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float


class AIUsageSummaryResponse(BaseModel):
    total_requests: int
    failed_requests: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_estimated_cost_usd: float
    avg_latency_ms: float
    by_provider: list[AIUsageBreakdownItem]
    by_task: list[AIUsageBreakdownItem]
