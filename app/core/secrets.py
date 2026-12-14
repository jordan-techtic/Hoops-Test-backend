"""Secrets management exceptions and provider factory helpers."""

from typing import Protocol


class SecretAccessDeniedError(PermissionError):
    """Raised when an identity is not allowed to read a secret."""


class SecretNotFoundError(LookupError):
    """Raised when a secret does not exist in the backing store."""


class SecretsStoreClient(Protocol):
    """Adapter interface for external secrets managers."""

    def get_secret_value(self, secret_name: str) -> str | None:
        """
        Fetch a secret value by logical name.

        Args:
            secret_name: Canonical secret identifier.

        Returns:
            Secret string or None if missing.
        """
        ...