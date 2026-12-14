"""Environment-variable backed secrets store (development and CI fallback)."""

import os


class EnvSecretsStoreClient:
    """
    Reads secrets from process environment variables.

    Production should prefer Vault/AWS/Azure backends; env remains the rollback path.
    """

    def get_secret_value(self, secret_name: str) -> str | None:
        """
        Return a secret from ``os.environ``.

        Args:
            secret_name: Environment variable name.

        Returns:
            Value or None if unset.
        """
        value = os.getenv(secret_name)
        if value is None or value == "":
            return None
        return value