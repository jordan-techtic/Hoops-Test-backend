#!/usr/bin/env python3
"""Verify Stripe API authentication and webhook signing configuration."""

import sys

from app.services.stripe_configuration_service import (
    StripeConfigurationError,
    StripeConfigurationService,
)


def main() -> int:
    """
    Run Stripe connectivity and webhook simulation checks.

    Returns:
        Process exit code (0 success, 1 failure).
    """
    service = StripeConfigurationService()
    try:
        account = service.verify_authentication()
        webhook = service.simulate_webhook_event()
    except StripeConfigurationError as exc:
        print(f"Stripe verification failed: {exc}", file=sys.stderr)
        return 1

    print("Stripe API authentication: OK")
    print(f"  account_id={account.get('id')}")
    print("Stripe webhook simulation: OK")
    print(f"  event_id={webhook.get('event_id')} type={webhook.get('event_type')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())