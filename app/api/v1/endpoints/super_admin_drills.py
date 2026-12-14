"""Super Admin Diagram op-1 drill endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.dependencies.drills import get_drill_service
from app.dependencies.rbac import require_super_admin
from app.schemas.drill import (
    DrillCreateRequest,
    DrillListData,
    DrillMutationData,
    DrillUpdateRequest,
    drill_pagination_query,
)
from app.schemas.pagination import PaginationParams
from app.schemas.response import SuccessResponse
from app.services.drill_service import DrillService

router = APIRouter(
    prefix="/super-admin/drills",
    tags=["Super Admin - Diagram op-1"],
)

COMMON_ERRORS: dict[int, dict] = {
    401: {
        "description": "Missing or invalid bearer token",
        "content": {
            "application/json": {
                "example": {"detail": {"message": "Not authenticated", "code": "UNAUTHORIZED"}},
            },
        },
    },
    403: {
        "description": "Caller is not a Super Admin",
        "content": {
            "application/json": {
                "example": {
                    "detail": {"message": "Super Admin access required", "code": "FORBIDDEN"},
                },
            },
        },
    },
    422: {
        "description": "Validation failed",
        "content": {
            "application/json": {
                "example": {
                    "detail": {
                        "message": "Validation failed",
                        "code": "VALIDATION_ERROR",
                        "errors": [
                            {
                                "field": "name",
                                "message": "String should have at least 1 character",
                            },
                        ],
                    },
                },
            },
        },
    },
    500: {
        "description": "Unexpected server error",
        "content": {
            "application/json": {
                "example": {"detail": {"message": "Internal server error", "code": "INTERNAL_ERROR"}},
            },
        },
    },
}


@router.get(
    "",
    response_model=SuccessResponse[DrillListData],
    status_code=status.HTTP_200_OK,
    summary="List drills for Diagram op-1",
    description=(
        "Returns a paginated list of basketball drills for the Super Admin "
        "Diagram op-1 screen. Supports ``search`` on name and description, "
        "``page`` and ``limit`` (max 100), and allow-listed ``sort`` "
        "(``name``, ``created_at``, ``updated_at``, ``id``). Each row includes "
        "``id``, ``name``, ``description``, ``image``, ``message``, ``link``, "
        "and ``status``. The ``data.drills`` array mirrors ``data.items`` for "
        "mobile clients. Empty results return HTTP 200 with total 0 for empty-state UI."
    ),
    responses={
        200: {"description": "Paginated drills returned"},
        **COMMON_ERRORS,
    },
)
async def list_drills(
    _admin: Annotated[object, Depends(require_super_admin)],
    params: Annotated[PaginationParams, Depends(drill_pagination_query)],
    service: Annotated[DrillService, Depends(get_drill_service)],
) -> SuccessResponse[DrillListData]:
    """List drills with search and pagination."""
    data = await service.list_drills(params)
    message = (
        "No drills match your search. Clear filters or create a new drill."
        if data.total == 0
        else "Drills loaded successfully."
    )
    return SuccessResponse(success=True, message=message, data=data)


@router.post(
    "",
    response_model=SuccessResponse[DrillMutationData],
    status_code=status.HTTP_201_CREATED,
    summary="Create drill",
    description=(
        "Creates a new basketball drill for Diagram op-1. Requires ``name`` "
        "(1–100 characters) and optional ``description`` (max 500 characters). "
        "Optional ``player_positions`` capture court markers and radial menu "
        "actions; ``diagram_view`` stores zoom and full-view toggle state; "
        "``court_settings`` defaults to a hardwood half court."
    ),
    responses={
        201: {"description": "Drill created"},
        **COMMON_ERRORS,
    },
)
async def create_drill(
    body: DrillCreateRequest,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[DrillService, Depends(get_drill_service)],
) -> SuccessResponse[DrillMutationData]:
    """Create a drill configuration."""
    data = await service.create_drill(body)
    return SuccessResponse(
        success=True,
        message="Drill created successfully.",
        data=data,
    )


@router.put(
    "/{id}",
    response_model=SuccessResponse[DrillMutationData],
    status_code=status.HTTP_200_OK,
    summary="Update drill",
    description=(
        "Updates an existing drill's ``name``, ``description``, and optional "
        "diagram state (``player_positions``, ``diagram_view``, ``court_settings``). "
        "Triggers a SendGrid notification using the drill update template when "
        "integration settings are present."
    ),
    responses={
        200: {"description": "Drill updated"},
        404: {
            "description": "Drill not found",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Drill not found", "code": "NOT_FOUND"},
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def update_drill(
    id: UUID,
    body: DrillUpdateRequest,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[DrillService, Depends(get_drill_service)],
) -> SuccessResponse[DrillMutationData]:
    """Update a drill configuration."""
    data = await service.update_drill(id, body)
    return SuccessResponse(
        success=True,
        message="Drill updated successfully.",
        data=data,
    )


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete drill",
    description="Permanently deletes a drill configuration by id.",
    responses={
        204: {"description": "Drill deleted"},
        404: {
            "description": "Drill not found",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Drill not found", "code": "NOT_FOUND"},
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def delete_drill(
    id: UUID,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[DrillService, Depends(get_drill_service)],
) -> None:
    """Delete a drill configuration."""
    await service.delete_drill(id)