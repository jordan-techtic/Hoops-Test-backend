"""Stripe secrets resolution, authentication checks, and webhook verification."""

from __future__ import annotations

import json
from typing import Any

import stripe

from app.core.config import settings
from app.core.secret_names import ManagedSecretName
from app.services.secrets_management_service import get_secrets_management_service
from app.services.stripe_client import StripeClient, StripeClientError


class StripeConfigurationError(RuntimeError):
    """Raised when Stripe integration configuration is invalid."""


class StripeConfigurationService:
    """Loads Stripe secrets and verifies API/webhook configuration."""

    def resolve_api_key(self) -> str:
        """
        Resolve the Stripe API key from hydrated settings or secrets manager.

        Returns:
            Stripe secret API key.

        Raises:
            StripeConfigurationError: When the key cannot be resolved.
        """
        if settings.stripe_api_key:
            return settings.stripe_api_key
        try:
            return get_secrets_management_service().get_secret(
                ManagedSecretName.STRIPE_API_KEY.value,
                identity=settings.secrets_service_identity,
            )
        except Exception as exc:
            raise StripeConfigurationError("STRIPE_API_KEY is not available") from exc

    def resolve_webhook_secret(self) -> str:
        """
        Resolve the Stripe webhook signing secret.

        Returns:
            Webhook signing secret.

        Raises:
            StripeConfigurationError: When the secret cannot be resolved.
        """
        if settings.stripe_webhook_secret:
            return settings.stripe_webhook_secret
        try:
            return get_secrets_management_service().get_secret(
                ManagedSecretName.STRIPE_WEBHOOK_SECRET.value,
                identity=settings.secrets_service_identity,
            )
        except Exception as exc:
            raise StripeConfigurationError("STRIPE_WEBHOOK_SECRET is not available") from exc

    def verify_authentication(self) -> dict[str, Any]:
        """
        Confirm the application can authenticate with Stripe.

        Returns:
            Stripe account summary fields.

        Raises:
            StripeConfigurationError: On authentication failure.
        """
        try:
            api_key = self.resolve_api_key()
            client = StripeClient(api_key=api_key)
            account = client.verify_connection()
            return {
                "id": account.get("id"),
                "country": account.get("country"),
                "default_currency": account.get("default_currency"),
                "charges_enabled": account.get("charges_enabled"),
            }
        except StripeClientError as exc:
            raise StripeConfigurationError(str(exc)) from exc

    def simulate_webhook_event(self, event_type: str = "payment_intent.payment_failed") -> dict[str, Any]:
        """
        Build, sign, and process a test webhook event using configured secrets.

        Args:
            event_type: Stripe event type to simulate.

        Returns:
            Summary of the simulated verification.

        Raises:
            StripeConfigurationError: When webhook secrets are missing or invalid.
        """
        webhook_secret = self.resolve_webhook_secret()
        payload_dict = {
            "id": "evt_test_simulated",
            "object": "event",
            "type": event_type,
            "data": {"object": {"id": "pi_test_simulated"}},
        }
        payload = json.dumps(payload_dict).encode("utf-8")
        signature = stripe.Webhook.generate_test_header(
            payload=payload,
            secret=webhook_secret,
        )
        client = StripeClient(api_key=self.resolve_api_key())
        event = client.construct_webhook_event(
            payload=payload,
            signature_header=signature,
            webhook_secret=webhook_secret,
        )
        client.handle_webhook(event)
        return {"event_id": event.get("id"), "event_type": event.get("type"), "verified": True}