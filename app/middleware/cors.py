"""CORS middleware configuration."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings


def setup_cors(app: FastAPI, settings: Settings | None = None) -> None:
    """Register CORS middleware with origins from settings."""
    resolved = settings or get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )