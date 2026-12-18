"""Pydantic schemas for Module 16: Authentication & User/Role Management."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.modules.iam.rbac import RoleCode


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int


class UserProfileResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    roles: list[str]
    permissions: list[str]
    is_active: bool
    last_login_at: datetime | None = None


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=10, max_length=256)
    roles: list[RoleCode] = Field(min_length=1)


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    is_active: bool | None = None
    roles: list[RoleCode] | None = Field(default=None, min_length=1)
    reset_password: str | None = Field(default=None, min_length=10, max_length=256)


class UserSummaryResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    roles: list[str]
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime


class RoleInfoResponse(BaseModel):
    code: str
    name: str
    description: str
