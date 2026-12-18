"""FastAPI routers for Module 17: AI Provider & System Configuration."""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.config.schemas import (
    AIProviderCreateRequest,
    AIProviderResponse,
    AIProviderTestResponse,
    AIProviderUpdateRequest,
    AITaskRouteResponse,
    AITaskRouteUpdateRequest,
    CommercialSettingsConfig,
    ScoringWeightsConfig,
    TaskType,
)
from app.modules.config.service import ConfigService
from app.modules.iam.dependencies import require_roles
from app.modules.iam.rbac import RoleCode
from app.ports.auth import AuthenticatedUser

config_router = APIRouter(prefix="/config", tags=["AI & System Configuration"])


@config_router.get("/ai-providers", response_model=List[AIProviderResponse])
async def list_ai_providers(
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[AIProviderResponse]:
    return await ConfigService(db, settings).list_providers()


@config_router.post("/ai-providers", response_model=AIProviderResponse, status_code=201)
async def create_ai_provider(
    payload: AIProviderCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIProviderResponse:
    created = await ConfigService(db, settings).create_provider(payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="AI_PROVIDER_CREATED",
        entity_type="ai_provider",
        entity_id=str(created.id),
        after_json={
            "name": created.name,
            "provider_type": created.provider_type,
            "is_local": created.is_local,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return created


@config_router.patch("/ai-providers/{provider_id}", response_model=AIProviderResponse)
async def update_ai_provider(
    provider_id: UUID,
    payload: AIProviderUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIProviderResponse:
    updated = await ConfigService(db, settings).update_provider(provider_id, payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="AI_PROVIDER_UPDATED",
        entity_type="ai_provider",
        entity_id=str(updated.id),
        after_json={"is_active": updated.is_active, "is_local": updated.is_local},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return updated


@config_router.post("/ai-providers/{provider_id}/test", response_model=AIProviderTestResponse)
async def test_ai_provider(
    provider_id: UUID,
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIProviderTestResponse:
    result = await ConfigService(db, settings).test_provider(provider_id)
    await db.commit()
    return result


@config_router.get("/ai-routes", response_model=List[AITaskRouteResponse])
async def list_ai_routes(
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[AITaskRouteResponse]:
    routes = await ConfigService(db, settings).list_routes()
    return [
        AITaskRouteResponse(
            task_type=r.task_type,
            primary_provider_id=r.primary_provider_id,
            primary_model=r.primary_model,
            fallback_provider_id=r.fallback_provider_id,
            fallback_model=r.fallback_model,
            temperature=r.temperature,
            max_tokens=r.max_tokens,
        )
        for r in routes
    ]


@config_router.put("/ai-routes/{task_type}", response_model=AITaskRouteResponse)
async def upsert_ai_route(
    task_type: TaskType,
    payload: AITaskRouteUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AITaskRouteResponse:
    route = await ConfigService(db, settings).upsert_route(task_type, payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="AI_ROUTE_UPDATED",
        entity_type="ai_task_route",
        entity_id=task_type.value,
        after_json={"primary_model": route.primary_model, "temperature": route.temperature},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return AITaskRouteResponse(
        task_type=route.task_type,
        primary_provider_id=route.primary_provider_id,
        primary_model=route.primary_model,
        fallback_provider_id=route.fallback_provider_id,
        fallback_model=route.fallback_model,
        temperature=route.temperature,
        max_tokens=route.max_tokens,
    )


@config_router.get("/scoring-weights", response_model=ScoringWeightsConfig)
async def get_scoring_weights(
    _: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ScoringWeightsConfig:
    return await ConfigService(db, settings).get_scoring_weights()


@config_router.put("/scoring-weights", response_model=ScoringWeightsConfig)
async def update_scoring_weights(
    payload: ScoringWeightsConfig,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ScoringWeightsConfig:
    service = ConfigService(db, settings)
    before = (await service.get_scoring_weights()).model_dump()
    updated = await service.set_scoring_weights(payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="SCORING_WEIGHTS_UPDATED",
        entity_type="system_config",
        entity_id="bid_scoring_weights",
        before_json=before,
        after_json=updated.model_dump(),
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return updated


@config_router.get("/commercial-settings", response_model=CommercialSettingsConfig)
async def get_commercial_settings(
    _: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.COMMERCIAL_REVIEWER, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CommercialSettingsConfig:
    return await ConfigService(db, settings).get_commercial_settings()


@config_router.put("/commercial-settings", response_model=CommercialSettingsConfig)
async def update_commercial_settings(
    payload: CommercialSettingsConfig,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.COMMERCIAL_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CommercialSettingsConfig:
    service = ConfigService(db, settings)
    before = (await service.get_commercial_settings()).model_dump()
    updated = await service.set_commercial_settings(payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="COMMERCIAL_SETTINGS_UPDATED",
        entity_type="system_config",
        entity_id="commercial_settings",
        before_json=before,
        after_json=updated.model_dump(),
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return updated
