"""Provider-agnostic LLM port definitions."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol


@dataclass(frozen=True)
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass(frozen=True)
class LLMResponse:
    content: str
    model: str
    provider_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    estimated_cost_usd: float = 0.0
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


class LLMProvider(Protocol):
    """Port implemented by all commercial and local LLM adapters."""

    is_local: bool
    provider_name: str

    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse: ...

    async def health_check(self) -> Dict[str, Any]: ...
