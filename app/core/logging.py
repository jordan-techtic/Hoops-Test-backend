"""Loguru logging configuration."""

import sys

from loguru import logger

from app.core.config import get_settings


def setup_logging() -> None:
    """Configure application logging based on environment."""
    settings = get_settings()
    logger.remove()
    level = "DEBUG" if settings.environment == "development" else "INFO"
    logger.add(
        sys.stderr,
        level=level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan> - "
            "<level>{message}</level>"
        ),
    )