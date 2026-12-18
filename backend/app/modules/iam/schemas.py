"""Pydantic schemas for Module 16: Authentication & User/Role Management."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.modules.iam.rbac import RoleCode


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserProfileResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    roles: List[str]
    permissions: List[str]
    is_active: bool
    last_login_at: Optional[datetime] = None


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=10, max_length=256)
    roles: List[RoleCode] = Field(min_length=1)


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    is_active: Optional[bool] = None
    roles: Optional[List[RoleCode]] = Field(default=None, min_length=1)
    reset_password: Optional[str] = Field(default=None, min_length=10, max_length=256)


class UserSummaryResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    roles: List[str]
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class RoleInfoResponse(BaseModel):
    code: str
    name: str
    description: str
