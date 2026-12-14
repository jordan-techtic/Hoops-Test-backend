"""HashiCorp Vault secrets store adapter."""

import httpx
from loguru import logger

from app.core.config import settings


class VaultSecretsStoreClient:
    """Fetches secrets from Vault KV v2."""

    def __init__(
        self,
        vault_addr: str | None = None,
        vault_token: str | None = None,
        mount_path: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        """
        Initialize the Vault client.

        Args:
            vault_addr: Vault base URL.
            vault_token: Token with read policy on the mount.
            mount_path: KV mount path (default ``secret``).
            timeout_seconds: HTTP timeout.
        """
        self._addr = (vault_addr or settings.vault_addr or "").rstrip("/")
        self._token = vault_token or settings.vault_token
        self._mount = (mount_path or settings.vault_mount_path or "secret").strip("/")
        self._timeout = timeout_seconds or settings.secrets_http_timeout_seconds

    def get_secret_value(self, secret_name: str) -> str | None:
        """
        Read a secret field from Vault KV v2.

        Secrets are expected at ``{mount}/data/hoops/{secret_name}`` with a ``value`` key.

        Args:
            secret_name: Logical secret identifier.

        Returns:
            Secret value or None if not found.
        """
        if not self._addr or not self._token:
            logger.warning("Vault client is not fully configured")
            return None
        path = f"{self._addr}/v1/{self._mount}/data/hoops/{secret_name.lower()}"
        headers = {"X-Vault-Token": self._token}
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.get(path, headers=headers)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            payload = response.json()
            data = payload.get("data", {}).get("data", {})
            value = data.get("value") or data.get(secret_name)
            return str(value) if value is not None else None
        except httpx.HTTPError as exc:
            logger.warning(
                "Vault secret read failed for {name}: {error}",
                name=secret_name,
                error=str(exc),
            )
            return None