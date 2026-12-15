"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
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
from app.schemas.health import HealthSuccessResponse, build_health_data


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
            detail=exc.message,
            error=ErrorBody(code=exc.code, details=exc.details),
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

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
            detail="Invalid input",
            error=ErrorBody(code="VALIDATION_ERROR", details=errors),
            errors=errors,
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @application.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(
        _request: Request,
        _exc: RateLimitExceeded,
    ) -> JSONResponse:
        """Return rate limit errors in the standard envelope."""
        payload = ErrorResponse(
            success=False,
            message="Too many requests. Please try again later.",
            detail="Too many requests. Please try again later.",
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
            detail="An unexpected error occurred.",
            error=ErrorBody(code="INTERNAL_ERROR", details=None),
        )
        return JSONResponse(status_code=500, content=payload.model_dump())

    @application.get(
        "/health",
        response_model=HealthSuccessResponse,
        tags=["Health"],
        operation_id="getRootHealth",
        summary="Root health check",
        description=(
            "Unversioned liveness probe for legacy load balancers. "
            "Public endpoint — no Authorization header required. "
            "Prefer GET /api/v1/health for new integrations."
        ),
        responses={
            200: {
                "description": "Service is healthy",
                "content": {
                    "application/json": {
                        "example": {
                            "success": True,
                            "message": "OK",
                            "data": {"status": "ok", "environment": "development"},
                        }
                    }
                },
            },
            500: {
                "description": "Unexpected server error",
                "model": ErrorResponse,
                "content": {
                    "application/json": {
                        "example": {
                            "success": False,
                            "message": "An unexpected error occurred.",
                            "detail": "An unexpected error occurred.",
                            "error": {"code": "INTERNAL_ERROR", "details": None},
                        }
                    }
                },
            },
        },
    )
    def root_health_check() -> HealthSuccessResponse:
        """Root-level health endpoint (preserved for compatibility)."""
        return HealthSuccessResponse(
            message="OK",
            data=build_health_data(environment=settings.environment),
        )

    def custom_openapi():
        """Extend generated OpenAPI with JWT Bearer security metadata."""
        if application.openapi_schema:
            return application.openapi_schema
        schema = get_openapi(
            title=application.title,
            version=application.version,
            routes=application.routes,
        )
        schema.setdefault("components", {}).setdefault("securitySchemes", {})[
            "BearerAuth"
        ] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": (
                "JWT access token. Super Admin routes require claim `role: super-admin`."
            ),
        }
        protected_prefixes = ("/api/v1/super-admin", "/api/v1/system/sendgrid/sync")
        public_paths = {"/api/v1/system/sendgrid/webhook", "/api/v1/health", "/health"}
        for path, methods in schema.get("paths", {}).items():
            for operation in methods.values():
                if not isinstance(operation, dict):
                    continue
                if path in public_paths:
                    operation["security"] = []
                elif any(path.startswith(prefix) for prefix in protected_prefixes):
                    operation["security"] = [{"BearerAuth": []}]
        application.openapi_schema = schema
        return application.openapi_schema

    application.openapi = custom_openapi
    application.include_router(api_v1_router, prefix="/api/v1")
    return application


app = create_app()