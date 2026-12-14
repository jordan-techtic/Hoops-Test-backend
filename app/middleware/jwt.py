"""JWT authentication middleware and path guards."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.middleware.jwt_paths import is_public_path


class JWTContextMiddleware(BaseHTTPMiddleware):
    """
    Attach auth context for protected routes.

    Public routes (health, OpenAPI) skip edge validation. Protected routes use
    FastAPI dependencies (OAuth2 bearer) for JWT verification.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """
        Mark whether the path is public for downstream use.

        Args:
            request: Incoming HTTP request.
            call_next: Next handler.

        Returns:
            HTTP response.
        """
        request.state.is_public_path = is_public_path(request.url.path)
        return await call_next(request)