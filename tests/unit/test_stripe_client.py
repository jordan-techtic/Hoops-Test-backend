"""Unit tests for StripeClient."""

from unittest.mock import patch

import pytest
import stripe

from app.services.stripe_client import StripeClient, StripeClientError


@pytest.fixture
def api_key_patch():
    """Patch settings with a test Stripe API key."""
    with patch("app.services.stripe_client.settings.stripe_api_key", "sk_test_key"):
        yield


def test_client_requires_api_key() -> None:
    """Constructor fails when STRIPE_API_KEY is not configured."""
    with patch("app.services.stripe_client.settings.stripe_api_key", None):
        with pytest.raises(StripeClientError, match="STRIPE_API_KEY"):
            StripeClient()


def test_verify_connection_success(api_key_patch) -> None:
    """verify_connection returns account data on success."""
    with patch("app.services.stripe_client.stripe.Account.retrieve") as mock_retrieve:
        mock_retrieve.return_value = {"id": "acct_123", "charges_enabled": True}
        client = StripeClient()
        result = client.verify_connection()
    assert result["id"] == "acct_123"
    mock_retrieve.assert_called_once()


def test_verify_connection_raises_on_stripe_error(api_key_patch) -> None:
    """Account retrieve failures are wrapped in StripeClientError."""
    with patch(
        "app.services.stripe_client.stripe.Account.retrieve",
        side_effect=stripe.error.AuthenticationError("invalid key"),
    ):
        client = StripeClient()
        with pytest.raises(StripeClientError, match="authentication failed"):
            client.verify_connection()


def test_create_customer_success(api_key_patch) -> None:
    """create_customer returns the Stripe customer object as a dict."""
    with patch("app.services.stripe_client.stripe.Customer.create") as mock_create:
        mock_create.return_value = {"id": "cus_123", "email": "user@example.com"}
        client = StripeClient()
        result = client.create_customer({"email": "user@example.com"})
    assert result["id"] == "cus_123"
    mock_create.assert_called_once_with(email="user@example.com")


def test_create_customer_raises_on_stripe_error(api_key_patch) -> None:
    """Stripe API errors are wrapped in StripeClientError."""
    with patch(
        "app.services.stripe_client.stripe.Customer.create",
        side_effect=stripe.error.StripeError("boom"),
    ):
        client = StripeClient()
        with pytest.raises(StripeClientError, match="customer"):
            client.create_customer({"email": "a@example.com"})


def test_create_subscription_success(api_key_patch) -> None:
    """create_subscription binds customer and price."""
    with patch("app.services.stripe_client.stripe.Subscription.create") as mock_create:
        mock_create.return_value = {"id": "sub_123", "status": "active"}
        client = StripeClient()
        result = client.create_subscription("cus_abc", "price_monthly")
    assert result["id"] == "sub_123"
    mock_create.assert_called_once_with(
        customer="cus_abc",
        items=[{"price": "price_monthly"}],
    )


def test_create_subscription_raises_on_stripe_error(api_key_patch) -> None:
    """Subscription creation failures raise StripeClientError."""
    with patch(
        "app.services.stripe_client.stripe.Subscription.create",
        side_effect=stripe.error.InvalidRequestError("bad plan", "plan"),
    ):
        client = StripeClient()
        with pytest.raises(StripeClientError, match="subscription"):
            client.create_subscription("cus_abc", "price_invalid")


def test_cancel_subscription_success(api_key_patch) -> None:
    """cancel_subscription returns cancelled subscription payload."""
    with patch("app.services.stripe_client.stripe.Subscription.cancel") as mock_cancel:
        mock_cancel.return_value = {"id": "sub_123", "status": "canceled"}
        client = StripeClient()
        result = client.cancel_subscription("sub_123")
    assert result["status"] == "canceled"
    mock_cancel.assert_called_once_with("sub_123")


def test_cancel_subscription_raises_on_stripe_error(api_key_patch) -> None:
    """Cancel failures raise StripeClientError."""
    with patch(
        "app.services.stripe_client.stripe.Subscription.cancel",
        side_effect=stripe.error.StripeError("already canceled"),
    ):
        client = StripeClient()
        with pytest.raises(StripeClientError, match="cancel"):
            client.cancel_subscription("sub_missing")


