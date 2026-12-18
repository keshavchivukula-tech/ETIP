"""Policy-enforcing LLM Gateway supporting LOCAL_ONLY vs COMMERCIAL_ALLOWED routing."""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

from app.core.exceptions import PolicyViolationError
from app.ports.llm import LLMMessage, LLMProvider, LLMResponse


class AIPolicy(str, Enum):
    LOCAL_ONLY = "LOCAL_ONLY"
    COMMERCIAL_ALLOWED = "COMMERCIAL_ALLOWED"


@dataclass(frozen=True)
class RouteSelection:
    provider: LLMProvider
    model: str
    fallback_provider: Optional[LLMProvider] = None
    fallback_model: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 2048


class LLMGateway:
    """Routes LLM calls while enforcing tender data-residency policies."""

    @staticmethod
    def validate_provider_for_policy(provider: LLMProvider, ai_policy: AIPolicy) -> None:
        """Hard-block commercial cloud providers when tender policy requires LOCAL_ONLY."""
        if ai_policy == AIPolicy.LOCAL_ONLY and not provider.is_local:
            raise PolicyViolationError(
                code="AI_POLICY_LOCAL_ONLY_VIOLATION",
                message=(
                    f"Tender AI policy is LOCAL_ONLY; commercial provider "
                    f"'{provider.provider_name}' is blocked."
                ),
                details={"provider": provider.provider_name, "ai_policy": ai_policy.value},
            )

    async def execute(
        self,
        *,
        route: RouteSelection,
        ai_policy: AIPolicy,
        messages: List[LLMMessage],
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        """Execute LLM call with policy check and optional policy-safe fallback."""
        self.validate_provider_for_policy(route.provider, ai_policy)
        try:
            return await route.provider.generate(
                messages=messages,
                model=route.model,
                temperature=route.temperature,
                max_tokens=route.max_tokens,
                json_schema=json_schema,
            )
        except Exception:
            if route.fallback_provider is None or not route.fallback_model:
                raise
            # Critical: fallback must ALSO obey tender ai_policy (never leak LOCAL_ONLY to cloud)
            self.validate_provider_for_policy(route.fallback_provider, ai_policy)
            return await route.fallback_provider.generate(
                messages=messages,
                model=route.fallback_model,
                temperature=route.temperature,
                max_tokens=route.max_tokens,
                json_schema=json_schema,
            )
