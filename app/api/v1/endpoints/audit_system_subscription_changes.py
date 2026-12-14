"""Audit system subscription change logging endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.security import TokenPayload
from app.dependencies.audit_system import get_subscription_audit_service
from app.dependencies.auth import get_current_user
from app.schemas.audit_log import (
    SubscriptionChangeAuditData,
    SubscriptionChangeAuditRequest,
)
from app.schemas.response import SuccessResponse
from app.services.subscription_audit_service import SubscriptionAuditService

router = APIRouter(prefix="/audit-system", tags=["Audit System - Subscription Changes"])


@router.post(
    "/subscription-changes",
    response_model=SuccessResponse[SubscriptionChangeAuditData],
    status_code=status.HTTP_201_CREATED,
    summary="Log subscription change",
    description=(
        "Records an immutable audit log entry for a subscription change, including "
        "the affected ``user_id``, ``change_details``, the authenticated actor (JWT "
        "subject), and a server-generated timestamp. Used for compliance and "
        "troubleshooting."
    ),
    responses={
        201: {"description": "Audit log entry created"},
        400: {
            "description": "Request could not be processed",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Bad request", "code": "BAD_REQUEST"},
                    },
                },
            },
        },
        401: {
            "description": "Missing or invalid bearer token",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Not authenticated", "code": "UNAUTHORIZED"},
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
                                    "field": "change_details",
                                    "message": "Field required",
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
                    "example": {
                        "detail": {"message": "Internal server error", "code": "INTERNAL_ERROR"},
                    },
                },
            },
        },
    },
)
async def log_subscription_change(
    body: SubscriptionChangeAuditRequest,
    actor: Annotated[TokenPayload, Depends(get_current_user)],
    service: Annotated[SubscriptionAuditService, Depends(get_subscription_audit_service)],
) -> SuccessResponse[SubscriptionChangeAuditData]:
    """Create an audit log row for a subscription change."""
    data = await service.log_subscription_change(body, actor)
    return SuccessResponse(
        success=True,
        message="Subscription change logged successfully.",
        data=data,
    )