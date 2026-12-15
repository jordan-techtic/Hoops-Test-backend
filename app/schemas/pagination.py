"""Shared pagination query parameters and metadata."""

import math

from pydantic import BaseModel, Field


class PaginationParams(BaseModel):
    """Validated pagination query parameters."""

    page: int = Field(default=1, ge=1, description="Page number (1-based)", examples=[1])
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Page size (max 100)",
        examples=[20],
    )


class PaginationMeta(BaseModel):
    """Pagination metadata returned with collection responses."""

    total: int = Field(..., description="Total matching records", examples=[42])
    page: int = Field(..., description="Current page number", examples=[1])
    limit: int = Field(..., description="Page size", examples=[20])
    total_pages: int = Field(..., description="Total number of pages", examples=[3])
    has_next: bool = Field(..., description="Whether a next page exists")
    has_previous: bool = Field(..., description="Whether a previous page exists")

    @classmethod
    def from_totals(cls, *, total: int, page: int, limit: int) -> "PaginationMeta":
        """Build metadata from total count and paging inputs."""
        total_pages = math.ceil(total / limit) if total > 0 else 0
        return cls(
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
            has_next=page < total_pages if total_pages > 0 else False,
            has_previous=page > 1 and total > 0,
        )


def pagination_offset(page: int, limit: int) -> int:
    """Compute SQL offset from page and limit."""
    return (page - 1) * limit