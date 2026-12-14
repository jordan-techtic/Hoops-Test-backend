"""Shared Pydantic validation dependencies for query and body params."""

from typing import Annotated, Literal

from fastapi import Query
from pydantic import BaseModel, Field, field_validator


class PaginationParams(BaseModel):
    """Standard pagination query parameters for collection endpoints."""

    page: int = Field(
        default=1,
        ge=1,
        description="Page number (1-based)",
        examples=[1],
    )
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Items per page (max 100)",
        examples=[20],
    )
    sort: str | None = Field(
        default=None,
        description="Sort field from the endpoint allow-list",
        examples=["created_at"],
    )

    @field_validator("limit")
    @classmethod
    def clamp_limit(cls, value: int) -> int:
        """Ensure limit stays within product bounds."""
        return min(max(value, 1), 100)


class ExampleValidatedQuery(BaseModel):
    """Example query model used to demonstrate validation dependencies."""

    status: Literal["active", "inactive"] | None = Field(
        default=None,
        description="Optional status filter for demonstration",
        examples=["active"],
    )


def pagination_dependency(
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    limit: Annotated[
        int,
        Query(ge=1, le=100, description="Items per page (max 100)"),
    ] = 20,
    sort: Annotated[str | None, Query(description="Sort field")] = None,
) -> PaginationParams:
    """
    FastAPI dependency factory for pagination query params.

    Args:
        page: Page number.
        limit: Page size.
        sort: Optional sort field.

    Returns:
        Validated PaginationParams instance.
    """
    return PaginationParams(page=page, limit=limit, sort=sort)