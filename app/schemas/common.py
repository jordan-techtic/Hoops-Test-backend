"""Shared API response envelopes and OpenAPI error examples."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorBody(BaseModel):
    """Machine-readable error payload."""

    code: str = Field(
        ...,
        description="Stable error code for clients (e.g. UNAUTHORIZED, VALIDATION_ERROR)",
        examples=["VALIDATION_ERROR"],
    )
    details: Any = Field(
        default=None,
        description="Optional structured details (e.g. field errors or conflict context)",
    )


class ErrorResponse(BaseModel):
    """Standard error envelope returned by global exception handlers."""

    success: bool = Field(default=False, description="Always false for errors")
    message: str = Field(..., description="UI-safe human-readable message")
    detail: str | None = Field(
        default=None,
        description="Duplicate of message for ticket-compatible clients expecting `detail`",
    )
    error: ErrorBody
    errors: list[dict[str, Any]] | None = Field(
        default=None,
        description="Field-level validation errors when HTTP status is 422",
    )


class SuccessResponse(BaseModel, Generic[T]):
    """Standard success envelope."""

    success: bool = Field(default=True, description="Always true for success")
    message: str = Field(..., description="Human-readable summary")
    data: T


def _error_example(message: str, code: str, details: Any = None, errors: Any = None) -> dict:
    """Build a realistic error JSON example for OpenAPI response documentation."""
    payload: dict[str, Any] = {
        "success": False,
        "message": message,
        "detail": message,
        "error": {"code": code, "details": details},
    }
    if errors is not None:
        payload["errors"] = errors
    return payload


def openapi_error_response(
    description: str,
    *,
    code: str,
    message: str,
    details: Any = None,
    errors: Any = None,
) -> dict:
    """FastAPI `responses` entry with ErrorResponse schema and example."""
    return {
        "description": description,
        "model": ErrorResponse,
        "content": {
            "application/json": {
                "example": _error_example(message, code, details=details, errors=errors),
            }
        },
    }


OPENAPI_ERRORS_AUTH = {
    401: openapi_error_response(
        "Missing or invalid Bearer JWT",
        code="UNAUTHORIZED",
        message="Authentication required.",
    ),
    403: openapi_error_response(
        "Authenticated user lacks super-admin role",
        code="FORBIDDEN",
        message="You do not have permission to perform this action.",
    ),
    404: openapi_error_response(
        "Resource not found",
        code="NOT_FOUND",
        message="Resource not found.",
    ),
    409: openapi_error_response(
        "Conflict with existing data (e.g. duplicate organisation name)",
        code="CONFLICT",
        message="Organisation name already exists.",
        details={"field": "name"},
    ),
    422: openapi_error_response(
        "Validation error",
        code="VALIDATION_ERROR",
        message="Invalid input",
        errors=[
            {
                "loc": ["body", "email"],
                "msg": "value is not a valid email address",
                "type": "value_error",
            }
        ],
    ),
    500: openapi_error_response(
        "Unexpected server error",
        code="INTERNAL_ERROR",
        message="An unexpected error occurred.",
    ),
}


OPENAPI_ERRORS_PUBLIC = {
    422: OPENAPI_ERRORS_AUTH[422],
    500: OPENAPI_ERRORS_AUTH[500],
    503: openapi_error_response(
        "Third-party integration not configured",
        code="INTEGRATION_NOT_CONFIGURED",
        message="SendGrid integration is not configured.",
    ),
}


OPENAPI_ERRORS_SYNC = {
    401: OPENAPI_ERRORS_AUTH[401],
    500: OPENAPI_ERRORS_AUTH[500],
    503: OPENAPI_ERRORS_PUBLIC[503],
}