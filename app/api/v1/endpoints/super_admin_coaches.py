"""Super Admin coach management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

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
from app.schemas.common import ErrorResponse
from app.services.coach_service import CoachService

router = APIRouter(prefix="/super-admin", tags=["Super Admin — Coaches"])

_ERROR_RESPONSES = {
    401: {"description": "Unauthenticated", "model": ErrorResponse},
    403: {"description": "Forbidden", "model": ErrorResponse},
    404: {"description": "Not found", "model": ErrorResponse},
    422: {"description": "Validation error", "model": ErrorResponse},
    500: {"description": "Server error", "model": ErrorResponse},
}


@router.get(
    "/coaches",
    response_model=CoachListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List coaches",
    description=(
        "Paginated list of coaches for Super Admin with search, status filter, "
        "and allow-listed sorting (e.g. sort=name:asc)."
    ),
    responses={200: {"description": "Coach list"}, **_ERROR_RESPONSES},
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
        description="Sort field and direction: field:asc|desc (name, email, organisation, team, status, created_at)",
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
    summary="Update coach",
    description="Update coach name, email, or team assignment.",
    responses={200: {"description": "Coach updated"}, **_ERROR_RESPONSES},
)
async def update_coach(
    coach_id: UUID,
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
    summary="Set coach status",
    description="Activate, deactivate, or remove a coach.",
    responses={200: {"description": "Coach status updated"}, **_ERROR_RESPONSES},
)
async def patch_coach_status(
    coach_id: UUID,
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