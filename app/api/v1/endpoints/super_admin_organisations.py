"""Super Admin organisation management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.dependencies.auth import require_super_admin
from app.dependencies.organisation import get_organisation_service
from app.schemas.common import OPENAPI_ERRORS_AUTH
from app.schemas.organisation import (
    OrganisationCreateRequest,
    OrganisationListSuccessResponse,
    OrganisationStatusPatchRequest,
    OrganisationSuccessResponse,
    OrganisationUpdateRequest,
)
from app.services.organisation_service import OrganisationService

router = APIRouter(prefix="/super-admin", tags=["Super Admin — Organisations"])

_ERROR_RESPONSES = OPENAPI_ERRORS_AUTH

_ORG_ID = Path(
    ...,
    description="Organisation UUID",
    examples=["550e8400-e29b-41d4-a716-446655440000"],
)


@router.get(
    "/organisations",
    response_model=OrganisationListSuccessResponse,
    status_code=status.HTTP_200_OK,
    operation_id="listSuperAdminOrganisations",
    summary="List organisations",
    description=(
        "Returns a paginated catalogue of organisations for the Super Admin console. "
        "Requires Bearer JWT with role `super-admin`. Supports case-insensitive search "
        "across name, contact name, and email."
    ),
    responses={
        200: {
            "description": "Paginated organisation list",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "Organisations retrieved successfully.",
                        "data": {
                            "organisations": [
                                {
                                    "id": "550e8400-e29b-41d4-a716-446655440000",
                                    "name": "Example Organisation",
                                    "contact_name": "John Doe",
                                    "email": "contact@example.com",
                                    "phone_number": "123-456-7890",
                                    "phone": "123-456-7890",
                                    "address": "123 Example Street",
                                    "subscription_type": "premium",
                                    "active": True,
                                    "status": "active",
                                }
                            ],
                            "items": [],
                            "total": 1,
                            "page": 1,
                            "limit": 20,
                            "total_pages": 1,
                            "has_next": False,
                            "has_previous": False,
                        },
                    }
                }
            },
        },
        **_ERROR_RESPONSES,
    },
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
    operation_id="createSuperAdminOrganisation",
    summary="Create organisation",
    description=(
        "Creates a new organisation with required contact, address, and subscription fields "
        "for the Super Admin organisation form. Organisation names must be unique; duplicates "
        "return HTTP 409."
    ),
    responses={
        201: {
            "description": "Organisation created",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "Organisation created successfully.",
                        "data": {
                            "id": "550e8400-e29b-41d4-a716-446655440000",
                            "name": "Example Organisation",
                            "contact_name": "John Doe",
                            "email": "contact@example.com",
                            "phone_number": "123-456-7890",
                            "phone": "123-456-7890",
                            "address": "123 Example Street",
                            "subscription_type": "premium",
                            "active": True,
                            "status": "active",
                        },
                    }
                }
            },
        },
        **_ERROR_RESPONSES,
    },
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
    operation_id="updateSuperAdminOrganisation",
    summary="Update organisation",
    description=(
        "Partially updates organisation fields for the Super Admin edit form. "
        "Only provided fields are changed. Returns 404 when the organisation id does not exist."
    ),
    responses={200: {"description": "Organisation updated"}, **_ERROR_RESPONSES},
)
async def update_organisation(
    organisation_id: Annotated[UUID, _ORG_ID],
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
    operation_id="patchSuperAdminOrganisationStatus",
    summary="Set organisation status",
    description=(
        "Activates or deactivates an organisation using the `active` boolean from the "
        "Super Admin status toggle. Inactive organisations remain stored but are not active."
    ),
    responses={200: {"description": "Organisation status updated"}, **_ERROR_RESPONSES},
)
async def patch_organisation_status(
    organisation_id: Annotated[UUID, _ORG_ID],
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
    operation_id="deleteSuperAdminOrganisation",
    summary="Delete organisation",
    description=(
        "Permanently deletes an organisation. This action cannot be undone. "
        "Returns 404 when the organisation id is unknown."
    ),
    responses={204: {"description": "Organisation deleted (no response body)"}, **_ERROR_RESPONSES},
)
async def delete_organisation(
    organisation_id: Annotated[UUID, _ORG_ID],
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[OrganisationService, Depends(get_organisation_service)],
) -> Response:
    """Delete an organisation permanently."""
    await service.delete_organisation(organisation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)