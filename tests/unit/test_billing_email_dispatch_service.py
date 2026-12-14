"""Unit tests for billing SendGrid dispatch service."""

from unittest.mock import MagicMock

import pytest

from app.clients.sendgrid_client import SendGridClient, SendGridClientError
from app.exceptions.http import BadRequestException
from app.schemas.billing_notification import BillingEmailDispatchRequest
from app.services.billing_email_dispatch_service import BillingEmailDispatchService


@pytest.fixture
def sendgrid_client() -> MagicMock:
    """Configured SendGrid client mock."""
    client = MagicMock(spec=SendGridClient)
    client.is_configured = True
    return client


@pytest.mark.asyncio
async def test_dispatch_sent(monkeypatch, sendgrid_client: MagicMock) -> None:
    """Successful SendGrid call returns email_status sent."""
    monkeypatch.setattr(
        "app.services.billing_email_dispatch_service.settings.sendgrid_billing_invoice_template_id",
        "tmpl-invoice",
    )
    service = BillingEmailDispatchService(client=sendgrid_client)
    body = BillingEmailDispatchRequest(event_type="invoice", user_email="user@example.com")
    result = await service.dispatch_billing_email(body)
    assert result.email_status == "sent"
    sendgrid_client.send_template_email.assert_called_once()
    call_kwargs = sendgrid_client.send_template_email.call_args.kwargs
    assert call_kwargs["template_id"] == "tmpl-invoice"
    assert call_kwargs["to_emails"] == ["user@example.com"]


@pytest.mark.asyncio
async def test_dispatch_failed_on_sendgrid_error(monkeypatch, sendgrid_client: MagicMock) -> None:
    """SendGrid failures return email_status failed without raising."""
    monkeypatch.setattr(
        "app.services.billing_email_dispatch_service.settings.sendgrid_billing_receipt_template_id",
        "tmpl-receipt",
    )
    sendgrid_client.send_template_email.side_effect = SendGridClientError("boom")
    service = BillingEmailDispatchService(client=sendgrid_client)
    body = BillingEmailDispatchRequest(event_type="receipt", user_email="user@example.com")
    result = await service.dispatch_billing_email(body)
    assert result.email_status == "failed"


@pytest.mark.asyncio
async def test_dispatch_raises_when_sendgrid_not_configured(sendgrid_client: MagicMock) -> None:
    """Missing SendGrid configuration raises 400."""
    sendgrid_client.is_configured = False
    service = BillingEmailDispatchService(client=sendgrid_client)
    body = BillingEmailDispatchRequest(event_type="dunning", user_email="user@example.com")
    with pytest.raises(BadRequestException):
        await service.dispatch_billing_email(body)


@pytest.mark.asyncio
async def test_dispatch_raises_when_template_missing(monkeypatch, sendgrid_client: MagicMock) -> None:
    """Missing event template configuration raises 400."""
    monkeypatch.setattr(
        "app.services.billing_email_dispatch_service.settings.sendgrid_billing_dunning_template_id",
        None,
    )
    service = BillingEmailDispatchService(client=sendgrid_client)
    body = BillingEmailDispatchRequest(event_type="dunning", user_email="user@example.com")
    with pytest.raises(BadRequestException):
        await service.dispatch_billing_email(body)