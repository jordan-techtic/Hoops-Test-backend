"""System SendGrid webhook and sync endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import get_current_user
from app.dependencies.sendgrid_integration import get_sendgrid_integration_service
from app.schemas.common import ErrorResponse
from app.schemas.sendgrid import (
    SendGridSyncSuccessResponse,
    SendGridSyncResultData,
    SendGridWebhookRequest,
    SendGridWebhookResultData,
    SendGridWebhookSuccessResponse,
)
from app.services.sendgrid_integration_service import SendGridIntegrationService

router = APIRouter(prefix="/system/sendgrid", tags=["System — SendGrid"])

_ERROR_RESPONSES = {
    401: {
        "description": "Missing or invalid authentication",
        "model": ErrorResponse,
    },
    422: {
        "description": "Validation error",
        "model": ErrorResponse,
    },
    500: {
        "description": "Server error",
        "model": ErrorResponse,
    },
    503: {
        "description": "SendGrid integration not configured",
        "model": ErrorResponse,
    },
}


@router.post(
    "/webhook",
    response_model=SendGridWebhookSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Receive SendGrid email status webhook",
    description=(
        "Public endpoint that ingests SendGrid delivery status events and stores them "
        "in `email_status_updates` for UI consumption. Retries persistence on transient failures."
    ),
    responses={
        200: {
            "description": "Webhook processed successfully",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "Webhook processed successfully.",
                        "data": {
                            "email": "user@example.com",
                            "event": "delivered",
                            "status": "delivered",
                        },
                    }
                }
            },
        },
        400: {"description": "Malformed request", "model": ErrorResponse},
        **_ERROR_RESPONSES,
    },
)
async def sendgrid_webhook(
    body: SendGridWebhookRequest,
    service: Annotated[SendGridIntegrationService, Depends(get_sendgrid_integration_service)],
) -> SendGridWebhookSuccessResponse:
    """Process a SendGrid status webhook payload."""
    row = await service.process_webhook(body)
    return SendGridWebhookSuccessResponse(
        message="Webhook processed successfully.",
        data=SendGridWebhookResultData(
            email=row.email,
            event=row.event,
            status=row.status,
        ),
    )


@router.post(
    "/sync",
    response_model=SendGridSyncSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Sync email statuses from SendGrid",
    description=(
        "Authenticated endpoint intended for scheduled jobs. Queries SendGrid for "
        "known recipient addresses and records any new statuses in the database."
    ),
    responses={
        200: {
            "description": "Sync completed successfully",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "Email statuses synced successfully.",
                        "data": {"synced_count": 2},
                    }
                }
            },
        },
        401: _ERROR_RESPONSES[401],
        500: _ERROR_RESPONSES[500],
        503: _ERROR_RESPONSES[503],
    },
)
async def sendgrid_sync(
    _user: Annotated[dict, Depends(get_current_user)],
    service: Annotated[SendGridIntegrationService, Depends(get_sendgrid_integration_service)],
) -> SendGridSyncSuccessResponse:
    """Run SendGrid status sync for tracked recipient emails."""
    synced_count = await service.sync_statuses()
    return SendGridSyncSuccessResponse(
        message="Email statuses synced successfully.",
        data=SendGridSyncResultData(synced_count=synced_count),
    )