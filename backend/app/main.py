"""FastAPI application factory and health/readiness endpoints."""

import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app.core.config import get_settings
from app.core.exceptions import ETIPException
from app.core.logging import configure_logging, correlation_id_ctx
from app.db.session import AsyncSessionLocal
from app.modules.analysis.router import analysis_router
from app.modules.approval.router import approval_router
from app.modules.audit.router import audit_router
from app.modules.commercial.router import commercial_router
from app.modules.config.router import config_router
from app.modules.iam.router import auth_router, users_router
from app.modules.knowledge.router import knowledge_router
from app.modules.matching.router import matching_router
from app.modules.proposal.router import proposal_router
from app.modules.reporting.router import reporting_router
from app.modules.submission.router import submission_router
from app.modules.tenders.router import jobs_router, tenders_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    app.state.redis = redis_client
    try:
        yield
    finally:
        await redis_client.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ETIP – Espirit Tender Intelligence Platform API",
        version="0.1.0",
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url=f"{settings.API_V1_PREFIX}/docs",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_correlation_id(request: Request, call_next):
        cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        token = correlation_id_ctx.set(cid)
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = cid
            return response
        finally:
            correlation_id_ctx.reset(token)

    @app.exception_handler(ETIPException)
    async def etip_exception_handler(request: Request, exc: ETIPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "correlation_id": correlation_id_ctx.get(),
                }
            },
        )

    @app.get(f"{settings.API_V1_PREFIX}/health/live", tags=["Health"])
    async def health_live() -> dict:
        return {"status": "ok", "service": settings.APP_NAME}

    @app.get(f"{settings.API_V1_PREFIX}/health/ready", tags=["Health"])
    async def health_ready(request: Request) -> JSONResponse:
        checks = {"postgres": False, "redis": False, "qdrant": False}
        try:
            async with AsyncSessionLocal() as db:
                await db.execute(text("SELECT 1"))
            checks["postgres"] = True
        except Exception:
            checks["postgres"] = False

        try:
            redis: Redis = request.app.state.redis
            await redis.ping()
            checks["redis"] = True
        except Exception:
            checks["redis"] = False

        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{settings.QDRANT_URL.rstrip('/')}/readyz")
                checks["qdrant"] = resp.status_code == 200
        except Exception:
            checks["qdrant"] = False

        all_ok = all(checks.values())
        return JSONResponse(
            status_code=200 if all_ok else 503,
            content={"status": "ready" if all_ok else "degraded", "checks": checks},
        )

    app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
    app.include_router(users_router, prefix=settings.API_V1_PREFIX)
    app.include_router(audit_router, prefix=settings.API_V1_PREFIX)
    app.include_router(config_router, prefix=settings.API_V1_PREFIX)
    app.include_router(knowledge_router, prefix=settings.API_V1_PREFIX)
    app.include_router(tenders_router, prefix=settings.API_V1_PREFIX)
    app.include_router(analysis_router, prefix=settings.API_V1_PREFIX)
    app.include_router(matching_router, prefix=settings.API_V1_PREFIX)
    app.include_router(proposal_router, prefix=settings.API_V1_PREFIX)
    app.include_router(commercial_router, prefix=settings.API_V1_PREFIX)
    app.include_router(approval_router, prefix=settings.API_V1_PREFIX)
    app.include_router(submission_router, prefix=settings.API_V1_PREFIX)
    app.include_router(reporting_router, prefix=settings.API_V1_PREFIX)
    app.include_router(jobs_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_app()
