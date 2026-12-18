"""Envelope encryption helpers for sensitive provider credentials."""

import base64
import hashlib
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken


class SecretCipher:
    """Encrypts and decrypts application secrets using Fernet (AES-128-CBC + HMAC-SHA256)."""

    def __init__(self, key: str) -> None:
        if not key:
            raise ValueError("APP_ENCRYPTION_KEY must be configured and non-empty.")
        raw = key.encode("utf-8")
        try:
            self._fernet = Fernet(raw)
        except Exception:
            # Derive a valid 32-byte URL-safe base64 Fernet key deterministically from passphrase
            digest = hashlib.sha256(raw).digest()
            self._fernet = Fernet(base64.urlsafe_b64encode(digest))

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plaintext secret into a UTF-8 Fernet token."""
        if not plaintext:
            return ""
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a stored Fernet token back into plaintext."""
        if not ciphertext:
            return ""
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise ValueError("Unable to decrypt stored secret: invalid key or corrupted token.") from exc


def mask_secret(secret: Optional[str], visible_tail: int = 4) -> str:
    """Return a masked representation such as '****1234' for API responses and audit logs."""
    if not secret:
        return ""
    if len(secret) <= visible_tail:
        return "*" * len(secret)
    return f"****{secret[-visible_tail:]}"
