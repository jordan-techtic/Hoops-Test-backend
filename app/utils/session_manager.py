"""Offline Coach session storage and server synchronization."""

from __future__ import annotations

import copy
from typing import Any

from app.clients.coach_session_sync_client import (
    CoachSessionSyncClient,
    CoachSessionSyncClientError,
)


class SessionManagerError(RuntimeError):
    """Base error for session manager operations."""


class SessionNotFoundError(SessionManagerError):
    """Raised when a session id is not present locally."""


class SessionOfflineError(SessionManagerError):
    """Raised when sync is attempted while offline."""


class SessionSyncError(SessionManagerError):
    """Raised when server synchronization fails."""


class SessionManager:
    """
    Manage Coach module session blobs locally and sync when online.

    Sessions modified while offline are queued until ``sync_sessions`` succeeds.
    """

    def __init__(
        self,
        *,
        online: bool = True,
        sync_client: CoachSessionSyncClient | None = None,
    ) -> None:
        """
        Initialize session manager.

        Args:
            online: Whether the device currently has network connectivity.
            sync_client: Optional HTTP sync adapter (for tests).
        """
        self._online = online
        self._sync_client = sync_client or CoachSessionSyncClient()
        self._sessions: dict[str, dict[str, Any]] = {}
        self._pending_sync: set[str] = set()

    @property
    def online(self) -> bool:
        """Return current connectivity state."""
        return self._online

    def set_online(self, online: bool) -> None:
        """
        Update connectivity state (e.g. when the Coach app regains network).

        Args:
            online: True when network is available.
        """
        self._online = online

    def pending_sync_count(self) -> int:
        """Return how many sessions are waiting to sync."""
        return len(self._pending_sync)

    def store_session_data(self, session_id: str, data: dict[str, Any]) -> None:
        """
        Persist session data locally and queue for sync.

        Args:
            session_id: Unique session identifier.
            data: Serializable session payload.

        Raises:
            SessionManagerError: If session_id or data is invalid.
        """
        if not session_id or not session_id.strip():
            raise SessionManagerError("session_id is required")
        if not isinstance(data, dict):
            raise SessionManagerError("data must be a dictionary")
        sid = session_id.strip()
        self._sessions[sid] = copy.deepcopy(data)
        self._pending_sync.add(sid)

    def retrieve_session_data(self, session_id: str) -> dict[str, Any]:
        """
        Load a copy of session data from local storage.

        Args:
            session_id: Session identifier.

        Returns:
            Deep copy of stored session payload.

        Raises:
            SessionNotFoundError: When the session does not exist.
        """
        if not session_id or not session_id.strip():
            raise SessionManagerError("session_id is required")
        sid = session_id.strip()
        if sid not in self._sessions:
            raise SessionNotFoundError("Session not found")
        return copy.deepcopy(self._sessions[sid])

    def sync_sessions(self) -> None:
        """
        Push all pending sessions to the server when online.

        Raises:
            SessionOfflineError: When called without network connectivity.
            SessionSyncError: When sync HTTP calls fail or URL is not configured.
        """
        if not self._online:
            raise SessionOfflineError("Cannot sync sessions while offline")
        if not self._pending_sync:
            return
        if not self._sync_client.is_configured:
            raise SessionSyncError("Coach session sync URL is not configured")

        failures: list[str] = []
        for sid in list(self._pending_sync):
            try:
                self._sync_client.push_session(sid, self._sessions[sid])
            except CoachSessionSyncClientError:
                failures.append(sid)
            else:
                self._pending_sync.discard(sid)

        if failures:
            raise SessionSyncError(
                f"Failed to sync {len(failures)} session(s); will retry when online",
            )