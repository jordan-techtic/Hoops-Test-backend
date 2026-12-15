"""Shared API response envelopes."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorBody(BaseModel):
    """Machine-readable error payload."""

    code: str = Field(..., description="Stable error code for clients", examples=["VALIDATION_ERROR"])
    details: Any = Field(
        default=None,
        description="Optional structured details (e.g. field errors)",
    )


class ErrorResponse(BaseModel):
    """Standard error envelope."""

    success: bool = Field(default=False, description="Always false for errors")
    message: str = Field(..., description="UI-safe human-readable message")
    error: ErrorBody


class SuccessResponse(BaseModel, Generic[T]):
    """Standard success envelope."""

    success: bool = Field(default=True, description="Always true for success")
    message: str = Field(..., description="Human-readable summary")
    data: T