"""Unit tests for secrets store factory."""

from unittest.mock import patch

from app.clients.env_secrets_store_client import EnvSecretsStoreClient
from app.clients.secrets_store_factory import build_secrets_store_client
from app.clients.vault_secrets_store_client import VaultSecretsStoreClient


def test_factory_defaults_to_env() -> None:
    """Default backend is environment."""
    with patch("app.clients.secrets_store_factory.settings.secrets_backend", "env"):
        client = build_secrets_store_client()
    assert isinstance(client, EnvSecretsStoreClient)


def test_factory_selects_vault() -> None:
    """Vault backend returns Vault client."""
    with patch("app.clients.secrets_store_factory.settings.secrets_backend", "vault"):
        client = build_secrets_store_client()
    assert isinstance(client, VaultSecretsStoreClient)