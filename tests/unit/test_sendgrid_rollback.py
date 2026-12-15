"""Rollback runbook verification tests."""

from pathlib import Path

import pytest

from app.clients.sendgrid_client import SendGridClient
from app.core.config import Settings
from app.exceptions.http import IntegrationNotConfiguredError


def test_rollback_runbook_exists() -> None:
    """Rollback documentation is present in the repository."""
    path = Path("docs/runbooks/sendgrid_configuration_rollback.md")
    assert path.is_file()
    content = path.read_text(encoding="utf-8")
    assert "SENDGRID_API_KEY" in content
    assert "Redeploy" in content or "restart" in content


def test_missing_sendgrid_after_rollback_fails_closed(
    settings_from_env,
    monkeypatch,
) -> None:
    """Simulates rollback to unset SendGrid vars: application must not send."""
    monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
    monkeypatch.delenv("SENDGRID_FROM_EMAIL", raising=False)
    settings = Settings()
    assert settings.sendgrid_configured() is False
    client = SendGridClient(settings=settings)
    with pytest.raises(IntegrationNotConfiguredError):
        client.send_plain_text("user@example.com", "t", "b")