"""Pagination query params and paginated response metadata."""

import math
from typing import Annotated, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Validated pagination and sort query parameters."""

    page: int = Field(default=1, ge=1, description="Page number (1-based)", examples=[1])
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100)", examples=[20])
    sort: str | None = Field(
        default="created_at",
        description="Sort field allow-list: created_at, updated_at, name",
        examples=["created_at"],
    )
    search: str | None = Field(
        default=None,
        description="Case-insensitive search across name and description",
        examples=["baseline"],
    )


def pagination_query(
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page (max 100)")] = 20,
    sort: Annotated[
        str | None,
        Query(description="Sort field: created_at, updated_at, name"),
    ] = "created_at",
    search: Annotated[str | None, Query(description="Search name or description")] = None,
) -> PaginationParams:
    """FastAPI dependency for vector list pagination."""
    allowed = {"created_at", "updated_at", "name"}
    if sort is not None and sort not in allowed:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=422,
            detail={
                "message": "Invalid sort field",
                "code": "VALIDATION_ERROR",
                "errors": [{"field": "sort", "message": f"Must be one of: {', '.join(sorted(allowed))}"}],
            },
        )
    return PaginationParams(page=page, limit=limit, sort=sort, search=search)


class PaginatedData(BaseModel, Generic[T]):
    """Paginated collection payload."""

    items: list[T] = Field(description="Page of results")
    total: int = Field(description="Total matching rows", examples=[42])
    page: int = Field(description="Current page", examples=[1])
    limit: int = Field(description="Page size", examples=[20])
    total_pages: int = Field(description="Total pages", examples=[3])
    has_next: bool = Field(description="Whether a next page exists")
    has_previous: bool = Field(description="Whether a previous page exists")


def build_paginated_data(items: list[T], total: int, page: int, limit: int) -> PaginatedData[T]:
    """
    Build pagination metadata for a collection response.

    Args:
        items: Current page items.
        total: Total row count.
        page: Current page number.
        limit: Page size.

    Returns:
        PaginatedData instance.
    """
    total_pages = math.ceil(total / limit) if total else 0
    return PaginatedData(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1 and total_pages > 0,
    )