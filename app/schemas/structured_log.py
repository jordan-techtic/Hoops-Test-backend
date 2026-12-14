"""Schemas for structured centralized log records (documentation reference)."""

from typing import Any

from pydantic import BaseModel, Field


class StructuredLogMetadata(BaseModel):
    """Optional metadata attached to HTTP and application logs."""

    request_id: str | None = Field(
        default=None,
        description="Correlation ID for the HTTP request",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    method: str | None = Field(default=None, examples=["GET"])
    path: str | None = Field(default=None, examples=["/api/v1/health"])
    status_code: int | None = Field(default=None, examples=[200])
    duration_ms: float | None = Field(default=None, examples=[12.5])
    client: str | None = Field(
        default=None,
        description="Client application identifier",
        examples=["mobile-ios"],
    )


class StructuredLogEntry(BaseModel):
    """
    Canonical log record shape for LOGGING_ENDPOINT intake.

    FastAPI and mobile clients should use this structure when shipping logs to
    the centralized aggregation URL documented in ``LOGGING_ENDPOINT``.
    """

    timestamp: str = Field(
        description="ISO-8601 UTC timestamp",
        examples=["2026-12-14T12:00:00+00:00"],
    )
    level: str = Field(description="Log level", examples=["INFO"])
    message: str = Field(description="Log message", examples=["Request completed"])
    source: str = Field(
        description="Log origin",
        examples=["fastapi"],
        pattern="^(fastapi|mobile)$",
    )
    service: str = Field(description="Service name", examples=["hoops-api"])
    environment: str = Field(description="Deployment environment", examples=["development"])
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Additional structured fields",
    )