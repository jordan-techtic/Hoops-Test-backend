"""Super Admin audit log management endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.dependencies.rbac import require_super_admin
from app.dependencies.super_admin_audit import get_super_admin_audit_log_service
from app.schemas.audit_log import AuditLogListData, audit_log_pagination_query
from app.schemas.pagination import PaginationParams
from app.schemas.response import SuccessResponse
from app.services.super_admin_audit_log_service import SuperAdminAuditLogService

router = APIRouter(
    prefix="/super-admin/audit-logs",
    tags=["Super Admin - Audit Logs"],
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
                                "field": "limit",
                                "message": "Input should be less than or equal to 100",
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
    response_model=SuccessResponse[AuditLogListData],
    status_code=status.HTTP_200_OK,
    summary="List audit logs",
    description=(
        "Returns a paginated list of platform audit logs for Super Admins. "
        "Supports ``search`` across action text, actor id, user id, and log id; "
        "``page`` and ``limit`` (max 100); and allow-listed ``sort`` "
        "(``created_at``, ``user_id``, ``log_id``). Each entry includes "
        "``log_id``, ``action``, ``user_id``, and ``timestamp``. The "
        "``data.audit_logs`` array mirrors ``data.items`` for mobile clients."
    ),
    responses={
        200: {"description": "Paginated audit logs returned"},
        **COMMON_ERRORS,
    },
)
async def list_audit_logs(
    _admin: Annotated[object, Depends(require_super_admin)],
    params: Annotated[PaginationParams, Depends(audit_log_pagination_query)],
    service: Annotated[SuperAdminAuditLogService, Depends(get_super_admin_audit_log_service)],
) -> SuccessResponse[AuditLogListData]:
    """List audit logs with search and pagination."""
    data = await service.list_audit_logs(params)
    message = (
        "No audit logs match your filters."
        if data.total == 0
        else "Audit logs loaded successfully."
    )
    return SuccessResponse(success=True, message=message, data=data)