"""Unit tests for secrets management service."""

from unittest.mock import MagicMock

import pytest

from app.core.secrets import SecretAccessDeniedError, SecretNotFoundError
from app.services.secrets_management_service import SecretsManagementService


def test_get_secret_denies_unauthorized_identity() -> None:
    """Unauthorized identities trigger SecretAccessDeniedError."""
    store = MagicMock()
    service = SecretsManagementService(store=store)
    with pytest.raises(SecretAccessDeniedError):
        service.get_secret("STRIPE_API_KEY", identity="unauthorized")
    store.get_secret_value.assert_not_called()


def test_get_secret_returns_value_for_allowed_identity() -> None:
    """Authorized identities receive store values."""
    store = MagicMock()
    store.get_secret_value.return_value = "sk_test_123"
    service = SecretsManagementService(store=store)
    value = service.get_secret("STRIPE_API_KEY", identity="hoops-api")
    assert value == "sk_test_123"


def test_get_secret_missing_raises_not_found() -> None:
    """Missing secrets raise SecretNotFoundError."""
    store = MagicMock()
    store.get_secret_value.return_value = None
    service = SecretsManagementService(store=store)
    with pytest.raises(SecretNotFoundError):
        service.get_secret("SENDGRID_API_KEY", identity="hoops-api")


def test_hydrate_settings_sets_attribute() -> None:
    """Hydration writes secrets onto settings fields."""
    from app.core.config import Settings

    store = MagicMock()

    def _values(name: str) -> str | None:
        return {"STRIPE_API_KEY": "sk_live", "SENDGRID_API_KEY": "sg_key"}.get(name)

    store.get_secret_value.side_effect = _values
    service = SecretsManagementService(store=store)
    settings_obj = Settings()
    service.hydrate_settings(settings_obj, identity="hoops-api")
    assert settings_obj.stripe_api_key == "sk_live"
    assert settings_obj.sendgrid_api_key == "sg_key"