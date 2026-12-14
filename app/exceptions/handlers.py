"""Global FastAPI exception handlers."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from jose import JWTError
from loguru import logger
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions.http import AppHTTPException, format_validation_errors


def _detail_response(
    status_code: int,
    detail: str | list | dict,
) -> JSONResponse:
    """Build a JSON response using the standard ``detail`` envelope."""
    content: dict[str, object] = {"detail": detail}
    if isinstance(detail, dict):
        message = detail.get("message")
        if isinstance(message, str):
            content["error"] = message
    elif isinstance(detail, str):
        content["error"] = detail
    return JSONResponse(status_code=status_code, content=content)


def register_exception_handlers(app: FastAPI) -> None:
    """
    Register application-wide exception handlers on the FastAPI app.

    Args:
        app: FastAPI application instance.
    """

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """Return 422 with field-level validation details."""
        errors = format_validation_errors(list(exc.errors()))
        return _detail_response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            {
                "message": "Validation failed",
                "code": "VALIDATION_ERROR",
                "errors": errors,
            },
        )

    @app.exception_handler(AppHTTPException)
    async def app_http_exception_handler(
        request: Request,
        exc: AppHTTPException,
    ) -> JSONResponse:
        """Map typed application HTTP exceptions to JSON."""
        return _detail_response(
            exc.status_code,
            {"message": exc.detail, "code": exc.error_code},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        """Normalize Starlette/FastAPI HTTPException responses."""
        if isinstance(exc.detail, dict):
            return _detail_response(exc.status_code, exc.detail)
        code = "HTTP_ERROR"
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            code = "UNAUTHORIZED"
        elif exc.status_code == status.HTTP_403_FORBIDDEN:
            code = "FORBIDDEN"
        elif exc.status_code == status.HTTP_404_NOT_FOUND:
            code = "NOT_FOUND"
        return _detail_response(
            exc.status_code,
            {"message": str(exc.detail), "code": code},
        )

    @app.exception_handler(JWTError)
    async def jwt_exception_handler(request: Request, exc: JWTError) -> JSONResponse:
        """Return 401 for invalid JWTs."""
        return _detail_response(
            status.HTTP_401_UNAUTHORIZED,
            {"message": "Invalid or expired token", "code": "UNAUTHORIZED"},
        )

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(
        request: Request,
        exc: RateLimitExceeded,
    ) -> JSONResponse:
        """Return 429 when rate limit is exceeded."""
        return _detail_response(
            status.HTTP_429_TOO_MANY_REQUESTS,
            {"message": "Rate limit exceeded", "code": "RATE_LIMIT_EXCEEDED"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """Return 500 without leaking internal details."""
        logger.exception("Unhandled server error on {path}", path=request.url.path)
        return _detail_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            {"message": "Internal server error", "code": "INTERNAL_ERROR"},
        )