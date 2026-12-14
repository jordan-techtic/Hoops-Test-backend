"""Pydantic schemas for super-admin Diagram op-1 drill builder APIs."""

from typing import Annotated
from uuid import UUID

from fastapi import HTTPException, Query
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.schemas.pagination import PaginationParams, build_paginated_data

ALLOWED_COURT_TYPES = frozenset({"hardwood", "synthetic", "outdoor", "rubber"})
ALLOWED_DIMENSIONS = frozenset({"full", "half", "quarter"})
ALLOWED_PLAYER_POSITIONS = frozenset(
    {
        "guard",
        "forward",
        "center",
        "wing",
        "point_guard",
        "shooting_guard",
        "small_forward",
        "power_forward",
    },
)
ALLOWED_RADIAL_ACTIONS = frozenset({"pass", "draw_path", "move"})


class DiagramViewSchema(BaseModel):
    """Zoom and full-view state for the Diagram op-1 canvas."""

    zoom_level: float = Field(
        default=1.0,
        ge=0.25,
        le=4.0,
        description="Current diagram zoom multiplier",
        examples=[1.0],
    )
    full_view: bool = Field(
        default=False,
        description="Whether full-screen diagram view is enabled",
        examples=[False],
    )


class CourtSettingsSchema(BaseModel):
    """Basketball court configuration for a drill."""

    court_type: str = Field(
        default="hardwood",
        description="Surface type for the court diagram",
        examples=["hardwood"],
    )
    dimensions: str = Field(
        default="half",
        description="Court size preset (Diagram op-1 defaults to half court)",
        examples=["half"],
    )

    @field_validator("court_type")
    @classmethod
    def validate_court_type(cls, value: str) -> str:
        """Restrict court_type to supported values."""
        normalized = value.strip().lower()
        if normalized not in ALLOWED_COURT_TYPES:
            allowed = ", ".join(sorted(ALLOWED_COURT_TYPES))
            raise ValueError(f"court_type must be one of: {allowed}")
        return normalized

    @field_validator("dimensions")
    @classmethod
    def validate_dimensions(cls, value: str) -> str:
        """Restrict dimensions to supported values."""
        normalized = value.strip().lower()
        if normalized not in ALLOWED_DIMENSIONS:
            allowed = ", ".join(sorted(ALLOWED_DIMENSIONS))
            raise ValueError(f"dimensions must be one of: {allowed}")
        return normalized


class PlayerPositionSchema(BaseModel):
    """Player marker on the drill court including radial menu interactions."""

    player_id: UUID = Field(description="Identifier of the player marker on the court")
    position: str = Field(
        min_length=1,
        max_length=50,
        description="Role label for the player (e.g. guard, forward)",
        examples=["guard"],
    )
    x: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Normalized horizontal court coordinate (0–1)",
        examples=[0.42],
    )
    y: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Normalized vertical court coordinate (0–1)",
        examples=[0.65],
    )
    radial_action: str | None = Field(
        default=None,
        description="Last player radial menu action (pass, draw_path, move)",
        examples=["pass"],
    )

    @field_validator("position")
    @classmethod
    def validate_position(cls, value: str) -> str:
        """Normalize and validate player role labels."""
        normalized = value.strip().lower().replace(" ", "_")
        if normalized not in ALLOWED_PLAYER_POSITIONS:
            allowed = ", ".join(sorted(ALLOWED_PLAYER_POSITIONS))
            raise ValueError(f"position must be one of: {allowed}")
        return normalized

    @field_validator("radial_action")
    @classmethod
    def validate_radial_action(cls, value: str | None) -> str | None:
        """Validate radial menu interaction labels."""
        if value is None:
            return None
        normalized = value.strip().lower().replace(" ", "_")
        if normalized not in ALLOWED_RADIAL_ACTIONS:
            allowed = ", ".join(sorted(ALLOWED_RADIAL_ACTIONS))
            raise ValueError(f"radial_action must be one of: {allowed}")
        return normalized


class DrillCreateRequest(BaseModel):
    """Request body to create a drill on Diagram op-1."""

    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("name", "drill_name"),
        description="Display name for the drill",
        examples=["Fast Break Drill"],
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional drill summary for the list and detail screens",
        examples=["A drill focusing on fast break scenarios."],
    )
    court_settings: CourtSettingsSchema | None = Field(
        default=None,
        description="Court configuration (defaults to hardwood half court)",
    )
    player_positions: list[PlayerPositionSchema] = Field(
        default_factory=list,
        description="Player markers and radial menu state on the court",
    )
    diagram_view: DiagramViewSchema | None = Field(
        default=None,
        description="Zoom level and full-view toggle state from the diagram UI",
    )

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        """Trim whitespace from drill name."""
        return value.strip()

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        """Trim description when provided."""
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None


