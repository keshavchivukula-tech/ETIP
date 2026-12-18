"""Pure-Python audit payload sanitization helpers to prevent secret leakage in logs."""

from typing import Any, Dict

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "reset_password",
        "api_key",
        "encrypted_api_key",
        "secret",
        "secret_key",
        "access_token",
        "refresh_token",
        "authorization",
    }
)


def sanitize_audit_payload(payload: Any) -> Any:
    """Recursively redact sensitive fields from audit before/after JSON snapshots."""
    if payload is None:
        return None
    if isinstance(payload, dict):
        sanitized: Dict[str, Any] = {}
        for key, value in payload.items():
            if str(key).lower() in SENSITIVE_KEYS:
                sanitized[key] = "***REDACTED***"
            else:
                sanitized[key] = sanitize_audit_payload(value)
        return sanitized
    if isinstance(payload, list):
        return [sanitize_audit_payload(item) for item in payload]
    return payload
