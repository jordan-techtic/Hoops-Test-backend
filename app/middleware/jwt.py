"""JWT authentication middleware and header parsing."""

from typing import Any

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.security import TokenDecodeError, decode_token


def extract_bearer_token(authorization: str | None) -> str | None:
    """Parse a Bearer token from the Authorization header value."""
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1]


def decode_bearer_token(authorization: str | None) -> dict[str, Any] | None:
    """Decode JWT claims from Authorization header, or None if absent/invalid."""
    token = extract_bearer_token(authorization)
    if not token:
        return None
    try:
        return decode_token(token)
    except TokenDecodeError:
        return None


class JWTMiddleware(BaseHTTPMiddleware):
    """
    Attach decoded JWT claims to request.state.token_payload when present.

    Does not enforce authentication globally; route dependencies enforce auth.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Decode optional Bearer token into request state."""
        request.state.token_payload = decode_bearer_token(
            request.headers.get("authorization"),
        )
        return await call_next(request)