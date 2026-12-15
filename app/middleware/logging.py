"""HTTP request and response logging middleware."""

import time

from fastapi import Request, Response
from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log method, path, status code, and duration for each request."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Process the request and emit a structured access log line."""
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        if request.url.path not in ("/health", "/api/v1/health"):
            logger.info(
                "{method} {path} -> {status} ({duration:.2f}ms)",
                method=request.method,
                path=request.url.path,
                status=response.status_code,
                duration=duration_ms,
            )
        return response