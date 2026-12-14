"""Loguru sink that forwards records to centralized logging."""

from typing import Any

from loguru import logger

from app.services.centralized_logging_service import get_centralized_logging_service


def centralized_log_sink(message: Any) -> None:
    """
    Loguru sink callback that enqueues structured logs for remote aggregation.

    Failures are non-fatal; stderr logging remains the primary fallback.

    Args:
        message: Loguru message object.
    """
    service = get_centralized_logging_service()
    if not service.is_enabled:
        return
    record = message.record
    extra = dict(record["extra"])
    metadata: dict[str, Any] = {
        "logger": record["name"],
        "function": record["function"],
        "line": record["line"],
    }
    if extra:
        metadata["extra"] = extra
    entry = service.build_log_entry(
        level=record["level"].name,
        message=record["message"],
        source=extra.get("log_source", "fastapi"),
        metadata=metadata,
    )
    service.enqueue(entry)


def register_centralized_log_sink() -> None:
    """Attach the centralized forwarding sink to loguru when enabled."""
    service = get_centralized_logging_service()
    if not service.is_enabled:
        logger.debug("Centralized logging disabled or LOGGING_ENDPOINT not set")
        return
    logger.add(
        centralized_log_sink,
        level="DEBUG",
        enqueue=True,
        serialize=False,
    )