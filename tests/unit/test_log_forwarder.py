"""Unit tests for loguru centralized sink."""

from unittest.mock import MagicMock, patch

from app.core.log_forwarder import centralized_log_sink


def test_centralized_sink_enqueues_record() -> None:
    """Sink converts loguru records into centralized queue entries."""
    mock_service = MagicMock()
    mock_service.is_enabled = True
    message = MagicMock()
    message.record = {
        "level": MagicMock(name="INFO"),
        "message": "hello",
        "name": "test",
        "function": "fn",
        "line": 1,
        "extra": {"log_source": "fastapi", "request_id": "rid"},
    }
    message.record["level"].name = "INFO"
    with patch(
        "app.core.log_forwarder.get_centralized_logging_service",
        return_value=mock_service,
    ):
        centralized_log_sink(message)
    mock_service.build_log_entry.assert_called_once()
    mock_service.enqueue.assert_called_once()