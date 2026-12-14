"""Middleware capturing login attempts and user actions for auditing."""

from jose import JWTError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import decode_token
from app.middleware.jwt_paths import is_public_path
from app.services.user_activity_service import get_user_activity_service


class UserActivityMiddleware(BaseHTTPMiddleware):
    """Enqueue user activity events for scheduled persistence."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """
        Capture authentication outcomes and API actions.

        Args:
            request: Incoming HTTP request.
            call_next: Next handler.

        Returns:
            HTTP response.
        """
        service = get_user_activity_service()
        path = request.url.path
        is_public = is_public_path(path)
        auth_header = request.headers.get("Authorization", "")
        bearer_token: str | None = None
        if auth_header.lower().startswith("bearer "):
            bearer_token = auth_header.split(" ", 1)[1].strip()

        subject: str | None = None
        if bearer_token:
            try:
                payload = decode_token(bearer_token)
                if payload.token_type == "access":
                    subject = payload.sub
            except JWTError:
                if not is_public:
                    await service.record_login_attempt(subject=None, success=False)

        response = await call_next(request)

        if subject and path.startswith("/api/v1/"):
            action = f"{request.method} {path}"
            await service.record_subject_action(subject, action)

        return response