#!/usr/bin/env python3
"""Verify secrets management access policies and store connectivity."""

import os
import sys

from app.clients.env_secrets_store_client import EnvSecretsStoreClient
from app.core.config import settings
from app.core.secret_names import ManagedSecretName
from app.services.secrets_management_service import SecretsManagementService


def main() -> int:
    """
    Validate authorized reads succeed and unauthorized access is denied.

    Returns:
        Process exit code.
    """
    store = EnvSecretsStoreClient()
    service = SecretsManagementService(store=store)
    identity = settings.secrets_service_identity
    probe_secret = ManagedSecretName.STRIPE_API_KEY.value

    if os.getenv(probe_secret):
        if not service.verify_access(identity=identity, secret_name=probe_secret):
            print(
                f"Authorized identity '{identity}' could not read {probe_secret}.",
                file=sys.stderr,
            )
            return 1
    else:
        print(
            f"Skip presence check: {probe_secret} not set in environment (optional locally).",
        )

    if not service.verify_unauthorized_denied(probe_secret):
        print("Unauthorized identity was incorrectly allowed to read secrets.", file=sys.stderr)
        return 1

    print("Secrets management verification: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())