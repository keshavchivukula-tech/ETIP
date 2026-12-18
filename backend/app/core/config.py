"""Application settings loaded strictly from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized ETIP configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    APP_NAME: str = "ETIP"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Security & Cryptography
    JWT_SECRET_KEY: str = "dev-insecure-change-me-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    APP_ENCRYPTION_KEY: str = ""
    COOKIE_SECURE: bool = False

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://etip:etip@localhost:5432/etip"
    DATABASE_URL_SYNC: str = "postgresql+psycopg://etip:etip@localhost:5432/etip"

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Qdrant
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""

    # S3 / MinIO
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_BUCKET_NAME: str = "etip-storage"
    S3_ACCESS_KEY: str = "etipminio"
    S3_SECRET_KEY: str = "etipminio_secret_dev"

    # AI Defaults
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    DEFAULT_EMBEDDING_MODEL: str = "nomic-embed-text"
    MAX_UPLOAD_MB: int = 100

    # Bootstrap Admin
    BOOTSTRAP_ADMIN_EMAIL: str = "admin@espirit.local"
    BOOTSTRAP_ADMIN_NAME: str = "ETIP Administrator"
    BOOTSTRAP_ADMIN_PASSWORD: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, value: object) -> List[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item) for item in value]
        return ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
