"""JWT session enforcement for Super Admin API routes."""

from jose import JWTError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.security import TokenPayload, decode_token
from app.dependencies.rbac import SUPER_ADMIN_ROLE

SUPER_ADMIN_API_PREFIX = "/api/v1/super-admin"
SESSION_RENEW_PATH = f"{SUPER_ADMIN_API_PREFIX}/session/renew"


def _unauthorized_response(message: str = "Not authenticated") -> JSONResponse:
    """Build a 401 response using the standard detail envelope."""
    return JSONResponse(
        status_code=401,
        content={"detail": {"message": message, "code": "UNAUTHORIZED"}},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _forbidden_response(message: str = "Super Admin access required") -> JSONResponse:
    """Build a 403 response using the standard detail envelope."""
    return JSONResponse(
        status_code=403,
        content={"detail": {"message": message, "code": "FORBIDDEN"}},
    )


class SuperAdminSessionMiddleware(BaseHTTPMiddleware):
    """
    Validate Super Admin access tokens for ``/api/v1/super-admin`` routes.

    Session renewal accepts a refresh token in the request body and is exempt
    from bearer validation at the edge.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """
        Reject unauthenticated Super Admin traffic before route handlers run.

        Args:
            request: Incoming HTTP request.
            call_next: Next middleware or route.

        Returns:
            HTTP response.
        """
        path = request.url.path
        if not path.startswith(SUPER_ADMIN_API_PREFIX):
            return await call_next(request)

        if path.rstrip("/") == SESSION_RENEW_PATH:
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return _unauthorized_response()

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return _unauthorized_response()

        try:
            payload = decode_token(token)
        except JWTError:
            return _unauthorized_response("Invalid or expired token")

        if payload.token_type != "access":
            return _unauthorized_response("Invalid or expired token")

        if payload.role != SUPER_ADMIN_ROLE:
            return _forbidden_response()

        request.state.super_admin_session = payload
        return await call_next(request)