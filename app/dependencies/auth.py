"""Authentication dependencies for FastAPI routes."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from app.core.security import TokenPayload, decode_token
from app.exceptions.http import UnauthorizedException

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> TokenPayload:
    """
    Validate Bearer JWT and return token claims.

    Args:
        credentials: Authorization header credentials.

    Returns:
        Decoded token payload.

    Raises:
        UnauthorizedException: If the token is missing or invalid.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedException()
    try:
        return decode_token(credentials.credentials)
    except JWTError as exc:
        raise UnauthorizedException("Invalid or expired token") from exc


async def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> TokenPayload | None:
    """
    Return token claims when a valid Bearer token is present, else None.

    Args:
        credentials: Authorization header credentials.

    Returns:
        Token payload or None.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        return decode_token(credentials.credentials)
    except JWTError:
        return None