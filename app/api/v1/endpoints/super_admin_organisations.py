"""Super Admin organisation management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies.auth import require_super_admin
from app.dependencies.organisation import get_organisation_service
from app.schemas.common import ErrorResponse
from app.schemas.organisation import (
    OrganisationCreateRequest,
    OrganisationListSuccessResponse,
    OrganisationStatusPatchRequest,
    OrganisationSuccessResponse,
    OrganisationUpdateRequest,
)
from app.services.organisation_service import OrganisationService

router = APIRouter(prefix="/super-admin", tags=["Super Admin — Organisations"])

_ERROR_RESPONSES = {
    401: {"description": "Unauthenticated", "model": ErrorResponse},
    403: {"description": "Forbidden", "model": ErrorResponse},
    404: {"description": "Not found", "model": ErrorResponse},
    409: {"description": "Conflict", "model": ErrorResponse},
    422: {"description": "Validation error", "model": ErrorResponse},
    500: {"description": "Server error", "model": ErrorResponse},
}


@router.get(
    "/organisations",
    response_model=OrganisationListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List organisations",
    description=(
        "Paginated list of organisations for Super Admin. Supports search across "
        "name, contact name, and email."
    ),
    responses={200: {"description": "Organisation list"}, **_ERROR_RESPONSES},
)
async def list_organisations(
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[OrganisationService, Depends(get_organisation_service)],
    page: int = Query(1, ge=1, description="Page number (1-based)", examples=[1]),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)", examples=[20]),
    search: str | None = Query(
        None,
        description="Case-insensitive search on name, contact name, or email",
        examples=["Example"],
    ),
) -> OrganisationListSuccessResponse:
    """List organisations with pagination."""
    data = await service.list_organisations(page=page, limit=limit, search=search)
    return OrganisationListSuccessResponse(
        message="Organisations retrieved successfully.",
        data=data,
    )


@router.post(
    "/organisations",
    response_model=OrganisationSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create organisation",
    description="Add a new organisation with required contact and subscription details.",
    responses={201: {"description": "Organisation created"}, **_ERROR_RESPONSES},
)
async def create_organisation(
    body: OrganisationCreateRequest,
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[OrganisationService, Depends(get_organisation_service)],
) -> OrganisationSuccessResponse:
    """Create a new organisation."""
    organisation = await service.create_organisation(body)
    return OrganisationSuccessResponse(
        message="Organisation created successfully.",
        data=organisation,
    )


@router.put(
    "/organisations/{organisation_id}",
    response_model=OrganisationSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update organisation",
    description="Update one or more organisation fields.",
    responses={200: {"description": "Organisation updated"}, **_ERROR_RESPONSES},
)
async def update_organisation(
    organisation_id: UUID,
    body: OrganisationUpdateRequest,
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[OrganisationService, Depends(get_organisation_service)],
) -> OrganisationSuccessResponse:
    """Edit organisation details."""
    organisation = await service.update_organisation(organisation_id, body)
    return OrganisationSuccessResponse(
        message="Organisation updated successfully.",
        data=organisation,
    )


@router.patch(
    "/organisations/{organisation_id}/status",
    response_model=OrganisationSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Set organisation status",
    description="Activate or deactivate an organisation.",
    responses={200: {"description": "Organisation status updated"}, **_ERROR_RESPONSES},
)
async def patch_organisation_status(
    organisation_id: UUID,
    body: OrganisationStatusPatchRequest,
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[OrganisationService, Depends(get_organisation_service)],
) -> OrganisationSuccessResponse:
    """Toggle organisation active flag."""
    organisation = await service.set_status(organisation_id, body)
    return OrganisationSuccessResponse(
        message="Organisation status updated successfully.",
        data=organisation,
    )


@router.delete(
    "/organisations/{organisation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete organisation",
    description="Permanently delete an organisation.",
    responses={204: {"description": "Organisation deleted"}, **_ERROR_RESPONSES},
)
async def delete_organisation(
    organisation_id: UUID,
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[OrganisationService, Depends(get_organisation_service)],
) -> Response:
    """Delete an organisation permanently."""
    await service.delete_organisation(organisation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)