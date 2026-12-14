"""HTTP client for syncing Coach offline session payloads to the API."""

from __future__ import annotations

from typing import Any

import httpx
from loguru import logger

from app.core.config import settings


class CoachSessionSyncClientError(RuntimeError):
    """Raised when session sync HTTP calls fail."""


class CoachSessionSyncClient:
    """Push local Coach session snapshots to the configured sync endpoint."""

    def __init__(
        self,
        sync_url: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        """
        Initialize the sync client.

        Args:
            sync_url: Base URL for session sync (PUT per session id).
            timeout_seconds: HTTP timeout override.
        """
        self._sync_url = (sync_url or settings.coach_session_sync_url or "").rstrip("/")
        self._timeout = timeout_seconds or settings.coach_session_sync_timeout_seconds

    @property
    def is_configured(self) -> bool:
        """Return True when a sync base URL is configured."""
        return bool(self._sync_url)

    def push_session(self, session_id: str, data: dict[str, Any]) -> None:
        """
        Upload one session payload to the server.

        Args:
            session_id: Local session identifier.
            data: Session JSON payload.

        Raises:
            CoachSessionSyncClientError: On misconfiguration or HTTP failure.
        """
        if not self._sync_url:
            raise CoachSessionSyncClientError("COACH_SESSION_SYNC_URL is not configured")
        url = f"{self._sync_url}/{session_id}"
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.put(url, json=data)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Coach session sync failed for session_id={sid}", sid=session_id)
            raise CoachSessionSyncClientError("Failed to sync coach session to server") from exc