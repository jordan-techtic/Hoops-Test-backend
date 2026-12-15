"""Authentication dependencies for FastAPI routes."""

from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.core.security import TokenDecodeError, decode_token
from app.exceptions.http import ForbiddenError, UnauthorizedError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)


async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> dict[str, Any]:
    """Require a valid JWT access token and return its claims."""
    if not token:
        raise UnauthorizedError()
    try:
        payload = decode_token(token)
    except TokenDecodeError as exc:
        raise UnauthorizedError("Invalid or expired token.") from exc
    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type.")
    return payload


async def require_super_admin(
    user: Annotated[dict[str, Any], Depends(get_current_user)],
) -> dict[str, Any]:
    """Require the super-admin role in the JWT claims."""
    if user.get("role") != "super-admin":
        raise ForbiddenError()
    return user