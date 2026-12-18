"""FastAPI routers for Module 16: Authentication and User/Role Management."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.auth.local_jwt_auth import LocalJWTAuthProvider
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, ETIPException
from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import (
    bearer_scheme,
    get_auth_provider,
    get_current_user,
    get_redis,
    require_roles,
)
from app.modules.iam.rbac import RoleCode, resolve_permissions
from app.modules.iam.schemas import (
    LoginRequest,
    RoleInfoResponse,
    TokenResponse,
    UserCreateRequest,
    UserProfileResponse,
    UserSummaryResponse,
    UserUpdateRequest,
)
from app.modules.iam.service import IAMService
from app.ports.auth import AuthenticatedUser

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["Users & Roles"])

REFRESH_COOKIE_NAME = "etip_refresh_token"


async def _enforce_login_rate_limit(redis: Optional[Redis], key: str) -> None:
    if redis is None:
        return
    attempts = await redis.incr(key)
    if attempts == 1:
        await redis.expire(key, 900)  # 15-minute window
    if attempts > 10:
        raise ETIPException(
            code="RATE_LIMITED",
            message="Too many failed login attempts. Please retry in 15 minutes.",
            status_code=429,
        )


@auth_router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
    settings: Settings = Depends(get_settings),
    redis: Optional[Redis] = Depends(get_redis),
) -> TokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"auth:ratelimit:{client_ip}:{payload.email.lower()}"
    await _enforce_login_rate_limit(redis, rate_key)

    service = IAMService(db, auth_provider)
    audit = AuditService(db)
    try:
        user, tokens = await service.authenticate(payload.email, payload.password)
    except AuthenticationError:
        await audit.record(
            actor_user_id=None,
            actor_roles=[],
            action="AUTH_LOGIN_FAILED",
            entity_type="user",
            entity_id=payload.email.lower(),
            ip_address=client_ip,
        )
        await db.commit()
        raise

    if redis is not None:
        await redis.delete(rate_key)

    await audit.record(
        actor_user_id=user.id,
        actor_roles=user.role_codes,
        action="AUTH_LOGIN_SUCCESS",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=client_ip,
    )
    await db.commit()

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=tokens.refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=f"{settings.API_V1_PREFIX}/auth",
    )
    return TokenResponse(
        access_token=tokens.access_token,
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
    )


@auth_router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    etip_refresh_token: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    if not etip_refresh_token:
        raise AuthenticationError("Refresh cookie missing.")
    service = IAMService(db, auth_provider)
    _, tokens = await service.refresh_session(etip_refresh_token)
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=tokens.refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=f"{settings.API_V1_PREFIX}/auth",
    )
    return TokenResponse(
        access_token=tokens.access_token,
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
    )


@auth_router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    current_user: AuthenticatedUser = Depends(get_current_user),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    redis: Optional[Redis] = Depends(get_redis),
) -> dict:
    if credentials and redis is not None:
        payload = auth_provider.decode_access_token(credentials.credentials)
        jti = payload.get("jti")
        if jti:
            await redis.setex(
                f"jwt:blacklist:{jti}",
                settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "1",
            )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="AUTH_LOGOUT",
        entity_type="user",
        entity_id=str(current_user.user_id),
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    response.delete_cookie(REFRESH_COOKIE_NAME, path=f"{settings.API_V1_PREFIX}/auth")
    return {"status": "logged_out"}


@auth_router.get("/me", response_model=UserProfileResponse)
async def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
) -> UserProfileResponse:
    user = await IAMService(db, auth_provider).get_user_by_id(current_user.user_id)
    perms = sorted(p.value for p in resolve_permissions(user.role_codes))
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=user.role_codes,
        permissions=perms,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
    )


@users_router.get("", response_model=List[UserSummaryResponse])
async def list_users(
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
) -> List[UserSummaryResponse]:
    users = await IAMService(db, auth_provider).list_users()
    return [
        UserSummaryResponse(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            roles=u.role_codes,
            is_active=u.is_active,
            last_login_at=u.last_login_at,
            created_at=u.created_at,
        )
        for u in users
    ]


@users_router.get("/roles", response_model=List[RoleInfoResponse])
async def list_roles(
    _: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
) -> List[RoleInfoResponse]:
    roles = await IAMService(db, auth_provider).ensure_roles_seeded()
    await db.commit()
    return [RoleInfoResponse(code=r.code, name=r.name, description=r.description) for r in roles]


@users_router.post("", response_model=UserSummaryResponse, status_code=201)
async def create_user(
    payload: UserCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
) -> UserSummaryResponse:
    service = IAMService(db, auth_provider)
    created = await service.create_user(payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="USER_CREATED",
        entity_type="user",
        entity_id=str(created.id),
        after_json={"email": created.email, "full_name": created.full_name, "roles": created.role_codes},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return UserSummaryResponse(
        id=created.id,
        email=created.email,
        full_name=created.full_name,
        roles=created.role_codes,
        is_active=created.is_active,
        last_login_at=created.last_login_at,
        created_at=created.created_at,
    )


@users_router.patch("/{user_id}", response_model=UserSummaryResponse)
async def update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(RoleCode.ADMIN)),
    db: AsyncSession = Depends(get_db),
    auth_provider: LocalJWTAuthProvider = Depends(get_auth_provider),
) -> UserSummaryResponse:
    service = IAMService(db, auth_provider)
    existing = await service.get_user_by_id(user_id)
    before = {
        "full_name": existing.full_name,
        "is_active": existing.is_active,
        "roles": existing.role_codes,
    }
    updated = await service.update_user(user_id, payload)
    after = {
        "full_name": updated.full_name,
        "is_active": updated.is_active,
        "roles": updated.role_codes,
        "password_reset": payload.reset_password is not None,
    }
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=str(updated.id),
        before_json=before,
        after_json=after,
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return UserSummaryResponse(
        id=updated.id,
        email=updated.email,
        full_name=updated.full_name,
        roles=updated.role_codes,
        is_active=updated.is_active,
        last_login_at=updated.last_login_at,
        created_at=updated.created_at,
    )
