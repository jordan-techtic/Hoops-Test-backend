"""Unit tests for SendGrid email service."""

from unittest.mock import MagicMock, patch

import pytest

from app.clients.sendgrid_client import SendGridClient, SendGridSendResult
from app.core.config import Settings
from app.exceptions.http import IntegrationNotConfiguredError
from app.services.email_service import SendGridEmailService


def test_send_email_success(settings_from_env, monkeypatch) -> None:
    """send_email returns True when SendGrid accepts the message."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.test-key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "sender@example.com")
    mock_client = MagicMock(spec=SendGridClient)
    mock_client.send_plain_text.return_value = SendGridSendResult(ok=True, status_code=202)
    service = SendGridEmailService(client=mock_client)
    assert service.send_email("user@example.com", "Hi", "Body") is True
    mock_client.send_plain_text.assert_called_once_with(
        to="user@example.com",
        subject="Hi",
        body="Body",
    )


def test_send_email_sendgrid_failure_returns_false(settings_from_env, monkeypatch) -> None:
    """send_email returns False when SendGrid returns a non-success status."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.test-key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "sender@example.com")
    mock_client = MagicMock(spec=SendGridClient)
    mock_client.send_plain_text.return_value = SendGridSendResult(ok=False, status_code=500)
    service = SendGridEmailService(client=mock_client)
    assert service.send_email("user@example.com", "Hi", "Body") is False


def test_send_email_missing_config_raises(settings_from_env, monkeypatch) -> None:
    """Missing SendGrid configuration raises IntegrationNotConfiguredError."""
    monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
    monkeypatch.delenv("SENDGRID_FROM_EMAIL", raising=False)
    settings = Settings()
    client = SendGridClient(settings=settings)
    service = SendGridEmailService(client=client)
    with pytest.raises(IntegrationNotConfiguredError) as exc_info:
        service.send_email("user@example.com", "Hi", "Body")
    assert exc_info.value.code == "INTEGRATION_NOT_CONFIGURED"
    assert "SG." not in exc_info.value.message


def test_send_email_invalid_recipient_returns_false() -> None:
    """Invalid recipient addresses fail gracefully without calling SendGrid."""
    mock_client = MagicMock(spec=SendGridClient)
    service = SendGridEmailService(client=mock_client)
    assert service.send_email("not-an-email", "Hi", "Body") is False
    mock_client.send_plain_text.assert_not_called()


def test_send_email_empty_fields_returns_false() -> None:
    """Empty to, subject, or body returns False without calling SendGrid."""
    mock_client = MagicMock(spec=SendGridClient)
    service = SendGridEmailService(client=mock_client)
    assert service.send_email("", "Hi", "Body") is False
    assert service.send_email("user@example.com", "  ", "Body") is False
    mock_client.send_plain_text.assert_not_called()


def test_send_email_client_exception_returns_false() -> None:
    """Unexpected client exceptions are handled and return False."""
    mock_client = MagicMock(spec=SendGridClient)
    mock_client.send_plain_text.side_effect = RuntimeError("network down")
    service = SendGridEmailService(client=mock_client)
    assert service.send_email("user@example.com", "Hi", "Body") is False


@patch("app.clients.sendgrid_client.SendGridAPIClient")
def test_send_email_uses_env_key_not_hardcoded(
    mock_sg_class,
    settings_from_env,
    monkeypatch,
) -> None:
    """SendGrid client is constructed with the API key from settings only."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.from-env-only")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "sender@example.com")
    settings = Settings()
    mock_response = MagicMock()
    mock_response.status_code = 202
    mock_sg_class.return_value.send.return_value = mock_response
    client = SendGridClient(settings=settings)
    result = client.send_plain_text("user@example.com", "Subject", "Text")
    assert result.ok is True
    mock_sg_class.assert_called_once_with("SG.from-env-only")


@patch("app.clients.sendgrid_client.SendGridAPIClient")
def test_sendgrid_client_sdk_exception_returns_false(mock_sg_class, settings_from_env, monkeypatch) -> None:
    """SendGrid SDK exceptions map to failed send results."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.test-key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "sender@example.com")
    settings = Settings()
    mock_sg_class.return_value.send.side_effect = Exception("SendGrid outage")
    client = SendGridClient(settings=settings)
    result = client.send_plain_text("user@example.com", "Subject", "Text")
    assert result.ok is False
    assert result.status_code is None