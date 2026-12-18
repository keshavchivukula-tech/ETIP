"""Idempotent database seed script for roles, default configs, and bootstrap admin."""

import asyncio
import logging

from sqlalchemy import select

from app.adapters.auth.local_jwt_auth import LocalJWTAuthProvider
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import AsyncSessionLocal
from app.modules.config.service import (
    DEFAULT_COMMERCIAL_SETTINGS,
    DEFAULT_SCORING_WEIGHTS,
    ConfigService,
)
from app.modules.iam.models import User
from app.modules.iam.rbac import RoleCode
from app.modules.iam.schemas import UserCreateRequest
from app.modules.iam.service import IAMService

logger = logging.getLogger(__name__)


async def run_seed() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    auth_provider = LocalJWTAuthProvider(
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        access_expire_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        refresh_expire_days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS,
    )

    async with AsyncSessionLocal() as db:
        iam = IAMService(db, auth_provider)
        await iam.ensure_roles_seeded()
        logger.info("System roles verified/seeded.")

        cfg = ConfigService(db, settings)
        await cfg.set_scoring_weights(DEFAULT_SCORING_WEIGHTS)
        await cfg.set_commercial_settings(DEFAULT_COMMERCIAL_SETTINGS)
        logger.info("Default scoring weights and commercial settings seeded.")

        if settings.BOOTSTRAP_ADMIN_EMAIL and settings.BOOTSTRAP_ADMIN_PASSWORD:
            existing = (
                await db.execute(
                    select(User).where(User.email == settings.BOOTSTRAP_ADMIN_EMAIL.lower())
                )
            ).scalar_one_or_none()
            if existing is None:
                await iam.create_user(
                    UserCreateRequest(
                        email=settings.BOOTSTRAP_ADMIN_EMAIL,
                        full_name=settings.BOOTSTRAP_ADMIN_NAME,
                        password=settings.BOOTSTRAP_ADMIN_PASSWORD,
                        roles=[RoleCode.ADMIN],
                    )
                )
                logger.info("Bootstrap admin user created: %s", settings.BOOTSTRAP_ADMIN_EMAIL)
        await db.commit()


if __name__ == "__main__":
    asyncio.run(run_seed())
