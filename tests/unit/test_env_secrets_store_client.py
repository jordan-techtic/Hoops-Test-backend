"""Unit tests for environment secrets store."""

import os

from app.clients.env_secrets_store_client import EnvSecretsStoreClient


def test_reads_secret_from_environ(monkeypatch) -> None:
    """Env store returns configured environment values."""
    monkeypatch.setenv("STRIPE_API_KEY", "sk_test_env")
    client = EnvSecretsStoreClient()
    assert client.get_secret_value("STRIPE_API_KEY") == "sk_test_env"


def test_missing_secret_returns_none(monkeypatch) -> None:
    """Unset variables return None."""
    monkeypatch.delenv("SUPABASE_API_KEY", raising=False)
    client = EnvSecretsStoreClient()
    assert client.get_secret_value("SUPABASE_API_KEY") is None