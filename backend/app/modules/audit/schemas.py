"""Pydantic schemas for Module 18: Audit Logs & AI Usage Monitoring."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: UUID
    occurred_at: datetime
    actor_user_id: Optional[UUID]
    actor_roles: List[str]
    action: str
    entity_type: str
    entity_id: str
    tender_id: Optional[UUID]
    before_json: Optional[Dict[str, Any]]
    after_json: Optional[Dict[str, Any]]
    ip_address: str
    correlation_id: str


class PaginatedAuditLogs(BaseModel):
    items: List[AuditLogResponse]
    total: int
    page: int
    page_size: int


class AIUsageLogResponse(BaseModel):
    id: UUID
    occurred_at: datetime
    tender_id: Optional[UUID]
    user_id: Optional[UUID]
    task_type: str
    provider_id: Optional[UUID]
    provider_name: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    estimated_cost_usd: float
    status: str
    error_code: Optional[str]


class PaginatedAIUsageLogs(BaseModel):
    items: List[AIUsageLogResponse]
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
    by_provider: List[AIUsageBreakdownItem]
    by_task: List[AIUsageBreakdownItem]
