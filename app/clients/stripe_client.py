"""Stripe API adapter for payment configuration and API access."""

from __future__ import annotations

from dataclasses import dataclass

import stripe
from loguru import logger

from app.core.config import Settings, get_settings
from app.exceptions.http import IntegrationNotConfiguredError


@dataclass
class StripePingResult:
    """Result of validating Stripe credentials against the API."""

    ok: bool
    stripe_error_code: str | None = None


class StripeClient:
    """Encapsulates Stripe SDK usage; secrets are loaded from settings only."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Initialize Stripe client wrapper."""
        self._settings = settings or get_settings()

    def _api_key(self) -> str:
        """Return Stripe secret key or raise when not configured."""
        if not self._settings.stripe_configured():
            raise IntegrationNotConfiguredError(
                "Stripe",
                details={"missing": ["STRIPE_API_KEY"]},
            )
        assert self._settings.stripe_api_key is not None
        return self._settings.stripe_api_key.get_secret_value()

    def verify_credentials(self) -> StripePingResult:
        """
        Verify Stripe API key by retrieving the connected account.

        Uses a lightweight Stripe API call; intended for ops verification, not routes.
        """
        api_key = self._api_key()
        stripe.api_key = api_key
        try:
            stripe.Account.retrieve()
            return StripePingResult(ok=True)
        except stripe.error.AuthenticationError as exc:
            logger.warning("Stripe authentication failed")
            return StripePingResult(ok=False, stripe_error_code=exc.code)
        except stripe.error.StripeError as exc:
            logger.error("Stripe API error: {}", type(exc).__name__)
            return StripePingResult(ok=False, stripe_error_code=getattr(exc, "code", None))