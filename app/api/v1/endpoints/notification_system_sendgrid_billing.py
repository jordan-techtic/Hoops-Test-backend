"""Notification system SendGrid billing email dispatch."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.security import TokenPayload
from app.dependencies.billing_notifications import get_billing_email_dispatch_service
from app.dependencies.rbac import require_billing_email_dispatch
from app.schemas.billing_notification import (
    BillingEmailDispatchData,
    BillingEmailDispatchRequest,
)
from app.schemas.response import SuccessResponse
from app.services.billing_email_dispatch_service import BillingEmailDispatchService

router = APIRouter(
    prefix="/notification-system/notifications/sendgrid",
    tags=["Notification System - SendGrid Billing"],
)

COMMON_ERRORS: dict[int, dict] = {
    400: {
        "description": "SendGrid or billing template not configured",
        "content": {
            "application/json": {
                "example": {
                    "detail": {
                        "message": "SendGrid is not configured for billing emails",
                        "code": "BAD_REQUEST",
                    },
                },
            },
        },
    },
    401: {
        "description": "Missing or invalid bearer token",
        "content": {
            "application/json": {
                "example": {"detail": {"message": "Not authenticated", "code": "UNAUTHORIZED"}},
            },
        },
    },
    403: {
        "description": "Caller lacks billing email dispatch permission",
        "content": {
            "application/json": {
                "example": {
                    "detail": {
                        "message": "Billing email dispatch not permitted for this role",
                        "code": "FORBIDDEN",
                    },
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
                                "field": "user_email",
                                "message": "value is not a valid email address",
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


@router.post(
    "/billing",
    response_model=SuccessResponse[BillingEmailDispatchData],
    status_code=status.HTTP_200_OK,
    summary="Dispatch billing event email via SendGrid",
    description=(
        "Sends a transactional billing email (invoice, payment receipt, or dunning "
        "reminder) using the SendGrid dynamic template configured for the requested "
        "``event_type``. Restricted to Organisation admin and Super Admin roles via "
        "RBAC. Returns ``email_status`` of ``sent`` when SendGrid accepts the message, "
        "or ``failed`` when delivery fails."
    ),
    responses={
        200: {"description": "Dispatch attempted; see email_status in response data"},
        **COMMON_ERRORS,
    },
)
async def dispatch_billing_email(
    body: BillingEmailDispatchRequest,
    _actor: Annotated[TokenPayload, Depends(require_billing_email_dispatch)],
    service: Annotated[BillingEmailDispatchService, Depends(get_billing_email_dispatch_service)],
) -> SuccessResponse[BillingEmailDispatchData]:
    """Dispatch a billing notification email through SendGrid."""
    data = await service.dispatch_billing_email(body)
    if data.email_status == "sent":
        message = "Billing notification email sent successfully."
    else:
        message = "Billing notification email could not be delivered."
    return SuccessResponse(success=True, message=message, data=data)
