"""HTTP-oriented application exceptions."""

from typing import Any


class AppHTTPException(Exception):
    """Base exception mapped to JSON error responses."""

    def __init__(
        self,
        *,
        status_code: int,
        message: str,
        code: str,
        details: Any = None,
    ) -> None:
        """Initialize with HTTP status and stable error code."""
        self.status_code = status_code
        self.message = message
        self.code = code
        self.details = details
        super().__init__(message)


class IntegrationNotConfiguredError(AppHTTPException):
    """Raised when a third-party integration lacks required configuration."""

    def __init__(self, integration: str, details: Any = None) -> None:
        """Build a 503 response for missing integration credentials."""
        super().__init__(
            status_code=503,
            message=f"{integration} is not configured.",
            code="INTEGRATION_NOT_CONFIGURED",
            details=details,
        )


class UnauthorizedError(AppHTTPException):
    """Raised when authentication is required or invalid."""

    def __init__(self, message: str = "Authentication required.") -> None:
        """Build a 401 response."""
        super().__init__(
            status_code=401,
            message=message,
            code="UNAUTHORIZED",
            details=None,
        )


class ForbiddenError(AppHTTPException):
    """Raised when the caller lacks permission."""

    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        """Build a 403 response."""
        super().__init__(
            status_code=403,
            message=message,
            code="FORBIDDEN",
            details=None,
        )


class NotFoundError(AppHTTPException):
    """Raised when a resource is not found."""

    def __init__(self, message: str = "Resource not found.") -> None:
        """Build a 404 response."""
        super().__init__(
            status_code=404,
            message=message,
            code="NOT_FOUND",
            details=None,
        )


class ConflictError(AppHTTPException):
    """Raised on conflicting state such as duplicate unique values."""

    def __init__(
        self,
        message: str = "A conflict occurred with the current state.",
        *,
        details: Any = None,
    ) -> None:
        """Build a 409 response."""
        super().__init__(
            status_code=409,
            message=message,
            code="CONFLICT",
            details=details,
        )