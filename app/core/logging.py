"""Loguru logging configuration."""

import sys

from loguru import logger

from app.core.config import settings
from app.core.log_forwarder import register_centralized_log_sink


def setup_logging() -> None:
    """Configure application-wide logging with loguru and optional remote forwarding."""
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.log_level.upper(),
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        enqueue=True,
        backtrace=settings.environment != "production",
        diagnose=settings.environment != "production",
    )
    register_centralized_log_sink()