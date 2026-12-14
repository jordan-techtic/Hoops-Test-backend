"""Unit tests for drill SendGrid notifications."""

from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.clients.sendgrid_client import SendGridClient
from app.services.drill_notification_service import DrillNotificationService


@pytest.mark.asyncio
async def test_notify_skips_when_not_configured(monkeypatch) -> None:
    """Does not call SendGrid when client is not configured."""
    client = MagicMock(spec=SendGridClient)
    client.is_configured = False
    service = DrillNotificationService(client=client)
    monkeypatch.setattr(
        "app.services.drill_notification_service.settings.sendgrid_drill_notification_to",
        "admin@example.com",
    )
    await service.notify_drill_change(
        drill_id=uuid4(),
        drill_name="Fast Break",
        event="updated",
    )
    client.send_template_email.assert_not_called()
    client.send_plain_email.assert_not_called()


@pytest.mark.asyncio
async def test_notify_uses_template_when_configured(monkeypatch) -> None:
    """Sends template email when template id is set."""
    client = MagicMock(spec=SendGridClient)
    client.is_configured = True
    service = DrillNotificationService(client=client)
    monkeypatch.setattr(
        "app.services.drill_notification_service.settings.sendgrid_drill_notification_to",
        "admin@example.com",
    )
    monkeypatch.setattr(
        "app.services.drill_notification_service.settings.sendgrid_drill_update_template_id",
        "d-template-1",
    )
    drill_id = uuid4()
    await service.notify_drill_change(
        drill_id=drill_id,
        drill_name="Fast Break",
        event="updated",
    )
    client.send_template_email.assert_called_once()
    kwargs = client.send_template_email.call_args.kwargs
    assert kwargs["template_id"] == "d-template-1"
    assert kwargs["to_emails"] == ["admin@example.com"]