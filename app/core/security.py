"""JWT token creation, validation, and refresh helpers."""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from pydantic import BaseModel, Field

from app.core.config import settings


class TokenPayload(BaseModel):
    """Claims extracted from a validated JWT."""

    sub: str = Field(description="Subject (user identifier)")
    role: str | None = Field(default=None, description="User role claim")
    token_type: str = Field(description="access or refresh")
    exp: int | None = Field(default=None, description="Expiration unix timestamp")


def create_access_token(
    subject: str,
    role: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Create a signed JWT access token.

    Args:
        subject: Unique user identifier placed in the ``sub`` claim.
        role: Optional role name for authorization.
        expires_delta: Override default access token lifetime.

    Returns:
        Encoded JWT string.
    """
    expire = datetime.now(timezone.utc) + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "token_type": "access",
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(subject: str, role: str | None = None) -> str:
    """
    Create a signed JWT refresh token.

    Refresh flow: client submits this token to a dedicated renew endpoint
    (to be added in auth routes); a new access token is issued if valid.

    Args:
        subject: Unique user identifier.
        role: Optional role name.

    Returns:
        Encoded refresh JWT string.
    """
    expire = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "token_type": "refresh",
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> TokenPayload:
    """
    Decode and validate a JWT.

    Args:
        token: Bearer token string.

    Returns:
        Parsed token payload.

    Raises:
        JWTError: If signature, expiry, or structure is invalid.
    """
    data = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    return TokenPayload(**data)


def token_expires_in_seconds(payload: TokenPayload) -> int:
    """
    Compute remaining lifetime for a token in seconds.

    Args:
        payload: Decoded JWT claims.

    Returns:
        Seconds until expiration (zero when already expired).
    """
    if payload.exp is None:
        return settings.access_token_expire_minutes * 60
    remaining = payload.exp - int(datetime.now(timezone.utc).timestamp())
    return max(0, remaining)


def refresh_access_token(refresh_token: str) -> tuple[str, int]:
    """
    Issue a new access token from a valid refresh token.

    Args:
        refresh_token: Encoded refresh JWT.

    Returns:
        Tuple of (new_access_token, expires_in_seconds).

    Raises:
        JWTError: If refresh token is invalid or wrong type.
    """
    payload = decode_token(refresh_token)
    if payload.token_type != "refresh":
        raise JWTError("Invalid token type for refresh")
    new_token = create_access_token(subject=payload.sub, role=payload.role)
    expires_in = settings.access_token_expire_minutes * 60
    return new_token, expires_in