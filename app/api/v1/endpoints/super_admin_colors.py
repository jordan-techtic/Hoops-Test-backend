"""Super Admin diagram color option endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.dependencies.colors import get_color_service
from app.dependencies.rbac import require_super_admin
from app.schemas.color import (
    ColorCreateRequest,
    ColorListData,
    ColorMutationData,
    ColorUpdateRequest,
    color_pagination_query,
)
from app.schemas.pagination import PaginationParams
from app.schemas.response import SuccessResponse
from app.services.color_service import ColorService

router = APIRouter(prefix="/super-admin/colors", tags=["Super Admin - Diagram Colors"])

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
                                "field": "color_value",
                                "message": "Must be a valid hex color code (e.g. #1E90FF or #FFF)",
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
    response_model=SuccessResponse[ColorListData],
    status_code=status.HTTP_200_OK,
    summary="List diagram color options",
    description=(
        "Returns a paginated list of diagram color options for the Super Admin "
        "Diagram color Option screen. Supports `search`, `page`, `limit`, and "
        "allow-listed `sort` (`color_name`, `id`). The `data.colors` array mirrors "
        "`data.items` for mobile clients."
    ),
    responses={
        200: {"description": "Paginated color options returned"},
        **COMMON_ERRORS,
    },
)
async def list_colors(
    _admin: Annotated[object, Depends(require_super_admin)],
    params: Annotated[PaginationParams, Depends(color_pagination_query)],
    service: Annotated[ColorService, Depends(get_color_service)],
) -> SuccessResponse[ColorListData]:
    """List diagram color options with pagination."""
    data = await service.list_colors(params)
    message = (
        "No diagram color options are configured yet."
        if data.total == 0
        else "Diagram color options loaded successfully."
    )
    return SuccessResponse(success=True, message=message, data=data)


@router.post(
    "",
    response_model=SuccessResponse[ColorMutationData],
    status_code=status.HTTP_201_CREATED,
    summary="Create diagram color option",
    description=(
        "Creates a new diagram color option with a unique `color_name` and valid "
        "hex `color_value`. Requires Super Admin role."
    ),
    responses={
        201: {"description": "Color option created"},
        409: {
            "description": "Duplicate color name",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "A color option with this name already exists",
                            "code": "CONFLICT",
                        },
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def create_color(
    body: ColorCreateRequest,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[ColorService, Depends(get_color_service)],
) -> SuccessResponse[ColorMutationData]:
    """Create a diagram color option."""
    data = await service.create_color(body)
    return SuccessResponse(
        success=True,
        message="Diagram color option created successfully.",
        data=data,
    )


@router.put(
    "/{id}",
    response_model=SuccessResponse[ColorMutationData],
    status_code=status.HTTP_200_OK,
    summary="Update diagram color option",
    description="Updates an existing diagram color option by id.",
    responses={
        200: {"description": "Color option updated"},
        404: {
            "description": "Color option not found",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Diagram color option not found",
                            "code": "NOT_FOUND",
                        },
                    },
                },
            },
        },
        409: {
            "description": "Duplicate color name",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "A color option with this name already exists",
                            "code": "CONFLICT",
                        },
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def update_color(
    id: UUID,
    body: ColorUpdateRequest,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[ColorService, Depends(get_color_service)],
) -> SuccessResponse[ColorMutationData]:
    """Update a diagram color option."""
    data = await service.update_color(id, body)
    return SuccessResponse(
        success=True,
        message="Diagram color option updated successfully.",
        data=data,
    )


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete diagram color option",
    description="Deletes a diagram color option by id.",
    responses={
        204: {"description": "Color option deleted"},
        404: {
            "description": "Color option not found",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Diagram color option not found",
                            "code": "NOT_FOUND",
                        },
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def delete_color(
    id: UUID,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[ColorService, Depends(get_color_service)],
) -> None:
    """Delete a diagram color option."""
    await service.delete_color(id)