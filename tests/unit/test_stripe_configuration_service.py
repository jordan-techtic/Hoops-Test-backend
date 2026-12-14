"""Unit tests for Stripe configuration service."""

from unittest.mock import patch

import pytest

from app.services.stripe_configuration_service import (
    StripeConfigurationError,
    StripeConfigurationService,
)


def test_verify_authentication_uses_resolved_api_key() -> None:
    """Authentication check delegates to StripeClient."""
    service = StripeConfigurationService()
    with patch.object(service, "resolve_api_key", return_value="sk_test"):
        with patch("app.services.stripe_configuration_service.StripeClient") as mock_cls:
            mock_cls.return_value.verify_connection.return_value = {"id": "acct_1"}
            summary = service.verify_authentication()
    assert summary["id"] == "acct_1"


def test_simulate_webhook_event_verifies_and_handles() -> None:
    """Webhook simulation constructs signed payload and dispatches handler."""
    service = StripeConfigurationService()
    with patch.object(service, "resolve_api_key", return_value="sk_test"):
        with patch.object(service, "resolve_webhook_secret", return_value="whsec_test"):
            with patch("app.services.stripe_configuration_service.stripe.Webhook.generate_test_header") as mock_header:
                mock_header.return_value = "t=1,v1=abc"
                with patch("app.services.stripe_configuration_service.StripeClient") as mock_cls:
                    instance = mock_cls.return_value
                    instance.construct_webhook_event.return_value = {
                        "id": "evt_test",
                        "type": "payment_intent.payment_failed",
                    }
                    result = service.simulate_webhook_event()
    assert result["verified"] is True
    instance.handle_webhook.assert_called_once()


def test_resolve_api_key_missing_raises() -> None:
    """Missing API key raises configuration error."""
    service = StripeConfigurationService()
    with patch("app.services.stripe_configuration_service.settings.stripe_api_key", None):
        with patch(
            "app.services.stripe_configuration_service.get_secrets_management_service",
            side_effect=RuntimeError("missing"),
        ):
            with pytest.raises(StripeConfigurationError):
                service.resolve_api_key()