"""ORM models for Module 17: AI Providers, Task Routing, and System Configuration."""

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AIProvider(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_providers"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    provider_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # OPENAI | ANTHROPIC | GEMINI | OLLAMA | OPENAI_COMPATIBLE
    base_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    encrypted_api_key: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_local: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    models_json: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)


class AITaskRoute(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_task_routes"

    task_type: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )  # EXTRACTION | RISK_ANALYSIS | CAPABILITY_MATCH | PROPOSAL_DRAFT | EMBEDDING
    primary_provider_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_providers.id", ondelete="RESTRICT"), nullable=False
    )
    primary_model: Mapped[str] = mapped_column(String(120), nullable=False)
    fallback_provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_providers.id", ondelete="SET NULL"), nullable=True
    )
    fallback_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    temperature: Mapped[float] = mapped_column(Float, default=0.1, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=2048, nullable=False)


class SystemConfig(Base, TimestampMixin):
    __tablename__ = "system_configs"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
