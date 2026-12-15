"""JWT security utility tests."""

import pytest

from app.core.config import Settings
from app.core.security import (
    TokenDecodeError,
    create_access_token,
    create_refresh_token,
    decode_token,
)


def test_create_and_decode_access_token(settings_from_env, monkeypatch) -> None:
    """Access tokens round-trip with expected claims."""
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    settings = Settings()
    token = create_access_token("user-1", role="super-admin", settings=settings)
    payload = decode_token(token, settings=settings)
    assert payload["sub"] == "user-1"
    assert payload["role"] == "super-admin"
    assert payload["type"] == "access"


def test_refresh_token_type(settings_from_env, monkeypatch) -> None:
    """Refresh tokens include refresh type claim."""
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    settings = Settings()
    token = create_refresh_token("user-1", settings=settings)
    payload = decode_token(token, settings=settings)
    assert payload["type"] == "refresh"


def test_decode_invalid_token_raises(settings_from_env, monkeypatch) -> None:
    """Invalid tokens raise TokenDecodeError."""
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    settings = Settings()
    with pytest.raises(TokenDecodeError):
        decode_token("not-a-jwt", settings=settings)