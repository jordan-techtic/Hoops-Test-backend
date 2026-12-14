"""Unit tests for shared EmailService."""

from unittest.mock import MagicMock

import pytest

from app.clients.sendgrid_client import SendGridClient, SendGridClientError
from app.services.email_service import EmailService


@pytest.fixture
def sendgrid_client() -> MagicMock:
    """Configured SendGrid client mock."""
    client = MagicMock(spec=SendGridClient)
    client.is_configured = True
    return client


def test_send_email_success(sendgrid_client: MagicMock) -> None:
    """SendGrid accept returns True."""
    service = EmailService(client=sendgrid_client)
    assert service.send_email("coach@example.com", "Billing update", "Hello") is True
    sendgrid_client.send_plain_email.assert_called_once()
    kwargs = sendgrid_client.send_plain_email.call_args.kwargs
    assert kwargs["to_emails"] == ["coach@example.com"]
    assert kwargs["subject"] == "Billing update"
    assert "Hello" in kwargs["html_content"]


def test_send_email_sendgrid_error_returns_false(sendgrid_client: MagicMock) -> None:
    """SendGrid failures are handled and return False."""
    sendgrid_client.send_plain_email.side_effect = SendGridClientError("API error")
    service = EmailService(client=sendgrid_client)
    assert service.send_email("user@example.com", "Subject", "Body") is False


def test_send_email_invalid_recipient(sendgrid_client: MagicMock) -> None:
    """Invalid addresses do not call SendGrid."""
    service = EmailService(client=sendgrid_client)
    assert service.send_email("not-an-email", "Subject", "Body") is False
    sendgrid_client.send_plain_email.assert_not_called()


def test_send_email_empty_subject(sendgrid_client: MagicMock) -> None:
    """Empty subject is rejected without calling SendGrid."""
    service = EmailService(client=sendgrid_client)
    assert service.send_email("user@example.com", "   ", "Body") is False
    sendgrid_client.send_plain_email.assert_not_called()


def test_send_email_not_configured(sendgrid_client: MagicMock) -> None:
    """Unconfigured SendGrid returns False."""
    sendgrid_client.is_configured = False
    service = EmailService(client=sendgrid_client)
    assert service.send_email("user@example.com", "Subject", "Body") is False
    sendgrid_client.send_plain_email.assert_not_called()


def test_send_bulk_emails_all_success(sendgrid_client: MagicMock) -> None:
    """Bulk send returns empty failed list when all succeed."""
    service = EmailService(client=sendgrid_client)
    failed = service.send_bulk_emails(
        ["a@example.com", "b@example.com"],
        "Notice",
        "Shared body",
    )
    assert failed == []
    assert sendgrid_client.send_plain_email.call_count == 2


def test_send_bulk_emails_partial_failure(sendgrid_client: MagicMock) -> None:
    """Failed recipients are returned from bulk send."""

    def side_effect(**kwargs):
        if kwargs["to_emails"] == ["bad@example.com"]:
            raise SendGridClientError("rejected")

    sendgrid_client.send_plain_email.side_effect = side_effect
    service = EmailService(client=sendgrid_client)
    failed = service.send_bulk_emails(
        ["good@example.com", "bad@example.com"],
        "Billing",
        "Text",
    )
    assert failed == ["bad@example.com"]


def test_send_bulk_emails_deduplicates_recipients(sendgrid_client: MagicMock) -> None:
    """Duplicate addresses are only sent once."""
    service = EmailService(client=sendgrid_client)
    failed = service.send_bulk_emails(
        ["User@Example.com", "user@example.com"],
        "Subject",
        "Body",
    )
    assert failed == []
    assert sendgrid_client.send_plain_email.call_count == 1


def test_send_bulk_emails_skips_blank_entries(sendgrid_client: MagicMock) -> None:
    """Blank recipient strings are ignored."""
    service = EmailService(client=sendgrid_client)
    failed = service.send_bulk_emails(["", "  ", "ok@example.com"], "S", "B")
    assert failed == []
    assert sendgrid_client.send_plain_email.call_count == 1