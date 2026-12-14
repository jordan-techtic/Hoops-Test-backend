"""Unit tests for the log aggregation HTTP client."""

from unittest.mock import MagicMock, patch

from app.clients.log_aggregation_client import LogAggregationClient


def test_send_batch_returns_true_on_success() -> None:
    """Successful HTTP responses return True."""
    client = LogAggregationClient(endpoint="https://logs.test/ingest", api_key="secret")
    mock_response = MagicMock()
    mock_response.is_success = True
    with patch("httpx.Client") as mock_client_cls:
        mock_client = mock_client_cls.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response
        ok = client.send_batch([{"message": "test", "source": "fastapi"}])
    assert ok is True
    mock_client.post.assert_called_once()
    headers = mock_client.post.call_args.kwargs["headers"]
    assert headers["Authorization"] == "Bearer secret"


def test_send_batch_returns_false_when_not_configured() -> None:
    """Missing endpoint short-circuits without HTTP."""
    client = LogAggregationClient(endpoint=None)
    assert client.send_batch([{"message": "x"}]) is False


def test_query_recent_parses_logs_array() -> None:
    """Query endpoint list payloads are normalized."""
    client = LogAggregationClient(endpoint="https://logs.test/ingest")
    with patch("app.clients.log_aggregation_client.settings") as mock_settings:
        mock_settings.logging_query_endpoint = "https://logs.test/query"
        mock_settings.logging_http_timeout_seconds = 5.0
        mock_settings.logging_api_key = None
        mock_response = MagicMock()
        mock_response.is_success = True
        mock_response.json.return_value = {"logs": [{"source": "mobile"}]}
        with patch("httpx.Client") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__enter__.return_value
            mock_client.get.return_value = mock_response
            rows = client.query_recent(source="mobile", limit=5)
    assert len(rows) == 1