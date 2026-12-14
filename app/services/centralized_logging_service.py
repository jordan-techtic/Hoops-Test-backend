"""Business logic for forwarding logs to centralized aggregation."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from app.clients.log_aggregation_client import LogAggregationClient
from app.core.config import settings

_service_lock = threading.Lock()
_service_instance: CentralizedLoggingService | None = None


class CentralizedLoggingService:
    """Buffers and ships structured logs to the configured aggregation backend."""

    def __init__(self, client: LogAggregationClient | None = None) -> None:
        """
        Initialize the logging service.

        Args:
            client: Optional aggregation client for dependency injection/tests.
        """
        self._client = client or LogAggregationClient()
        self._queue: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    @property
    def is_enabled(self) -> bool:
        """Return whether remote forwarding is active."""
        return settings.logging_enabled and self._client.is_configured

    def build_log_entry(
        self,
        *,
        level: str,
        message: str,
        source: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Build a normalized log record for aggregation.

        Args:
            level: Log level name.
            message: Human-readable log message.
            source: Origin identifier (fastapi, mobile).
            metadata: Additional structured fields.

        Returns:
            JSON-serializable log dictionary.
        """
        entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": message,
            "source": source,
            "service": settings.logging_service_name,
            "environment": settings.environment,
        }
        if metadata:
            entry["metadata"] = metadata
        return entry

    def enqueue(self, entry: dict[str, Any]) -> None:
        """
        Queue a log entry for remote forwarding.

        Args:
            entry: Structured log record.
        """
        if not self.is_enabled:
            return
        with self._lock:
            self._queue.append(entry)
            if len(self._queue) >= settings.logging_batch_size:
                self._flush_locked()

    def forward_mobile_logs(self, entries: list[dict[str, Any]]) -> bool:
        """
        Forward a batch of mobile-client log records to the aggregation system.

        Mobile clients may POST the same payload shape directly to
        ``LOGGING_ENDPOINT``; this method supports server-side relay when used
        by future ingest routes or background workers.

        Args:
            entries: Mobile log records (source should be ``mobile``).

        Returns:
            True if delivery succeeded.
        """
        if not self.is_enabled or not entries:
            return False
        normalized = []
        for item in entries:
            record = dict(item)
            record.setdefault("source", "mobile")
            record.setdefault("service", settings.logging_service_name)
            record.setdefault("environment", settings.environment)
            if "timestamp" not in record:
                record["timestamp"] = datetime.now(timezone.utc).isoformat()
            normalized.append(record)
        return self._client.send_batch(normalized)

    def flush(self) -> None:
        """Flush any buffered log entries to the remote system."""
        if not self.is_enabled:
            return
        with self._lock:
            self._flush_locked()

    def verify_connectivity(self) -> bool:
        """
        Send a probe log entry to validate aggregation connectivity.

        Returns:
            True if the probe was accepted.
        """
        if not self.is_enabled:
            return False
        probe = self.build_log_entry(
            level="INFO",
            message="Centralized logging connectivity probe",
            source="fastapi",
            metadata={"event": "logging_probe"},
        )
        return self._client.send_batch([probe])

    def verify_recent_logs_present(
        self,
        *,
        sources: list[str] | None = None,
        limit: int = 5,
    ) -> bool:
        """
        Query the logging backend for recent entries when query URL is configured.

        Args:
            sources: Optional list of sources that must appear in results.
            limit: Max entries to fetch per source check.

        Returns:
            True when query endpoint returns matching recent logs for all sources.
        """
        if not settings.logging_query_endpoint:
            return self.verify_connectivity()
        sources = sources or ["fastapi", "mobile"]
        for source in sources:
            rows = self._client.query_recent(source=source, limit=limit)
            if not rows:
                return False
        return True

    def _flush_locked(self) -> None:
        """Flush queue; caller must hold ``_lock``."""
        if not self._queue:
            return
        batch = self._queue[:]
        self._queue.clear()
        if not self._client.send_batch(batch):
            logger.debug(
                "Centralized log batch not delivered; local logs remain available ({count} entries)",
                count=len(batch),
            )


def get_centralized_logging_service() -> CentralizedLoggingService:
    """Return the process-wide centralized logging service singleton."""
    global _service_instance
    with _service_lock:
        if _service_instance is None:
            _service_instance = CentralizedLoggingService()
        return _service_instance