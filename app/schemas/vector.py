"""Pydantic schemas for court line and basket vector configurations."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.pagination import PaginatedData


class LineVectorSchema(BaseModel):
    """A court line segment."""

    start: Annotated[list[float], Field(min_length=2, max_length=2, description="Start [x,y]")]
    end: Annotated[list[float], Field(min_length=2, max_length=2, description="End [x,y]")]


class BasketVectorSchema(BaseModel):
    """Basket circle on the court diagram."""

    position: Annotated[list[float], Field(min_length=2, max_length=2, description="Center [x,y]")]
    radius: float = Field(gt=0, description="Basket radius", examples=[2.0])


class VectorDataSchema(BaseModel):
    """Nested vector graphics payload."""

    lines: list[LineVectorSchema] = Field(
        default_factory=list,
        description="Court line segments",
    )
    baskets: list[BasketVectorSchema] = Field(
        default_factory=list,
        description="Basket markers",
    )


class VectorCreateRequest(BaseModel):
    """Request body to create a vector configuration."""

    vector_data: VectorDataSchema = Field(
        description="Editable court lines and basket vectors",
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional label for administrators",
        examples=["Full court baseline template"],
    )
    link: str | None = Field(
        default=None,
        max_length=500,
        description="Optional related resource link for the UI",
        examples=["https://example.com/docs/court-vectors"],
    )
    name: str | None = Field(
        default=None,
        max_length=100,
        description="Optional short name used for search",
        examples=["Baseline v1"],
    )


class VectorUpdateRequest(BaseModel):
    """Request body to update a vector configuration."""

    vector_data: VectorDataSchema = Field(description="Updated vector graphics")
    description: str | None = Field(default=None, max_length=500)
    link: str | None = Field(default=None, max_length=500)
    name: str | None = Field(default=None, max_length=100)
    status: str | None = Field(
        default=None,
        max_length=50,
        description="Optional status flag for UI state",
        examples=["active"],
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str | None) -> str | None:
        """Restrict status to known values."""
        if value is None:
            return value
        allowed = {"active", "archived", "draft"}
        if value not in allowed:
            raise ValueError(f"status must be one of: {', '.join(sorted(allowed))}")
        return value


class VectorItemResponse(BaseModel):
    """Single vector configuration returned to clients."""

    id: UUID = Field(description="Vector configuration identifier")
    vector_data: VectorDataSchema
    description: str | None = Field(default=None, description="Admin-facing description")
    link: str | None = Field(default=None, description="Optional related link")
    name: str | None = Field(default=None, description="Searchable short name")
    status: str = Field(default="active", description="Configuration status", examples=["active"])
    created_at: datetime = Field(description="Creation timestamp (UTC)")
    updated_at: datetime = Field(description="Last update timestamp (UTC)")


class VectorListData(PaginatedData[VectorItemResponse]):
    """Paginated vector list data envelope."""


class VectorMutationData(BaseModel):
    """Create/update mutation payload."""

    id: UUID = Field(description="Affected vector configuration id")
    status: str = Field(description="Record status", examples=["active"])
    link: str | None = Field(default=None, description="Optional related link")
    description: str | None = Field(default=None, description="Optional description")