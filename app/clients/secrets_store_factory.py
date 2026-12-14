"""Factory for secrets store backend clients."""

from app.clients.aws_secrets_store_client import AwsSecretsStoreClient
from app.clients.env_secrets_store_client import EnvSecretsStoreClient
from app.clients.vault_secrets_store_client import VaultSecretsStoreClient
from app.core.config import settings
from app.core.secrets import SecretsStoreClient


def build_secrets_store_client() -> SecretsStoreClient:
    """
    Instantiate the configured secrets store adapter.

    Returns:
        SecretsStoreClient implementation for the active backend.
    """
    backend = (settings.secrets_backend or "env").lower()
    if backend == "vault":
        return VaultSecretsStoreClient()
    if backend == "aws":
        return AwsSecretsStoreClient()
    return EnvSecretsStoreClient()