"""System SendGrid webhook and sync endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import get_current_user
from app.dependencies.sendgrid_integration import get_sendgrid_integration_service
from app.schemas.common import OPENAPI_ERRORS_PUBLIC, OPENAPI_ERRORS_SYNC, ErrorResponse
from app.schemas.sendgrid import (
    SendGridSyncResultData,
    SendGridSyncSuccessResponse,
    SendGridWebhookRequest,
    SendGridWebhookResultData,
    SendGridWebhookSuccessResponse,
)
from app.services.sendgrid_integration_service import SendGridIntegrationService

router = APIRouter(prefix="/system/sendgrid", tags=["System — SendGrid"])


@router.post(
    "/webhook",
    response_model=SendGridWebhookSuccessResponse,
    status_code=status.HTTP_200_OK,
    operation_id="postSendGridWebhook",
    summary="Receive SendGrid email status webhook",
    description=(
        "Public endpoint (no Bearer token) that ingests SendGrid delivery status events "
        "and persists them to `email_status_updates` for downstream UI consumption. "
        "Configure this URL in SendGrid Event Webhook settings. Retries database writes "
        "up to three times on transient failures."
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
        400: {
            "description": "Malformed JSON request body",
            "model": ErrorResponse,
        },
        422: OPENAPI_ERRORS_PUBLIC[422],
        500: OPENAPI_ERRORS_PUBLIC[500],
        503: OPENAPI_ERRORS_PUBLIC[503],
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
    operation_id="postSendGridSync",
    summary="Sync email statuses from SendGrid",
    description=(
        "Authenticated endpoint (Bearer JWT required) for scheduled jobs. Queries SendGrid "
        "for recipient addresses already tracked in the database and records any new delivery "
        "statuses. Returns HTTP 503 when SendGrid credentials are not configured."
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
        **OPENAPI_ERRORS_SYNC,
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