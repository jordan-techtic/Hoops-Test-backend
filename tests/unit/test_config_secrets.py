"""Tests for secret configuration handling."""

from pydantic import SecretStr

from app.core.config import Settings


def test_sendgrid_key_not_exposed_in_model_dump(settings_from_env, monkeypatch) -> None:
    """SendGrid API key must not appear in serialized settings output."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.super-secret-key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "noreply@example.com")
    settings = Settings()
    dumped = settings.model_dump()
    assert "SG.super-secret-key" not in str(dumped)
    assert settings.sendgrid_api_key is not None
    assert settings.sendgrid_api_key.get_secret_value() == "SG.super-secret-key"


def test_stripe_key_loaded_from_env(settings_from_env, monkeypatch) -> None:
    """Stripe API key is read from STRIPE_API_KEY environment variable."""
    monkeypatch.setenv("STRIPE_API_KEY", "sk_test_example")
    settings = Settings()
    assert settings.stripe_configured() is True
    assert settings.stripe_api_key == SecretStr("sk_test_example")


def test_sendgrid_configured_requires_from_email(settings_from_env, monkeypatch) -> None:
    """SendGrid is not considered configured without sender email."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.key")
    monkeypatch.delenv("SENDGRID_FROM_EMAIL", raising=False)
    settings = Settings()
    assert settings.sendgrid_configured() is False