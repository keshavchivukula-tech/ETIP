"""Celery application configuration for ETIP background workers."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "etip",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.ingestion", "app.workers.ai_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.workers.ingestion.*": {"queue": "ingestion"},
        "app.workers.ai_tasks.*": {"queue": "ai_tasks"},
        "app.workers.exports.*": {"queue": "exports"},
    },
)


@celery_app.task(name="app.workers.health.ping")
def ping() -> str:
    """Lightweight worker liveness task."""
    return "pong"
