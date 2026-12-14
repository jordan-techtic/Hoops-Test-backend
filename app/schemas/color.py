"""Pydantic schemas for super-admin diagram color options."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.pagination import PaginationParams, build_paginated_data

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")


def _validate_hex_color(value: str) -> str:
    """Normalize and validate a CSS hex color."""
    trimmed = value.strip()
    if not _HEX_COLOR_RE.match(trimmed):
        raise ValueError("Must be a valid hex color code (e.g. #1E90FF or #FFF)")
    if len(trimmed) == 4:
        return f"#{trimmed[1]}{trimmed[1]}{trimmed[2]}{trimmed[2]}{trimmed[3]}{trimmed[3]}".upper()
    return trimmed.upper()


class ColorCreateRequest(BaseModel):
    """Request body to create a diagram color option."""

    color_name: str = Field(
        min_length=1,
        max_length=50,
        description="Unique display name for the color",
        examples=["Court Blue"],
    )
    color_value: str = Field(
        description="Hex color code for the diagram swatch",
        examples=["#1E90FF"],
    )

    @field_validator("color_name")
    @classmethod
    def strip_color_name(cls, value: str) -> str:
        """Trim whitespace from color name."""
        return value.strip()

    @field_validator("color_value")
    @classmethod
    def validate_color_value(cls, value: str) -> str:
        """Ensure color_value is a valid hex code."""
        return _validate_hex_color(value)


class ColorUpdateRequest(BaseModel):
    """Request body to update a diagram color option (partial)."""

    color_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
        description="Updated unique display name",
        examples=["Court Blue"],
    )
    color_value: str | None = Field(
        default=None,
        description="Updated hex color code",
        examples=["#1E90FF"],
    )

    @model_validator(mode="after")
    def at_least_one_field(self) -> "ColorUpdateRequest":
        """Require at least one field on update."""
        if self.color_name is None and self.color_value is None:
            raise ValueError("At least one of color_name or color_value is required")
        return self

    @field_validator("color_name")
    @classmethod
    def strip_color_name(cls, value: str | None) -> str | None:
        """Trim whitespace from color name when provided."""
        if value is None:
            return None
        return value.strip()

    @field_validator("color_value")
    @classmethod
    def validate_color_value(cls, value: str | None) -> str | None:
        """Validate hex when provided."""
        if value is None:
            return None
        return _validate_hex_color(value)


class ColorItemResponse(BaseModel):
    """Single color option returned to the diagram color UI."""

    id: UUID = Field(description="Color option identifier")
    color_name: str = Field(description="Display name", examples=["Court Blue"])
    color_value: str = Field(description="Hex swatch value", examples=["#1E90FF"])
    description: str | None = Field(
        default=None,
        description="Human-readable label for loading and empty states",
        examples=["Court Blue diagram color"],
    )
    link: str | None = Field(
        default=None,
        description="Optional related documentation link for the UI",
        examples=["https://example.com/docs/diagram-colors"],
    )
    status: str = Field(
        default="active",
        description="Availability status for the color option",
        examples=["active"],
    )


class ColorListData(BaseModel):
    """Paginated list payload including ticket `colors` array for the frontend."""

    colors: list[ColorItemResponse] = Field(
        description="Diagram color options (same page as items)",
    )
    items: list[ColorItemResponse] = Field(description="Page of color options")
    total: int = Field(description="Total matching rows", examples=[5])
    page: int = Field(description="Current page", examples=[1])
    limit: int = Field(description="Page size", examples=[20])
    total_pages: int = Field(description="Total pages", examples=[1])
    has_next: bool = Field(description="Whether a next page exists")
    has_previous: bool = Field(description="Whether a previous page exists")


class ColorMutationData(BaseModel):
    """Response payload after create or update."""

    id: UUID = Field(description="Color option identifier")
    description: str | None = Field(
        default=None,
        description="Display description for success messaging in the UI",
    )
    link: str | None = Field(default=None, description="Optional related link")
    status: str = Field(default="active", description="Color option status", examples=["active"])


def color_pagination_query(
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page (max 100)")] = 20,
    sort: Annotated[
        str | None,
        Query(description="Sort field: color_name, id"),
    ] = "color_name",
    search: Annotated[str | None, Query(description="Search by color name")] = None,
) -> PaginationParams:
    """FastAPI dependency for color list pagination."""
    allowed = {"color_name", "id"}
    if sort is not None and sort not in allowed:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Invalid sort field",
                "code": "VALIDATION_ERROR",
                "errors": [
                    {
                        "field": "sort",
                        "message": f"Must be one of: {', '.join(sorted(allowed))}",
                    },
                ],
            },
        )
    return PaginationParams(page=page, limit=limit, sort=sort, search=search)


def build_color_list_data(
    items: list[ColorItemResponse],
    total: int,
    page: int,
    limit: int,
) -> ColorListData:
    """Build paginated color list with `colors` mirroring `items`."""
    paginated = build_paginated_data(items, total, page, limit)
    return ColorListData(colors=items, **paginated.model_dump())