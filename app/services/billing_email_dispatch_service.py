"""SendGrid billing notification dispatch for the notification system."""

from __future__ import annotations

import asyncio
from typing import Any

from loguru import logger

from app.clients.sendgrid_client import SendGridClient, SendGridClientError
from app.core.config import settings
from app.exceptions.http import BadRequestException
from app.schemas.billing_notification import (
    BillingEmailDispatchData,
    BillingEmailDispatchRequest,
    BillingEventType,
)

_TEMPLATE_SETTING_BY_EVENT: dict[BillingEventType, str] = {
    "invoice": "sendgrid_billing_invoice_template_id",
    "receipt": "sendgrid_billing_receipt_template_id",
    "dunning": "sendgrid_billing_dunning_template_id",
}

_EVENT_DESCRIPTION: dict[BillingEventType, str] = {
    "invoice": "Invoice notification",
    "receipt": "Payment receipt notification",
    "dunning": "Payment reminder notification",
}


class BillingEmailDispatchService:
    """Dispatch transactional billing emails using SendGrid dynamic templates."""

    def __init__(self, client: SendGridClient | None = None) -> None:
        """Initialize with optional SendGrid client override."""
        self._client = client or SendGridClient()

    def _template_id_for_event(self, event_type: BillingEventType) -> str | None:
        """Resolve configured SendGrid template id for a billing event."""
        attr = _TEMPLATE_SETTING_BY_EVENT[event_type]
        return getattr(settings, attr)

    def _validate_configuration(self, event_type: BillingEventType) -> str:
        """
        Ensure SendGrid and the event template are configured.

        Returns:
            Template id string.

        Raises:
            BadRequestException: When configuration is incomplete.
        """
        if not self._client.is_configured:
            raise BadRequestException("SendGrid is not configured for billing emails")
        template_id = self._template_id_for_event(event_type)
        if not template_id:
            raise BadRequestException(
                f"SendGrid template is not configured for billing event '{event_type}'",
            )
        return template_id

    def _dispatch_sync(self, body: BillingEmailDispatchRequest) -> BillingEmailDispatchData:
        """Synchronous SendGrid dispatch (run in thread pool from async routes)."""
        template_id = self._validate_configuration(body.event_type)
        dynamic_data: dict[str, Any] = {
            "event_type": body.event_type,
            "user_email": str(body.user_email),
            "description": _EVENT_DESCRIPTION[body.event_type],
        }
        try:
            self._client.send_template_email(
                to_emails=[str(body.user_email)],
                template_id=template_id,
                dynamic_template_data=dynamic_data,
            )
            return BillingEmailDispatchData(
                event_type=body.event_type,
                user_email=body.user_email,
                email_status="sent",
                description=f"{_EVENT_DESCRIPTION[body.event_type]} sent",
                status="completed",
                message="Email accepted by SendGrid",
            )
        except SendGridClientError as exc:
            logger.warning(
                "Billing email dispatch failed event={event} email={email}",
                event=body.event_type,
                email=body.user_email,
            )
            return BillingEmailDispatchData(
                event_type=body.event_type,
                user_email=body.user_email,
                email_status="failed",
                description=f"{_EVENT_DESCRIPTION[body.event_type]} could not be delivered",
                status="completed",
                message="SendGrid rejected or failed to send the email",
            )

    async def dispatch_billing_email(
        self,
        body: BillingEmailDispatchRequest,
    ) -> BillingEmailDispatchData:
        """
        Send a billing notification email for the given event type.

        Args:
            body: Validated dispatch request.

        Returns:
            Dispatch result with ``email_status`` of sent or failed.
        """
        return await asyncio.to_thread(self._dispatch_sync, body)