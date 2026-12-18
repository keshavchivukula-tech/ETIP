"""Pydantic schemas for Module 17: AI Providers, Task Routing & System Config."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ProviderType(str, Enum):
    OPENAI = "OPENAI"
    ANTHROPIC = "ANTHROPIC"
    GEMINI = "GEMINI"
    OLLAMA = "OLLAMA"
    OPENAI_COMPATIBLE = "OPENAI_COMPATIBLE"


class TaskType(str, Enum):
    EXTRACTION = "EXTRACTION"
    RISK_ANALYSIS = "RISK_ANALYSIS"
    CAPABILITY_MATCH = "CAPABILITY_MATCH"
    PROPOSAL_DRAFT = "PROPOSAL_DRAFT"
    EMBEDDING = "EMBEDDING"


class AIProviderCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    provider_type: ProviderType
    base_url: str = Field(default="", max_length=500)
    api_key: str = Field(default="", max_length=500)
    is_local: bool = False
    is_active: bool = True
    models: List[str] = Field(default_factory=list)


class AIProviderUpdateRequest(BaseModel):
    base_url: Optional[str] = Field(default=None, max_length=500)
    api_key: Optional[str] = Field(default=None, max_length=500)
    is_local: Optional[bool] = None
    is_active: Optional[bool] = None
    models: Optional[List[str]] = None


class AIProviderResponse(BaseModel):
    id: UUID
    name: str
    provider_type: str
    base_url: str
    api_key_masked: str
    is_local: bool
    is_active: bool
    models: List[str]
    updated_at: datetime


class AIProviderTestResponse(BaseModel):
    ok: bool
    provider_name: str
    discovered_models: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class AITaskRouteUpdateRequest(BaseModel):
    primary_provider_id: UUID
    primary_model: str = Field(min_length=1, max_length=120)
    fallback_provider_id: Optional[UUID] = None
    fallback_model: Optional[str] = Field(default=None, max_length=120)
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    max_tokens: int = Field(default=2048, ge=128, le=32768)


class AITaskRouteResponse(BaseModel):
    task_type: str
    primary_provider_id: UUID
    primary_model: str
    fallback_provider_id: Optional[UUID]
    fallback_model: Optional[str]
    temperature: float
    max_tokens: int


class ScoringCriterion(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=120)
    weight_pct: float = Field(gt=0, le=100)
    description: str = ""


class ScoringWeightsConfig(BaseModel):
    criteria: List[ScoringCriterion] = Field(min_length=1)
    min_go_score: float = Field(default=65.0, ge=0, le=100)

    @model_validator(mode="after")
    def validate_total_weight(self) -> "ScoringWeightsConfig":
        total = round(sum(c.weight_pct for c in self.criteria), 4)
        if abs(total - 100.0) > 0.01:
            raise ValueError(f"Scoring criterion weights must sum to 100.0% (got {total}%).")
        return self


class TaxProfile(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=100)
    rate_pct: float = Field(ge=0, le=100)


class CommercialSettingsConfig(BaseModel):
    base_currency: str = Field(default="INR", min_length=3, max_length=3)
    supported_currencies: List[str] = Field(default_factory=lambda: ["INR", "USD", "EUR", "GBP"])
    fx_rates_to_base: Dict[str, float] = Field(
        default_factory=lambda: {"INR": 1.0, "USD": 84.0, "EUR": 91.0, "GBP": 106.0}
    )
    min_margin_pct: float = Field(default=20.0, ge=0, le=95)
    default_overhead_pct: float = Field(default=10.0, ge=0, le=100)
    default_contingency_pct: float = Field(default=5.0, ge=0, le=100)
    tax_profiles: List[TaxProfile] = Field(
        default_factory=lambda: [
            TaxProfile(code="GST_18", name="GST 18%", rate_pct=18.0),
            TaxProfile(code="EXPORT_ZERO", name="Zero-Rated Export", rate_pct=0.0),
        ]
    )
