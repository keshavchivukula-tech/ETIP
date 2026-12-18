"""Local JWT + Argon2id implementation of AuthProvider port."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt

from app.core.exceptions import AuthenticationError
from app.ports.auth import AuthenticatedUser, TokenPair

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError

    _ARGON2_AVAILABLE = True
except ImportError:  # pragma: no cover - runtime requires argon2-cffi
    PasswordHasher = None  # type: ignore[assignment,misc]
    VerifyMismatchError = Exception  # type: ignore[assignment,misc]
    _ARGON2_AVAILABLE = False


class LocalJWTAuthProvider:
    """Issues and validates JWT access/refresh tokens with Argon2id password hashing."""

    def __init__(
        self,
        secret_key: str,
        algorithm: str = "HS256",
        access_expire_minutes: int = 15,
        refresh_expire_days: int = 7,
    ) -> None:
        if not secret_key or len(secret_key) < 16:
            raise ValueError("JWT_SECRET_KEY must be at least 16 characters.")
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._access_expire_minutes = access_expire_minutes
        self._refresh_expire_days = refresh_expire_days
        self._hasher = (
            PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)
            if _ARGON2_AVAILABLE
            else None
        )

    def hash_password(self, plain_password: str) -> str:
        """Hash password using Argon2id."""
        if self._hasher is None:
            raise RuntimeError("argon2-cffi is required for password hashing.")
        if len(plain_password) < 10:
            raise ValueError("Password must be at least 10 characters.")
        return self._hasher.hash(plain_password)

    def verify_password(self, plain_password: str, password_hash: str) -> bool:
        """Verify plain password against stored Argon2id hash."""
        if self._hasher is None:
            raise RuntimeError("argon2-cffi is required for password verification.")
        try:
            return self._hasher.verify(password_hash, plain_password)
        except VerifyMismatchError:
            return False
        except Exception:
            return False

    def issue_tokens(self, user: AuthenticatedUser) -> TokenPair:
        """Issue signed access and refresh JWT tokens."""
        now = datetime.now(timezone.utc)
        access_exp = now + timedelta(minutes=self._access_expire_minutes)
        refresh_exp = now + timedelta(days=self._refresh_expire_days)

        access_payload: Dict[str, Any] = {
            "sub": str(user.user_id),
            "email": user.email,
            "full_name": user.full_name,
            "roles": list(user.roles),
            "type": "access",
            "jti": str(uuid.uuid4()),
            "iat": int(now.timestamp()),
            "exp": int(access_exp.timestamp()),
        }
        refresh_payload: Dict[str, Any] = {
            "sub": str(user.user_id),
            "type": "refresh",
            "jti": str(uuid.uuid4()),
            "iat": int(now.timestamp()),
            "exp": int(refresh_exp.timestamp()),
        }

        access_token = jwt.encode(access_payload, self._secret_key, algorithm=self._algorithm)
        refresh_token = jwt.encode(refresh_payload, self._secret_key, algorithm=self._algorithm)
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._access_expire_minutes * 60,
        )

    def decode_access_token(self, token: str) -> Dict[str, Any]:
        """Validate access token signature, expiry, and token type."""
        payload = self._decode(token)
        if payload.get("type") != "access":
            raise AuthenticationError("Invalid token type; access token required.")
        return payload

    def decode_refresh_token(self, token: str) -> Dict[str, Any]:
        """Validate refresh token signature, expiry, and token type."""
        payload = self._decode(token)
        if payload.get("type") != "refresh":
            raise AuthenticationError("Invalid token type; refresh token required.")
        return payload

    def _decode(self, token: str) -> Dict[str, Any]:
        try:
            decoded: Dict[str, Any] = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
            )
            return decoded
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError("Token has expired.") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Invalid authentication token.") from exc
