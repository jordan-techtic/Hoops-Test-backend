"""Super Admin vector configuration endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, status

from app.dependencies.rbac import require_super_admin
from app.dependencies.vectors import get_vector_service
from app.schemas.pagination import PaginationParams, pagination_query
from app.schemas.response import SuccessResponse
from app.schemas.vector import (
    VectorCreateRequest,
    VectorListData,
    VectorMutationData,
    VectorUpdateRequest,
)
from app.services.vector_service import VectorService

router = APIRouter(prefix="/super-admin/vectors", tags=["Super Admin - Vectors"])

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
                        "errors": [{"field": "vector_data", "message": "Invalid value"}],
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
    response_model=SuccessResponse[VectorListData],
    status_code=status.HTTP_200_OK,
    summary="List vector configurations",
    description=(
        "Returns a paginated list of court line and basket vector configurations for "
        "the Super Admin Court lines and basket screen. Supports `search`, `page`, "
        "`limit`, and allow-listed `sort` query parameters."
    ),
    responses={
        200: {"description": "Paginated vectors returned"},
        **COMMON_ERRORS,
    },
)
async def list_vectors(
    _admin: Annotated[object, Depends(require_super_admin)],
    params: Annotated[PaginationParams, Depends(pagination_query)],
    service: Annotated[VectorService, Depends(get_vector_service)],
) -> SuccessResponse[VectorListData]:
    """List vector configurations with pagination."""
    data = await service.list_vectors(params)
    message = (
        "No vector configurations match your filters."
        if data.total == 0
        else "Vector configurations loaded successfully."
    )
    return SuccessResponse(success=True, message=message, data=data)


@router.post(
    "",
    response_model=SuccessResponse[VectorMutationData],
    status_code=status.HTTP_201_CREATED,
    summary="Create vector configuration",
    description=(
        "Creates a new editable court lines and basket vector configuration for the "
        "Court lines and basket screen. Persists ``vector_data.lines`` and "
        "``vector_data.baskets`` with optional ``name``, ``description``, and ``link``. "
        "Requires Super Admin JWT."
    ),
    operation_id="createSuperAdminVector",
    responses={
        201: {"description": "Vector configuration created"},
        **COMMON_ERRORS,
    },
)
async def create_vector(
    body: VectorCreateRequest,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[VectorService, Depends(get_vector_service)],
) -> SuccessResponse[VectorMutationData]:
    """Create a vector configuration."""
    data = await service.create_vector(body)
    return SuccessResponse(
        success=True,
        message="Vector configuration created successfully.",
        data=data,
    )


@router.put(
    "/{vector_id}",
    response_model=SuccessResponse[VectorMutationData],
    status_code=status.HTTP_200_OK,
    summary="Update vector configuration",
    description="Updates an existing vector configuration by id.",
    responses={
        200: {"description": "Vector configuration updated"},
        404: {
            "description": "Vector not found",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Vector configuration not found", "code": "NOT_FOUND"},
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def update_vector(
    vector_id: Annotated[
        UUID,
        Path(description="Vector configuration UUID", examples=["550e8400-e29b-41d4-a716-446655440000"]),
    ],
    body: VectorUpdateRequest,
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[VectorService, Depends(get_vector_service)],
) -> SuccessResponse[VectorMutationData]:
    """Update a vector configuration."""
    data = await service.update_vector(vector_id, body)
    return SuccessResponse(
        success=True,
        message="Vector configuration updated successfully.",
        data=data,
    )


@router.delete(
    "/{vector_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete vector configuration",
    description="Deletes a vector configuration by id.",
    responses={
        204: {"description": "Vector configuration deleted"},
        404: {
            "description": "Vector not found",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Vector configuration not found", "code": "NOT_FOUND"},
                    },
                },
            },
        },
        **COMMON_ERRORS,
    },
)
async def delete_vector(
    vector_id: Annotated[
        UUID,
        Path(description="Vector configuration UUID", examples=["550e8400-e29b-41d4-a716-446655440000"]),
    ],
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[VectorService, Depends(get_vector_service)],
) -> None:
    """Delete a vector configuration."""
    await service.delete_vector(vector_id)