"""Standard success response envelope."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class SuccessResponse(BaseModel, Generic[T]):
    """Frontend-friendly success payload."""

    success: bool = Field(default=True, description="Always true for successful responses")
    message: str = Field(description="Human-readable summary for UI toasts", examples=["OK"])
    error: str | None = Field(
        default=None,
        description="Null on success; present on error responses for uniform mobile parsing",
    )
    data: T = Field(description="Response payload")


class ErrorBody(BaseModel):
    """Nested error details for documented OpenAPI error schemas."""

    code: str = Field(description="Stable machine-readable error code", examples=["NOT_FOUND"])
    details: Any | None = Field(default=None, description="Optional structured details")