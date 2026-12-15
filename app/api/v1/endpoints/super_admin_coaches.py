"""Super Admin coach management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, status

from app.dependencies.auth import require_super_admin
from app.dependencies.coach import get_coach_service
from app.exceptions.http import AppHTTPException
from app.schemas.coach import (
    CoachListSuccessResponse,
    CoachStatus,
    CoachStatusPatchRequest,
    CoachSuccessResponse,
    CoachUpdateRequest,
)
from app.schemas.common import OPENAPI_ERRORS_AUTH
from app.services.coach_service import CoachService

router = APIRouter(prefix="/super-admin", tags=["Super Admin — Coaches"])

_ERROR_RESPONSES = {k: v for k, v in OPENAPI_ERRORS_AUTH.items() if k != 409}

_COACH_ID = Path(
    ...,
    description="Coach UUID",
    examples=["660e8400-e29b-41d4-a716-446655440001"],
)


@router.get(
    "/coaches",
    response_model=CoachListSuccessResponse,
    status_code=status.HTTP_200_OK,
    operation_id="listSuperAdminCoaches",
    summary="List coaches",
    description=(
        "Returns a paginated list of coaches for the Super Admin Coach Management UI, "
        "including name, organisation, email, team, and status. Requires Bearer JWT with "
        "role `super-admin`. Supports search, status filter, and allow-listed sorting."
    ),
    responses={
        200: {
            "description": "Paginated coach list",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "Coaches retrieved successfully.",
                        "data": {
                            "coaches": [
                                {
                                    "id": "660e8400-e29b-41d4-a716-446655440001",
                                    "name": "John Doe",
                                    "email": "john.doe@example.com",
                                    "organisation": "Example Org",
                                    "team": "Team A",
                                    "status": "active",
                                    "description": "Example Org — Team A",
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
async def list_coaches(
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[CoachService, Depends(get_coach_service)],
    page: int = Query(1, ge=1, description="Page number (1-based)", examples=[1]),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)", examples=[20]),
    search: str | None = Query(
        None,
        description="Search across name, email, organisation, and team",
        examples=["John"],
    ),
    status: CoachStatus | None = Query(
        None,
        description="Filter by coach status",
        examples=["active"],
    ),
    sort: str | None = Query(
        None,
        description=(
            "Sort field and direction: field:asc|desc where field is one of "
            "name, email, organisation, team, status, created_at"
        ),
        examples=["name:asc"],
    ),
) -> CoachListSuccessResponse:
    """List coaches with pagination."""
    try:
        data = await service.list_coaches(
            page=page,
            limit=limit,
            search=search,
            status=status.value if status else None,
            sort=sort,
        )
    except ValueError as exc:
        raise AppHTTPException(
            status_code=422,
            message="Invalid query parameters.",
            code="VALIDATION_ERROR",
            details={"reason": str(exc)},
        ) from exc
    return CoachListSuccessResponse(
        message="Coaches retrieved successfully.",
        data=data,
    )


@router.put(
    "/coaches/{coach_id}",
    response_model=CoachSuccessResponse,
    status_code=status.HTTP_200_OK,
    operation_id="updateSuperAdminCoach",
    summary="Update coach",
    description=(
        "Updates coach name, email, or team assignment for the Super Admin edit coach form. "
        "All request fields are optional; omitted fields remain unchanged."
    ),
    responses={200: {"description": "Coach updated"}, **_ERROR_RESPONSES},
)
async def update_coach(
    coach_id: Annotated[UUID, _COACH_ID],
    body: CoachUpdateRequest,
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[CoachService, Depends(get_coach_service)],
) -> CoachSuccessResponse:
    """Edit coach details."""
    coach = await service.update_coach(coach_id, body)
    return CoachSuccessResponse(
        message="Coach updated successfully.",
        data=coach,
    )


@router.patch(
    "/coaches/{coach_id}/status",
    response_model=CoachSuccessResponse,
    status_code=status.HTTP_200_OK,
    operation_id="patchSuperAdminCoachStatus",
    summary="Set coach status",
    description=(
        "Manages coach platform access (`active`, `inactive`, or `removed`) from the "
        "Super Admin coach access controls."
    ),
    responses={200: {"description": "Coach status updated"}, **_ERROR_RESPONSES},
)
async def patch_coach_status(
    coach_id: Annotated[UUID, _COACH_ID],
    body: CoachStatusPatchRequest,
    _admin: Annotated[dict, Depends(require_super_admin)],
    service: Annotated[CoachService, Depends(get_coach_service)],
) -> CoachSuccessResponse:
    """Manage coach access status."""
    coach = await service.set_status(coach_id, body)
    return CoachSuccessResponse(
        message="Coach status updated successfully.",
        data=coach,
    )