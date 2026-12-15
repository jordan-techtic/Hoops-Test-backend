"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import dispose_db_engine, init_db_engine
from app.exceptions.http import AppHTTPException
from app.middleware.cors import setup_cors
from app.middleware.jwt import JWTMiddleware
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.rate_limit import create_limiter
from app.schemas.common import ErrorBody, ErrorResponse
from app.schemas.health import HealthData, HealthSuccessResponse


@asynccontextmanager
async def lifespan(_application: FastAPI):
    """Initialize resources on startup and release them on shutdown."""
    init_db_engine()
    yield
    await dispose_db_engine()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    setup_logging()
    settings = get_settings()
    limiter = create_limiter()
    application = FastAPI(
        title="Hoops Test Backend",
        version="0.1.0",
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        lifespan=lifespan,
    )
    application.state.limiter = limiter

    setup_cors(application, settings)
    application.add_middleware(SlowAPIMiddleware)
    application.add_middleware(JWTMiddleware)
    application.add_middleware(RequestLoggingMiddleware)

    @application.exception_handler(AppHTTPException)
    async def app_http_exception_handler(
        _request: Request,
        exc: AppHTTPException,
    ) -> JSONResponse:
        """Map domain exceptions to the standard error envelope."""
        payload = ErrorResponse(
            success=False,
            message=exc.message,
            error=ErrorBody(code=exc.code, details=exc.details),
        )
        content = payload.model_dump()
        content["detail"] = exc.message
        return JSONResponse(status_code=exc.status_code, content=content)

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """Return field-level validation errors with ticket-compatible fields."""
        errors = exc.errors()
        payload = ErrorResponse(
            success=False,
            message="Invalid input",
            error=ErrorBody(code="VALIDATION_ERROR", details=errors),
        )
        content = payload.model_dump()
        content["detail"] = "Invalid input"
        content["errors"] = errors
        return JSONResponse(status_code=422, content=content)

    @application.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(
        _request: Request,
        _exc: RateLimitExceeded,
    ) -> JSONResponse:
        """Return rate limit errors in the standard envelope."""
        payload = ErrorResponse(
            success=False,
            message="Too many requests. Please try again later.",
            error=ErrorBody(code="RATE_LIMIT_EXCEEDED", details=None),
        )
        return JSONResponse(status_code=429, content=payload.model_dump())

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        _exc: Exception,
    ) -> JSONResponse:
        """Hide internal errors from clients."""
        payload = ErrorResponse(
            success=False,
            message="An unexpected error occurred.",
            error=ErrorBody(code="INTERNAL_ERROR", details=None),
        )
        return JSONResponse(status_code=500, content=payload.model_dump())

    @application.get(
        "/health",
        response_model=HealthSuccessResponse,
        tags=["Health"],
        summary="Root health check",
        description=(
            "Unversioned liveness probe for legacy load balancers. "
            "Prefer GET /api/v1/health for new integrations."
        ),
        responses={
            200: {"description": "Service is healthy"},
            500: {"description": "Unexpected server error"},
        },
    )
    def root_health_check() -> HealthSuccessResponse:
        """Root-level health endpoint (preserved for compatibility)."""
        return HealthSuccessResponse(
            message="OK",
            data=HealthData(status="ok", environment=settings.environment),
        )

    application.include_router(api_v1_router, prefix="/api/v1")
    return application


app = create_app()