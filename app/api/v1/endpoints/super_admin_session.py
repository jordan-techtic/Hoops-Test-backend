"""Super Admin session check and renewal endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, status

from app.dependencies.rbac import require_super_admin
from app.schemas.response import SuccessResponse
from app.schemas.session import SessionData, SessionRenewRequest
from app.services.super_admin_session_service import SuperAdminSessionService

router = APIRouter(prefix="/super-admin/session", tags=["Super Admin - Session"])

COMMON_ERRORS: dict[int, dict] = {
    401: {
        "description": "Missing, invalid, or expired token",
        "content": {
            "application/json": {
                "example": {"detail": {"message": "Not authenticated", "code": "UNAUTHORIZED"}},
            },
        },
    },
    403: {
        "description": "Token is valid but not for a Super Admin",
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
                        "errors": [{"field": "token", "message": "Field required"}],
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


def get_super_admin_session_service() -> SuperAdminSessionService:
    """Provide a session service instance."""
    return SuperAdminSessionService()


@router.get(
    "",
    response_model=SuccessResponse[SessionData],
    status_code=status.HTTP_200_OK,
    summary="Check Super Admin session",
    description=(
        "Validates the bearer access token and returns remaining session lifetime. "
        "Requires a Super Admin access JWT (also enforced by session middleware)."
    ),
    responses={
        200: {"description": "Session is valid"},
        **COMMON_ERRORS,
    },
)
async def get_session(
    _admin: Annotated[object, Depends(require_super_admin)],
    service: Annotated[SuperAdminSessionService, Depends(get_super_admin_session_service)],
    authorization: Annotated[str | None, Header()] = None,
) -> SuccessResponse[SessionData]:
    """Return current session token metadata."""
    token = _extract_bearer_token(authorization)
    data = service.get_session_from_access_token(token)
    return SuccessResponse(
        success=True,
        message="Session is valid.",
        data=data,
    )


@router.post(
    "/renew",
    response_model=SuccessResponse[SessionData],
    status_code=status.HTTP_200_OK,
    summary="Renew Super Admin session",
    description=(
        "Accepts a Super Admin refresh JWT in the JSON body and returns a new access "
        "token with ``expires_in`` seconds. Returns 403 when the refresh token belongs "
        "to a non–Super Admin role."
    ),
    responses={
        200: {"description": "Session renewed"},
        **COMMON_ERRORS,
    },
)
async def renew_session(
    body: SessionRenewRequest,
    service: Annotated[SuperAdminSessionService, Depends(get_super_admin_session_service)],
) -> SuccessResponse[SessionData]:
    """Renew access token using a refresh token."""
    data = service.renew_session(body.token.strip())
    return SuccessResponse(
        success=True,
        message="Session renewed successfully.",
        data=data,
    )


def _extract_bearer_token(authorization: str | None) -> str:
    """Parse bearer token from Authorization header for session check."""
    from app.exceptions.http import UnauthorizedException

    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedException()
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise UnauthorizedException()
    return token