def test_construct_webhook_event_success(api_key_patch) -> None:
    """construct_webhook_event returns parsed event dict."""
    event = {"id": "evt_1", "type": "invoice.payment_succeeded"}
    with patch("app.services.stripe_client.settings.stripe_webhook_secret", "whsec_test"):
        with patch(
            "app.services.stripe_client.stripe.Webhook.construct_event",
            return_value=event,
        ) as mock_construct:
            client = StripeClient()
            result = client.construct_webhook_event(b"{}", "sig_header")
    assert result["id"] == "evt_1"
    mock_construct.assert_called_once_with(b"{}", "sig_header", "whsec_test")


def test_construct_webhook_event_missing_secret(api_key_patch) -> None:
    """Missing webhook secret raises StripeClientError."""
    with patch("app.services.stripe_client.settings.stripe_webhook_secret", None):
        client = StripeClient()
        with pytest.raises(StripeClientError, match="WEBHOOK_SECRET"):
            client.construct_webhook_event(b"{}", "sig")


def test_construct_webhook_event_invalid_signature(api_key_patch) -> None:
    """Invalid signatures raise StripeClientError."""
    with patch("app.services.stripe_client.settings.stripe_webhook_secret", "whsec_test"):
        with patch(
            "app.services.stripe_client.stripe.Webhook.construct_event",
            side_effect=stripe.error.SignatureVerificationError("bad sig", "sig"),
        ):
            client = StripeClient()
            with pytest.raises(StripeClientError, match="signature"):
                client.construct_webhook_event(b"{}", "sig", "whsec_test")


def test_construct_webhook_event_invalid_payload(api_key_patch) -> None:
    """Malformed payload raises StripeClientError."""
    with patch("app.services.stripe_client.settings.stripe_webhook_secret", "whsec_test"):
        with patch(
            "app.services.stripe_client.stripe.Webhook.construct_event",
            side_effect=ValueError("invalid json"),
        ):
            client = StripeClient()
            with pytest.raises(StripeClientError, match="payload"):
                client.construct_webhook_event(b"not-json", "sig")


def test_handle_webhook_invoice_event(api_key_patch) -> None:
    """handle_webhook processes invoice events without raising."""
    client = StripeClient()
    client.handle_webhook({"type": "invoice.payment_succeeded", "id": "evt_1"})


def test_handle_webhook_subscription_event(api_key_patch) -> None:
    """handle_webhook processes subscription lifecycle events."""
    client = StripeClient()
    client.handle_webhook({"type": "customer.subscription.updated", "id": "evt_2"})


def test_handle_webhook_unknown_event(api_key_patch) -> None:
    """handle_webhook ignores unhandled event types safely."""
    client = StripeClient()
    client.handle_webhook({"type": "unknown.event", "id": "evt_3"})


def test_handle_webhook_missing_fields(api_key_patch) -> None:
    """Invalid event dictionaries raise StripeClientError."""
    client = StripeClient()
    with pytest.raises(StripeClientError, match="missing id"):
        client.handle_webhook({"type": "invoice.payment_succeeded"})
    with pytest.raises(StripeClientError, match="missing type"):
        client.handle_webhook({"id": "evt_4"})


def test_calculate_and_apply_proration_success(api_key_patch) -> None:
    """Proration preview and subscription modify return amount in dollars."""
    with patch(
        "app.services.stripe_client.stripe.Subscription.retrieve",
    ) as mock_retrieve, patch(
        "app.services.stripe_client.stripe.Invoice.create_preview",
    ) as mock_upcoming, patch(
        "app.services.stripe_client.stripe.Subscription.modify",
    ) as mock_modify:
        mock_retrieve.return_value = {
            "customer": "cus_1",
            "items": {"data": [{"id": "si_1"}]},
        }
        mock_upcoming.return_value = {
            "total": 1500,
            "lines": {
                "data": [
                    {"proration": True, "amount": 1500},
                ],
            },
        }
        client = StripeClient()
        amount = client.calculate_and_apply_proration("sub_1", "price_new")
    assert amount == 15.0
    mock_modify.assert_called_once()


def test_retrieve_event_success(api_key_patch) -> None:
    """retrieve_event returns Stripe event dict."""
    with patch("app.services.stripe_client.stripe.Event.retrieve") as mock_retrieve:
        mock_retrieve.return_value = {"id": "evt_1", "type": "invoice.payment_failed"}
        client = StripeClient()
        result = client.retrieve_event("evt_1")
    assert result["id"] == "evt_1"


def test_client_uses_explicit_api_key_override() -> None:
    """Constructor accepts an explicit API key override."""
    with patch("app.services.stripe_client.stripe") as mock_stripe:
        StripeClient(api_key="sk_override")
        assert mock_stripe.api_key == "sk_override"