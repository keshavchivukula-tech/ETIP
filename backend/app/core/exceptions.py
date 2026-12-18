"""Domain and application exception hierarchy with unified API error codes."""

from typing import Any, Dict, Optional


class ETIPException(Exception):
    """Base exception for all controlled domain/application errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class AuthenticationError(ETIPException):
    def __init__(self, message: str = "Invalid credentials or expired session.") -> None:
        super().__init__(code="AUTHENTICATION_FAILED", message=message, status_code=401)


class AuthorizationError(ETIPException):
    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(code="FORBIDDEN", message=message, status_code=403)


class ResourceNotFoundError(ETIPException):
    def __init__(self, entity: str, identifier: Any) -> None:
        super().__init__(
            code="NOT_FOUND",
            message=f"{entity} '{identifier}' was not found.",
            status_code=404,
            details={"entity": entity, "id": str(identifier)},
        )


class ConflictError(ETIPException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code="CONFLICT", message=message, status_code=409, details=details)


class PolicyViolationError(ETIPException):
    def __init__(self, code: str, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code=code, message=message, status_code=422, details=details)


class ValidationError(ETIPException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code="VALIDATION_ERROR", message=message, status_code=422, details=details)
