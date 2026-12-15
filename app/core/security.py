"""JWT token creation and validation utilities."""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from app.core.config import Settings, get_settings


class TokenDecodeError(Exception):
    """Raised when a JWT cannot be decoded or validated."""


def create_access_token(
    subject: str,
    *,
    role: str | None = None,
    settings: Settings | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token for the given subject."""
    resolved = settings or get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=resolved.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "iat": now,
        "type": "access",
    }
    if role is not None:
        payload["role"] = role
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(
        payload,
        resolved.jwt_secret.get_secret_value(),
        algorithm=resolved.jwt_algorithm,
    )


def create_refresh_token(
    subject: str,
    *,
    settings: Settings | None = None,
) -> str:
    """Create a signed JWT refresh token for the given subject."""
    resolved = settings or get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=resolved.refresh_token_expire_days)
    payload = {
        "sub": subject,
        "exp": expire,
        "iat": now,
        "type": "refresh",
    }
    return jwt.encode(
        payload,
        resolved.jwt_secret.get_secret_value(),
        algorithm=resolved.jwt_algorithm,
    )


def decode_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    """Decode and validate a JWT, returning its claims."""
    resolved = settings or get_settings()
    try:
        return jwt.decode(
            token,
            resolved.jwt_secret.get_secret_value(),
            algorithms=[resolved.jwt_algorithm],
        )
    except JWTError as exc:
        raise TokenDecodeError("Invalid or expired token") from exc