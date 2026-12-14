"""HTTP request and response logging middleware."""

import time
import uuid

from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log inbound requests and outbound responses with timing."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """
        Process a request and log metadata.

        Args:
            request: Incoming HTTP request.
            call_next: Next middleware/handler.

        Returns:
            HTTP response from downstream handlers.
        """
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        client_app = request.headers.get("X-Client-App", "unknown")
        start = time.perf_counter()
        logger.bind(
            log_source="fastapi",
            request_id=request_id,
            client=client_app,
            method=request.method,
            path=request.url.path,
            event="http_request_started",
        ).info("HTTP request started")
        try:
            response = await call_next(request)
        except Exception:
            logger.bind(
                log_source="fastapi",
                request_id=request_id,
                client=client_app,
                method=request.method,
                path=request.url.path,
                event="http_request_failed",
            ).exception("HTTP request failed")
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        logger.bind(
            log_source="fastapi",
            request_id=request_id,
            client=client_app,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
            event="http_request_completed",
        ).info("HTTP request completed")
        response.headers["X-Request-ID"] = request_id
        return response