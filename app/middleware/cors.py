"""CORS configuration helpers."""

from app.core.config import settings


def get_cors_middleware_kwargs() -> dict:
    """
    Build keyword arguments for Starlette CORSMiddleware.

    Returns:
        Dict suitable for ``CORSMiddleware(**kwargs)``.
    """
    return {
        "allow_origins": settings.cors_origin_list,
        "allow_credentials": True,
        "allow_methods": ["*"],
        "allow_headers": ["*"],
    }