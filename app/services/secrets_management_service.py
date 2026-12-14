"""Secrets retrieval with access policies and application hydration."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

from loguru import logger

from app.clients.secrets_store_factory import build_secrets_store_client
from app.core.secret_names import ManagedSecretName
from app.core.secrets import (
    SecretAccessDeniedError,
    SecretNotFoundError,
    SecretsStoreClient,
)
from app.core.secrets_policy import identity_may_access_secret

if TYPE_CHECKING:
    from app.core.config import Settings

_service_lock = threading.Lock()
_service_instance: SecretsManagementService | None = None


class SecretsManagementService:
    """Enforces access policies and reads secrets from the configured store."""

    def __init__(self, store: SecretsStoreClient | None = None) -> None:
        """
        Initialize the secrets management service.

        Args:
            store: Optional secrets store client for tests.
        """
        self._store = store or build_secrets_store_client()

    def get_secret(self, secret_name: str, *, identity: str) -> str:
        """
        Retrieve a secret for an authorized identity.

        Args:
            secret_name: Managed secret identifier.
            identity: Service identity requesting access.

        Returns:
            Secret value.

        Raises:
            SecretAccessDeniedError: If policy denies the identity.
            SecretNotFoundError: If the secret is missing in the store.
        """
        valid_values = {item.value for item in ManagedSecretName}
        if secret_name not in valid_values:
            raise SecretAccessDeniedError(f"Unknown secret name: {secret_name}")

        if not identity_may_access_secret(identity, secret_name):
            raise SecretAccessDeniedError(
                f"Identity '{identity}' is not permitted to access '{secret_name}'",
            )

        value = self._store.get_secret_value(secret_name)
        if value is None:
            raise SecretNotFoundError(f"Secret '{secret_name}' is not available")
        return value

    def hydrate_settings(self, settings: Settings, *, identity: str) -> None:
        """
        Overlay managed secret values onto Settings for runtime use.

        Missing secrets are skipped so local env defaults continue to work.

        Args:
            settings: Mutable settings object.
            identity: Service identity performing hydration.
        """
        mapping: dict[str, str] = {
            ManagedSecretName.DATABASE_URL.value: "database_url",
            ManagedSecretName.JWT_SECRET.value: "jwt_secret",
            ManagedSecretName.STRIPE_API_KEY.value: "stripe_api_key",
            ManagedSecretName.STRIPE_WEBHOOK_SECRET.value: "stripe_webhook_secret",
            ManagedSecretName.SENDGRID_API_KEY.value: "sendgrid_api_key",
            ManagedSecretName.SUPABASE_API_KEY.value: "supabase_api_key",
            ManagedSecretName.LOGGING_API_KEY.value: "logging_api_key",
        }
        for secret_name, attr in mapping.items():
            try:
                value = self.get_secret(secret_name, identity=identity)
            except SecretAccessDeniedError:
                logger.error(
                    "Denied hydrating {secret} for identity {identity}",
                    secret=secret_name,
                    identity=identity,
                )
                raise
            except SecretNotFoundError:
                logger.debug(
                    "Secret {secret} not found in store; keeping env default",
                    secret=secret_name,
                )
                continue
            object.__setattr__(settings, attr, value)
            logger.info("Hydrated setting from secrets manager: {secret}", secret=secret_name)

    def verify_access(self, *, identity: str, secret_name: str) -> bool:
        """
        Verify that an identity may read a secret and that it exists.

        Args:
            identity: Service identity.
            secret_name: Secret to verify.

        Returns:
            True when policy allows access and the secret resolves.
        """
        try:
            self.get_secret(secret_name, identity=identity)
            return True
        except (SecretAccessDeniedError, SecretNotFoundError):
            return False

    def verify_unauthorized_denied(self, secret_name: str) -> bool:
        """
        Confirm that a denied identity cannot read secrets.

        Args:
            secret_name: Secret to test.

        Returns:
            True when unauthorized access is rejected.
        """
        try:
            self.get_secret(secret_name, identity="unauthorized")
            return False
        except SecretAccessDeniedError:
            return True
        except SecretNotFoundError:
            return True


def get_secrets_management_service() -> SecretsManagementService:
    """Return the process-wide secrets management service singleton."""
    global _service_instance
    with _service_lock:
        if _service_instance is None:
            _service_instance = SecretsManagementService()
        return _service_instance