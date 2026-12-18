"""FastAPI dependencies for authentication, Redis token revocation, and RBAC enforcement."""

from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.auth.local_jwt_auth import LocalJWTAuthProvider
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.db.session import get_db
from app.modules.iam.rbac import Permission, RoleCode, has_any_role, has_permission
from app.modules.iam.service import IAMService
from app.ports.auth import AuthenticatedUser

bearer_scheme = HTTPBearer(auto_error=False)


def get_auth_provider(settings: Settings = Depends(get_settings)) -> LocalJWTAuthProvider:
    return LocalJWTAuthProvider(
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        access_expire_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        refresh_expire_days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS,
    )


async def get_redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis", None)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
    db: AsyncSession = Depends(get_db),
    redis: Redis | None = Depends(get_redis),
) -> AuthenticatedUser:
    """Validate Bearer JWT, check Redis blacklist, and return active user claims."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer authentication token.")

    payload = auth_provider.decode_access_token(credentials.credentials)
    jti = payload.get("jti")
    if redis is not None and jti:
        revoked = await redis.get(f"jwt:blacklist:{jti}")
        if revoked:
            raise AuthenticationError("Session token has been revoked.")

    user_id = UUID(str(payload["sub"]))
    service = IAMService(db, auth_provider)
    user = await service.get_user_by_id(user_id)
    if not user.is_active:
        raise AuthenticationError("User account is deactivated.")

    return AuthenticatedUser(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=user.role_codes,
        is_active=user.is_active,
    )


def require_roles(
    *allowed_roles: RoleCode,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedUser]]:
    """Dependency requiring the authenticated user to hold at least one allowed role."""

    async def _dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if not has_any_role(current_user.roles, allowed_roles):
            raise AuthorizationError(f"Requires one of roles: {[r.value for r in allowed_roles]}")
        return current_user

    return _dependency


def require_permission(
    permission: Permission,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedUser]]:
    """Dependency requiring the authenticated user's roles to grant the specified permission."""

    async def _dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if not has_permission(current_user.roles, permission):
            raise AuthorizationError(f"Missing required permission: {permission.value}")
        return current_user

    return _dependency
