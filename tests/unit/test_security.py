"""Unit tests for JWT security utilities."""

from datetime import timedelta

import pytest
from jose import JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    refresh_access_token,
)


def test_create_and_decode_access_token() -> None:
    """Access tokens round-trip with expected claims."""
    token = create_access_token(subject="user-1", role="coach")
    payload = decode_token(token)
    assert payload.sub == "user-1"
    assert payload.role == "coach"
    assert payload.token_type == "access"


def test_create_refresh_token_and_renew_access() -> None:
    """Refresh tokens can mint new access tokens."""
    refresh = create_refresh_token(subject="user-2", role="super_admin")
    access, expires_in = refresh_access_token(refresh)
    assert isinstance(access, str)
    assert expires_in > 0
    payload = decode_token(access)
    assert payload.sub == "user-2"
    assert payload.token_type == "access"


def test_decode_invalid_token_raises() -> None:
    """Invalid tokens raise JWTError."""
    with pytest.raises(JWTError):
        decode_token("not.a.valid.token")


def test_refresh_rejects_access_token_type() -> None:
    """Access tokens cannot be used as refresh tokens."""
    access = create_access_token(subject="user-3", expires_delta=timedelta(minutes=5))
    with pytest.raises(JWTError):
        refresh_access_token(access)