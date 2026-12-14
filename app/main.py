"""ASGI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi import Limiter
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from starlette.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.services.centralized_logging_service import get_centralized_logging_service
from app.services.secrets_management_service import get_secrets_management_service
from app.exceptions.handlers import register_exception_handlers
from app.middleware.cors import get_cors_middleware_kwargs
from app.middleware.jwt import JWTContextMiddleware
from app.jobs.trial_subscription_expire_scheduler import (
    get_trial_subscription_expire_scheduler,
)
from app.jobs.user_activity_scheduler import get_user_activity_scheduler
from app.middleware.logging import LoggingMiddleware
from app.middleware.super_admin_session import SuperAdminSessionMiddleware
from app.middleware.user_activity import UserActivityMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    setup_logging()
    if settings.secrets_hydrate_on_startup:
        get_secrets_management_service().hydrate_settings(
            settings,
            identity=settings.secrets_service_identity,
        )
    activity_scheduler = get_user_activity_scheduler()
    activity_scheduler.start()
    trial_expire_scheduler = get_trial_subscription_expire_scheduler()
    trial_expire_scheduler.start()
    try:
        yield
    finally:
        await trial_expire_scheduler.stop()
        await activity_scheduler.stop()
        get_centralized_logging_service().flush()


def create_app() -> FastAPI:
    """
    Build and configure the FastAPI application.

    Returns:
        Configured FastAPI instance.
    """
    app = FastAPI(
        title="Hoops Engine API",
        description="Backend API for the Hoops Engine application.",
        version="0.1.0",
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    limiter = Limiter(key_func=get_remote_address, default_limits=[settings.rate_limit_default])
    app.state.limiter = limiter

    register_exception_handlers(app)

    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(UserActivityMiddleware)
    app.add_middleware(JWTContextMiddleware)
    app.add_middleware(CORSMiddleware, **get_cors_middleware_kwargs())
    app.add_middleware(SuperAdminSessionMiddleware)

    app.include_router(api_router, prefix="/api/v1")

    _configure_openapi_documentation(app)

    return app


def _configure_openapi_documentation(app: FastAPI) -> None:
    """Attach human-friendly auth docs and mark public routes in OpenAPI."""

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        from fastapi.openapi.utils import get_openapi

        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        bearer = schema.setdefault("components", {}).setdefault("securitySchemes", {}).get(
            "HTTPBearer",
        )
        if isinstance(bearer, dict):
            bearer["description"] = (
                "JWT Bearer access token (HS256). Include role claims for Super Admin, "
                "Organisation admin, Coach, or Player. Routes showing a lock require a "
                "valid token unless documented as public webhooks."
            )
            bearer["bearerFormat"] = "JWT"
        public_paths = {
            ("/api/v1/health", "get"),
            ("/api/v1/payment-processing/stripe/failure", "post"),
        }
        for path, method in public_paths:
            operations = schema.get("paths", {}).get(path, {})
            if method in operations:
                operations[method]["security"] = []
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]



app = create_app()