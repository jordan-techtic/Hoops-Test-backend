"""Unit tests for Coach session HTTP sync client."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.clients.coach_session_sync_client import (
    CoachSessionSyncClient,
    CoachSessionSyncClientError,
)


def test_push_session_success() -> None:
    """Successful HTTP PUT completes without error."""
    client = CoachSessionSyncClient(sync_url="https://api.example.com/api/v1/coach/sessions")
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    with patch("app.clients.coach_session_sync_client.httpx.Client") as mock_client_cls:
        mock_http = MagicMock()
        mock_http.put.return_value = mock_response
        mock_client_cls.return_value.__enter__.return_value = mock_http
        client.push_session("sess-1", {"zoom": 1.0})
    mock_http.put.assert_called_once_with(
        "https://api.example.com/api/v1/coach/sessions/sess-1",
        json={"zoom": 1.0},
    )


def test_push_session_http_error() -> None:
    """HTTP failures raise CoachSessionSyncClientError."""
    client = CoachSessionSyncClient(sync_url="https://api.example.com/api/v1/coach/sessions")
    with patch("app.clients.coach_session_sync_client.httpx.Client") as mock_client_cls:
        mock_http = MagicMock()
        mock_http.put.side_effect = httpx.ConnectError("offline")
        mock_client_cls.return_value.__enter__.return_value = mock_http
        with pytest.raises(CoachSessionSyncClientError):
            client.push_session("sess-1", {})


def test_push_session_requires_url() -> None:
    """Missing sync URL raises CoachSessionSyncClientError."""
    client = CoachSessionSyncClient(sync_url=None)
    with pytest.raises(CoachSessionSyncClientError, match="not configured"):
        client.push_session("sess-1", {})