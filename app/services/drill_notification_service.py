"""SendGrid-backed notifications for super-admin drill changes."""

from __future__ import annotations

import asyncio
import uuid
from typing import Literal

from loguru import logger

from app.clients.sendgrid_client import SendGridClient, SendGridClientError
from app.core.config import settings


class DrillNotificationService:
    """Dispatches drill lifecycle emails via SendGrid."""

    def __init__(self, client: SendGridClient | None = None) -> None:
        """
        Initialize notification service.

        Args:
            client: Optional SendGrid client override (for tests).
        """
        self._client = client or SendGridClient()

    def _recipient_list(self) -> list[str]:
        """Parse configured drill notification recipients."""
        raw = settings.sendgrid_drill_notification_to or ""
        return [email.strip() for email in raw.split(",") if email.strip()]

    async def notify_drill_change(
        self,
        *,
        drill_id: uuid.UUID,
        drill_name: str,
        event: Literal["created", "updated"],
    ) -> None:
        """
        Notify configured recipients about a drill create or update.

        Failures are logged but do not propagate to the API caller.

        Args:
            drill_id: Drill primary key.
            drill_name: Human-readable drill name.
            event: Whether the drill was created or updated.
        """
        recipients = self._recipient_list()
        if not self._client.is_configured or not recipients:
            logger.info(
                "Skipping drill {event} notification for {name}: SendGrid or recipients not configured",
                event=event,
                name=drill_name,
            )
            return

        template_id = settings.sendgrid_drill_update_template_id
        template_data = {
            "drill_id": str(drill_id),
            "drill_name": drill_name,
            "event": event,
            "status": "active",
            "description": f"Drill '{drill_name}' was {event}.",
            "link": "/super-admin/diagram-op-1",
        }
        subject = f"Drill {event}: {drill_name}"

        try:
            await asyncio.to_thread(
                self._send_sync,
                recipients,
                template_id,
                template_data,
                subject,
            )
        except SendGridClientError as exc:
            logger.warning("Drill notification failed: {}", exc)

    def _send_sync(
        self,
        recipients: list[str],
        template_id: str | None,
        template_data: dict,
        subject: str,
    ) -> None:
        """Run blocking SendGrid SDK calls on a worker thread."""
        if template_id:
            self._client.send_template_email(
                to_emails=recipients,
                template_id=template_id,
                dynamic_template_data=template_data,
            )
        else:
            html = (
                f"<p>{template_data['description']}</p>"
                f"<p>Drill id: {template_data['drill_id']}</p>"
            )
            self._client.send_plain_email(
                to_emails=recipients,
                subject=subject,
                html_content=html,
            )