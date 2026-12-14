"""Unit tests for Coach SessionManager offline sync utility."""

from unittest.mock import MagicMock

import pytest

from app.clients.coach_session_sync_client import CoachSessionSyncClient
from app.utils.session_manager import (
    SessionManager,
    SessionNotFoundError,
    SessionOfflineError,
    SessionSyncError,
)


@pytest.fixture
def sync_client() -> MagicMock:
    """Mock sync client with configuration enabled."""
    client = MagicMock(spec=CoachSessionSyncClient)
    client.is_configured = True
    return client


def test_store_and_retrieve_session_data(sync_client: MagicMock) -> None:
    """Stored payloads are returned as deep copies."""
    manager = SessionManager(online=True, sync_client=sync_client)
    payload = {"drill_id": "d1", "zoom": 1.25}
    manager.store_session_data("sess-1", payload)
    retrieved = manager.retrieve_session_data("sess-1")
    assert retrieved == payload
    retrieved["zoom"] = 2.0
    assert manager.retrieve_session_data("sess-1")["zoom"] == 1.25


def test_retrieve_missing_session_raises(sync_client: MagicMock) -> None:
    """Unknown session ids raise SessionNotFoundError."""
    manager = SessionManager(sync_client=sync_client)
    with pytest.raises(SessionNotFoundError):
        manager.retrieve_session_data("missing")


def test_offline_store_queues_pending_sync(sync_client: MagicMock) -> None:
    """Offline writes remain pending until a successful sync."""
    manager = SessionManager(online=False, sync_client=sync_client)
    manager.store_session_data("sess-offline", {"state": "draft"})
    assert manager.pending_sync_count() == 1
    with pytest.raises(SessionOfflineError):
        manager.sync_sessions()
    sync_client.push_session.assert_not_called()


def test_online_sync_pushes_pending_sessions(sync_client: MagicMock) -> None:
    """Online sync uploads all pending sessions and clears the queue."""
    manager = SessionManager(online=True, sync_client=sync_client)
    manager.store_session_data("sess-a", {"a": 1})
    manager.store_session_data("sess-b", {"b": 2})
    manager.sync_sessions()
    assert manager.pending_sync_count() == 0
    assert sync_client.push_session.call_count == 2
    sync_client.push_session.assert_any_call("sess-a", {"a": 1})
    sync_client.push_session.assert_any_call("sess-b", {"b": 2})


def test_transition_offline_to_online_sync(sync_client: MagicMock) -> None:
    """Sessions stored offline sync after connectivity returns."""
    manager = SessionManager(online=False, sync_client=sync_client)
    manager.store_session_data("sess-reconnect", {"status": "pending"})
    manager.set_online(True)
    manager.sync_sessions()
    assert manager.pending_sync_count() == 0
    sync_client.push_session.assert_called_once_with("sess-reconnect", {"status": "pending"})


def test_sync_partial_failure_keeps_failed_pending(sync_client: MagicMock) -> None:
    """A failed upload leaves that session in the pending set."""
    from app.clients.coach_session_sync_client import CoachSessionSyncClientError

    def push_side_effect(session_id: str, _data: dict) -> None:
        if session_id == "sess-bad":
            raise CoachSessionSyncClientError("network error")

    sync_client.push_session.side_effect = push_side_effect
    manager = SessionManager(online=True, sync_client=sync_client)
    manager.store_session_data("sess-ok", {"ok": True})
    manager.store_session_data("sess-bad", {"ok": False})
    with pytest.raises(SessionSyncError):
        manager.sync_sessions()
    assert manager.pending_sync_count() == 1
    assert manager.retrieve_session_data("sess-bad") == {"ok": False}


def test_sync_without_configured_url_raises(sync_client: MagicMock) -> None:
    """Sync raises when the HTTP endpoint is not configured."""
    sync_client.is_configured = False
    manager = SessionManager(online=True, sync_client=sync_client)
    manager.store_session_data("sess-1", {"x": 1})
    with pytest.raises(SessionSyncError, match="not configured"):
        manager.sync_sessions()