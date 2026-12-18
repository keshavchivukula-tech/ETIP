"""Business service for Module 16: Auth, User CRUD, and Role Assignment."""

from datetime import datetime, timezone
from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AuthenticationError,
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from app.modules.iam.models import Role, User, UserRole
from app.modules.iam.rbac import ROLE_DEFINITIONS, RoleCode
from app.modules.iam.schemas import UserCreateRequest, UserUpdateRequest
from app.ports.auth import AuthProvider, AuthenticatedUser, TokenPair


class IAMService:
    """Handles user authentication, role synchronization, and user lifecycle."""

    def __init__(self, db: AsyncSession, auth_provider: AuthProvider) -> None:
        self._db = db
        self._auth = auth_provider

    async def authenticate(self, email: str, password: str) -> tuple[User, TokenPair]:
        stmt = select(User).where(User.email == email.lower().strip())
        user = (await self._db.execute(stmt)).scalar_one_or_none()
        if not user or not self._auth.verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        if not user.is_active:
            raise AuthenticationError("User account is deactivated. Contact an Administrator.")

        user.last_login_at = datetime.now(timezone.utc)
        await self._db.flush()

        tokens = self._auth.issue_tokens(
            AuthenticatedUser(
                user_id=user.id,
                email=user.email,
                full_name=user.full_name,
                roles=user.role_codes,
                is_active=user.is_active,
            )
        )
        return user, tokens

    async def refresh_session(self, refresh_token: str) -> tuple[User, TokenPair]:
        payload = self._auth.decode_refresh_token(refresh_token)
        user_id = UUID(str(payload["sub"]))
        user = await self.get_user_by_id(user_id)
        if not user.is_active:
            raise AuthenticationError("User account is deactivated.")
        tokens = self._auth.issue_tokens(
            AuthenticatedUser(
                user_id=user.id,
                email=user.email,
                full_name=user.full_name,
                roles=user.role_codes,
                is_active=user.is_active,
            )
        )
        return user, tokens

    async def get_user_by_id(self, user_id: UUID) -> User:
        user = (await self._db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ResourceNotFoundError("User", user_id)
        return user

    async def list_users(self) -> List[User]:
        stmt = select(User).order_by(User.created_at.desc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def create_user(self, payload: UserCreateRequest) -> User:
        normalized_email = payload.email.lower().strip()
        existing = (
            await self._db.execute(select(User).where(User.email == normalized_email))
        ).scalar_one_or_none()
        if existing:
            raise ConflictError(f"User with email '{normalized_email}' already exists.")

        roles = await self._fetch_roles_by_codes([r.value for r in payload.roles])
        user = User(
            email=normalized_email,
            full_name=payload.full_name.strip(),
            password_hash=self._auth.hash_password(payload.password),
            is_active=True,
        )
        self._db.add(user)
        await self._db.flush()

        for role in roles:
            self._db.add(UserRole(user_id=user.id, role_id=role.id))
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def update_user(self, user_id: UUID, payload: UserUpdateRequest) -> User:
        user = await self.get_user_by_id(user_id)
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.is_active is not None:
            user.is_active = payload.is_active
        if payload.reset_password is not None:
            user.password_hash = self._auth.hash_password(payload.reset_password)
        if payload.roles is not None:
            roles = await self._fetch_roles_by_codes([r.value for r in payload.roles])
            user.role_links.clear()
            await self._db.flush()
            for role in roles:
                user.role_links.append(UserRole(user_id=user.id, role_id=role.id))

        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def ensure_roles_seeded(self) -> List[Role]:
        """Idempotently ensure all 6 system roles exist in PostgreSQL."""
        existing = {
            r.code: r for r in (await self._db.execute(select(Role))).scalars().all()
        }
        created: List[Role] = []
        for code, description in ROLE_DEFINITIONS.items():
            if code.value not in existing:
                role = Role(
                    code=code.value,
                    name=code.value.replace("_", " ").title(),
                    description=description,
                )
                self._db.add(role)
                created.append(role)
        await self._db.flush()
        return list((await self._db.execute(select(Role).order_by(Role.code))).scalars().all())

    async def _fetch_roles_by_codes(self, codes: List[str]) -> List[Role]:
        unique_codes = list(dict.fromkeys(codes))
        roles = list(
            (await self._db.execute(select(Role).where(Role.code.in_(unique_codes)))).scalars().all()
        )
        if len(roles) != len(unique_codes):
            found = {r.code for r in roles}
            missing = [c for c in unique_codes if c not in found]
            raise ValidationError(f"Unknown or unseeded roles: {missing}")
        return roles