class DrillUpdateRequest(BaseModel):
    """Request body to update a drill on Diagram op-1."""

    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("name", "drill_name"),
        description="Updated drill display name",
        examples=["Fast Break Drill v2"],
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Updated drill summary",
        examples=["Updated fast break scenarios."],
    )
    court_settings: CourtSettingsSchema | None = Field(
        default=None,
        description="Updated court configuration",
    )
    player_positions: list[PlayerPositionSchema] | None = Field(
        default=None,
        description="Updated player markers and radial menu interactions",
    )
    diagram_view: DiagramViewSchema | None = Field(
        default=None,
        description="Updated zoom and full-view settings",
    )

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        """Trim drill name."""
        return value.strip()

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        """Trim description when provided."""
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None


class DrillItemResponse(BaseModel):
    """Drill row for Diagram op-1 list and table views."""

    id: UUID = Field(description="Drill identifier")
    name: str = Field(description="Drill display name", examples=["Fast Break Drill"])
    description: str | None = Field(
        default=None,
        description="Drill summary text",
        examples=["A drill focusing on fast break scenarios."],
    )
    image: str | None = Field(
        default=None,
        description="Half-court static diagram image URL for accessibility and display",
        examples=["https://cdn.example.com/half-court.png"],
    )
    message: str | None = Field(
        default=None,
        description="UI helper text for row states",
        examples=["Diagram op-1 drill ready to edit"],
    )
    link: str | None = Field(
        default=None,
        description="Deep link to open the drill in Diagram op-1",
        examples=["/super-admin/diagram-op-1"],
    )
    status: str = Field(
        default="active",
        description="Drill lifecycle status",
        examples=["active"],
    )


class DrillListData(BaseModel):
    """Paginated drills for Super Admin Diagram op-1."""

    drills: list[DrillItemResponse] = Field(
        description="Drills on the current page (mirrors items for mobile)",
    )
    items: list[DrillItemResponse] = Field(description="Page of drills")
    total: int = Field(description="Total matching rows", examples=[12])
    page: int = Field(description="Current page", examples=[1])
    limit: int = Field(description="Page size", examples=[20])
    total_pages: int = Field(description="Total pages", examples=[1])
    has_next: bool = Field(description="Whether a next page exists")
    has_previous: bool = Field(description="Whether a previous page exists")


class DrillMutationData(BaseModel):
    """Response payload after create or update."""

    id: UUID = Field(description="Drill identifier")
    description: str | None = Field(
        default=None,
        description="Human-readable summary for UI success states",
        examples=["Fast Break Drill saved"],
    )
    message: str | None = Field(
        default=None,
        description="Additional success detail for toasts",
        examples=["Drill saved to Diagram op-1"],
    )
    image: str | None = Field(
        default=None,
        description="Half-court diagram preview image URL",
    )
    link: str | None = Field(
        default=None,
        description="Deep link to open the drill in Diagram op-1",
        examples=["/super-admin/diagram-op-1"],
    )
    status: str = Field(
        default="active",
        description="Drill lifecycle status",
        examples=["active"],
    )


def drill_pagination_query(
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page (max 100)")] = 20,
    sort: Annotated[
        str | None,
        Query(description="Sort field: name, created_at, updated_at, id"),
    ] = "created_at",
    search: Annotated[
        str | None,
        Query(description="Search drill name or description"),
    ] = None,
) -> PaginationParams:
    """FastAPI dependency for drill list pagination."""
    allowed = {"name", "created_at", "updated_at", "id"}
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


def build_drill_list_data(
    items: list[DrillItemResponse],
    total: int,
    page: int,
    limit: int,
) -> DrillListData:
    """Build paginated drill list including ``drills`` array for mobile."""
    paginated = build_paginated_data(items, total, page, limit)
    return DrillListData(
        drills=paginated.items,
        items=paginated.items,
        total=paginated.total,
        page=paginated.page,
        limit=paginated.limit,
        total_pages=paginated.total_pages,
        has_next=paginated.has_next,
        has_previous=paginated.has_previous,
    )