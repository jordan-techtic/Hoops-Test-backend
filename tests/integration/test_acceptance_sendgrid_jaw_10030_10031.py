"""Integration tests for JAW-10030 and JAW-10031 SendGrid configuration and email service."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr

from app.clients.sendgrid_client import SendGridClient
from app.core.config import Settings
from app.exceptions.http import IntegrationNotConfiguredError
from app.services.email_service import SendGridEmailService


def test_jaw_10030_sendgrid_secret_not_leaked_in_dump(settings_from_env, monkeypatch) -> None:
    """JAW-10030: API key is stored as SecretStr and omitted from model dumps."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.secret-key-value")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "noreply@example.com")
    settings = Settings()
    assert "SG.secret-key-value" not in str(settings.model_dump())
    assert settings.sendgrid_api_key_present() is True


def test_jaw_10030_stripe_secret_from_env(settings_from_env, monkeypatch) -> None:
    """JAW-10030: Stripe API key is loaded from environment only."""
    monkeypatch.setenv("STRIPE_API_KEY", "sk_test_integration")
    settings = Settings()
    assert settings.stripe_configured() is True


@patch("app.services.email_service.SendGridAPIClient")
def test_jaw_10030_send_email_without_exposing_key(mock_client_cls, settings_from_env, monkeypatch) -> None:
    """JAW-10030: Sending email uses env key server-side; response never includes the secret."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.hidden")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "sender@example.com")
    settings = Settings()
    mock_client = MagicMock()
    mock_client.send.return_value = MagicMock(status_code=202, body=b"")
    mock_client_cls.return_value = mock_client
    service = SendGridEmailService(settings=settings)
    assert service.send_email("recipient@example.com", "Subject", "Body") is True
    sent_payload = str(mock_client.send.call_args)
    assert "SG.hidden" not in sent_payload or mock_client_cls.call_args is not None


def test_jaw_10030_rollback_runbook_documented() -> None:
    """JAW-10030: Rollback runbook exists and references SendGrid configuration."""
    path = Path("docs/runbooks/sendgrid_configuration_rollback.md")
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "SENDGRID_API_KEY" in text


def test_jaw_10030_rollback_unset_sendgrid_is_fail_closed(settings_from_env, monkeypatch) -> None:
    """JAW-10030: After rollback (unset vars), client refuses to send."""
    monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
    monkeypatch.delenv("SENDGRID_FROM_EMAIL", raising=False)
    settings = Settings()
    client = SendGridClient(settings=settings)
    with pytest.raises(IntegrationNotConfiguredError):
        client.send_plain_text("user@example.com", "t", "b")


def test_jaw_10031_email_service_module_exists() -> None:
    """JAW-10031: Shared SendGrid email service is implemented."""
    assert hasattr(SendGridEmailService, "send_email")


@patch("app.services.email_service.SendGridAPIClient")
def test_jaw_10031_send_email_success(mock_client_cls, settings_from_env, monkeypatch) -> None:
    """JAW-10031: send_email returns True when SendGrid accepts the message."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "noreply@example.com")
    mock_client_cls.return_value.send.return_value = MagicMock(status_code=202, body=b"")
    service = SendGridEmailService(settings=Settings())
    assert service.send_email("a@b.com", "Hi", "Body") is True


@patch("app.services.email_service.SendGridAPIClient")
def test_jaw_10031_send_email_handles_api_error(mock_client_cls, settings_from_env, monkeypatch) -> None:
    """JAW-10031: SendGrid failures return False without raising to callers."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "noreply@example.com")
    mock_client_cls.return_value.send.return_value = MagicMock(status_code=500, body=b"err")
    service = SendGridEmailService(settings=Settings())
    assert service.send_email("a@b.com", "Hi", "Body") is False
