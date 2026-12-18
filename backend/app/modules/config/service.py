"""Service layer for Module 17: AI Providers, Routing, and System Configurations."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm.providers import (
    AnthropicAdapter,
    GeminiAdapter,
    OllamaAdapter,
    OpenAICompatibleAdapter,
)
from app.core.config import Settings
from app.core.crypto import SecretCipher, mask_secret
from app.core.exceptions import ConflictError, ResourceNotFoundError, ValidationError
from app.modules.config.models import AIProvider, AITaskRoute, SystemConfig
from app.modules.config.schemas import (
    AIProviderCreateRequest,
    AIProviderResponse,
    AIProviderTestResponse,
    AIProviderUpdateRequest,
    AITaskRouteUpdateRequest,
    CommercialSettingsConfig,
    ProviderType,
    ScoringCriterion,
    ScoringWeightsConfig,
    TaskType,
)
from app.ports.llm import LLMProvider

SCORING_WEIGHTS_KEY = "bid_scoring_weights"
COMMERCIAL_SETTINGS_KEY = "commercial_settings"

DEFAULT_SCORING_WEIGHTS = ScoringWeightsConfig(
    criteria=[
        ScoringCriterion(code="TECH_FIT", name="Technical Fit", weight_pct=30.0),
        ScoringCriterion(code="DOMAIN_EXP", name="Domain & Case Studies", weight_pct=25.0),
        ScoringCriterion(code="DELIVERY_READY", name="Delivery Readiness", weight_pct=20.0),
        ScoringCriterion(code="COMM_ATTRACT", name="Commercial Attractiveness", weight_pct=15.0),
        ScoringCriterion(code="RISK_PROFILE", name="Risk Profile", weight_pct=10.0),
    ],
    min_go_score=65.0,
)

DEFAULT_COMMERCIAL_SETTINGS = CommercialSettingsConfig()


class ConfigService:
    """Manages encrypted AI providers, task routing, and business configuration."""

    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self._db = db
        self._settings = settings
        enc_key = settings.APP_ENCRYPTION_KEY or settings.JWT_SECRET_KEY
        self._cipher = SecretCipher(enc_key)

    def _to_provider_response(self, row: AIProvider) -> AIProviderResponse:
        plain_key = self._cipher.decrypt(row.encrypted_api_key) if row.encrypted_api_key else ""
        return AIProviderResponse(
            id=row.id,
            name=row.name,
            provider_type=row.provider_type,
            base_url=row.base_url,
            api_key_masked=mask_secret(plain_key),
            is_local=row.is_local,
            is_active=row.is_active,
            models=list(row.models_json or []),
            updated_at=row.updated_at,
        )

    def build_adapter(self, row: AIProvider) -> LLMProvider:
        plain_key = self._cipher.decrypt(row.encrypted_api_key) if row.encrypted_api_key else ""
        ptype = ProviderType(row.provider_type)
        if ptype == ProviderType.OLLAMA:
            return OllamaAdapter(
                provider_name=row.name,
                base_url=row.base_url or self._settings.OLLAMA_BASE_URL,
            )
        if ptype == ProviderType.ANTHROPIC:
            return AnthropicAdapter(
                provider_name=row.name,
                api_key=plain_key,
                base_url=row.base_url or "https://api.anthropic.com",
            )
        if ptype == ProviderType.GEMINI:
            return GeminiAdapter(
                provider_name=row.name,
                api_key=plain_key,
                base_url=row.base_url or "https://generativelanguage.googleapis.com/v1beta",
            )
        return OpenAICompatibleAdapter(
            provider_name=row.name,
            api_key=plain_key,
            base_url=row.base_url or "https://api.openai.com/v1",
            is_local=row.is_local,
        )

    async def list_providers(self) -> list[AIProviderResponse]:
        rows = list(
            (await self._db.execute(select(AIProvider).order_by(AIProvider.name))).scalars().all()
        )
        return [self._to_provider_response(r) for r in rows]

    async def create_provider(self, payload: AIProviderCreateRequest) -> AIProviderResponse:
        existing = (
            await self._db.execute(
                select(AIProvider).where(AIProvider.name == payload.name.strip())
            )
        ).scalar_one_or_none()
        if existing:
            raise ConflictError(f"AI provider '{payload.name}' already exists.")

        is_local = True if payload.provider_type == ProviderType.OLLAMA else payload.is_local
        encrypted_key = self._cipher.encrypt(payload.api_key) if payload.api_key else ""
        row = AIProvider(
            name=payload.name.strip(),
            provider_type=payload.provider_type.value,
            base_url=payload.base_url.strip(),
            encrypted_api_key=encrypted_key,
            is_local=is_local,
            is_active=payload.is_active,
            models_json=payload.models,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return self._to_provider_response(row)

    async def update_provider(
        self, provider_id: UUID, payload: AIProviderUpdateRequest
    ) -> AIProviderResponse:
        row = (
            await self._db.execute(select(AIProvider).where(AIProvider.id == provider_id))
        ).scalar_one_or_none()
        if not row:
            raise ResourceNotFoundError("AIProvider", provider_id)
        if payload.base_url is not None:
            row.base_url = payload.base_url.strip()
        if payload.api_key is not None:
            row.encrypted_api_key = self._cipher.encrypt(payload.api_key) if payload.api_key else ""
        if payload.is_local is not None:
            row.is_local = payload.is_local
        if payload.is_active is not None:
            row.is_active = payload.is_active
        if payload.models is not None:
            row.models_json = payload.models
        await self._db.flush()
        await self._db.refresh(row)
        return self._to_provider_response(row)

    async def test_provider(self, provider_id: UUID) -> AIProviderTestResponse:
        row = (
            await self._db.execute(select(AIProvider).where(AIProvider.id == provider_id))
        ).scalar_one_or_none()
        if not row:
            raise ResourceNotFoundError("AIProvider", provider_id)
        adapter = self.build_adapter(row)
        try:
            result = await adapter.health_check()
            models = list(result.get("models", []))
            if models and not row.models_json:
                row.models_json = models
                await self._db.flush()
            return AIProviderTestResponse(
                ok=bool(result.get("ok", True)),
                provider_name=row.name,
                discovered_models=models,
            )
        except Exception as exc:
            return AIProviderTestResponse(ok=False, provider_name=row.name, error=str(exc))

    async def list_routes(self) -> list[AITaskRoute]:
        return list(
            (await self._db.execute(select(AITaskRoute).order_by(AITaskRoute.task_type)))
            .scalars()
            .all()
        )

    async def upsert_route(
        self, task_type: TaskType, payload: AITaskRouteUpdateRequest
    ) -> AITaskRoute:
        primary = (
            await self._db.execute(
                select(AIProvider).where(AIProvider.id == payload.primary_provider_id)
            )
        ).scalar_one_or_none()
        if not primary:
            raise ValidationError("Primary AI provider does not exist.")
        if payload.fallback_provider_id:
            fallback = (
                await self._db.execute(
                    select(AIProvider).where(AIProvider.id == payload.fallback_provider_id)
                )
            ).scalar_one_or_none()
            if not fallback:
                raise ValidationError("Fallback AI provider does not exist.")

        route = (
            await self._db.execute(
                select(AITaskRoute).where(AITaskRoute.task_type == task_type.value)
            )
        ).scalar_one_or_none()
        if route is None:
            route = AITaskRoute(
                task_type=task_type.value,
                primary_provider_id=payload.primary_provider_id,
                primary_model=payload.primary_model,
                fallback_provider_id=payload.fallback_provider_id,
                fallback_model=payload.fallback_model,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
            )
            self._db.add(route)
        else:
            route.primary_provider_id = payload.primary_provider_id
            route.primary_model = payload.primary_model
            route.fallback_provider_id = payload.fallback_provider_id
            route.fallback_model = payload.fallback_model
            route.temperature = payload.temperature
            route.max_tokens = payload.max_tokens
        await self._db.flush()
        await self._db.refresh(route)
        return route

    async def get_scoring_weights(self) -> ScoringWeightsConfig:
        row = (
            await self._db.execute(
                select(SystemConfig).where(SystemConfig.key == SCORING_WEIGHTS_KEY)
            )
        ).scalar_one_or_none()
        if not row:
            return DEFAULT_SCORING_WEIGHTS
        return ScoringWeightsConfig.model_validate(row.value_json)

    async def set_scoring_weights(self, config: ScoringWeightsConfig) -> ScoringWeightsConfig:
        await self._upsert_system_config(
            key=SCORING_WEIGHTS_KEY,
            value_json=config.model_dump(),
            description="Configurable Bid/No-Bid criteria weights and minimum Go threshold",
        )
        return config

    async def get_commercial_settings(self) -> CommercialSettingsConfig:
        row = (
            await self._db.execute(
                select(SystemConfig).where(SystemConfig.key == COMMERCIAL_SETTINGS_KEY)
            )
        ).scalar_one_or_none()
        if not row:
            return DEFAULT_COMMERCIAL_SETTINGS
        return CommercialSettingsConfig.model_validate(row.value_json)

    async def set_commercial_settings(
        self, config: CommercialSettingsConfig
    ) -> CommercialSettingsConfig:
        await self._upsert_system_config(
            key=COMMERCIAL_SETTINGS_KEY,
            value_json=config.model_dump(),
            description="Currencies, FX defaults, tax profiles, and gross margin thresholds",
        )
        return config

    async def _upsert_system_config(
        self, *, key: str, value_json: dict[str, Any], description: str
    ) -> SystemConfig:
        row = (
            await self._db.execute(select(SystemConfig).where(SystemConfig.key == key))
        ).scalar_one_or_none()
        if row is None:
            row = SystemConfig(
                key=key, value_json=value_json, description=description, is_secret=False
            )
            self._db.add(row)
        else:
            row.value_json = value_json
            row.description = description
        await self._db.flush()
        return row
