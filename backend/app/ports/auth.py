"""Authentication provider port definitions."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: UUID
    email: str
    full_name: str
    roles: list[str]
    is_active: bool


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int = 900


class AuthProvider(Protocol):
    """Port allowing local JWT auth or future OIDC/SSO providers."""

    def hash_password(self, plain_password: str) -> str: ...

    def verify_password(self, plain_password: str, password_hash: str) -> bool: ...

    def issue_tokens(self, user: AuthenticatedUser) -> TokenPair: ...

    def decode_access_token(self, token: str) -> dict: ...

    def decode_refresh_token(self, token: str) -> dict: ...
