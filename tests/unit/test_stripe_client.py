"""Unit tests for Stripe configuration client."""

from unittest.mock import MagicMock, patch

import pytest
import stripe

from app.clients.stripe_client import StripeClient
from app.core.config import Settings
from app.exceptions.http import IntegrationNotConfiguredError


def test_stripe_not_configured_raises(settings_from_env, monkeypatch) -> None:
    """Stripe operations fail closed when STRIPE_API_KEY is unset."""
    monkeypatch.delenv("STRIPE_API_KEY", raising=False)
    settings = Settings()
    client = StripeClient(settings=settings)
    with pytest.raises(IntegrationNotConfiguredError) as exc_info:
        client.verify_credentials()
    assert exc_info.value.code == "INTEGRATION_NOT_CONFIGURED"
    assert "sk_" not in str(exc_info.value.details)


@patch("app.clients.stripe_client.stripe.Account.retrieve")
def test_stripe_verify_uses_env_key(mock_retrieve, settings_from_env, monkeypatch) -> None:
    """Stripe SDK receives API key from settings, not hardcoded values."""
    monkeypatch.setenv("STRIPE_API_KEY", "sk_test_from_env")
    settings = Settings()
    mock_retrieve.return_value = MagicMock()
    client = StripeClient(settings=settings)
    result = client.verify_credentials()
    assert result.ok is True
    assert stripe.api_key == "sk_test_from_env"