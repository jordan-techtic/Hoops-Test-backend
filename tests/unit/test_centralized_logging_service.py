"""Unit tests for centralized logging service."""

import contextlib
from unittest.mock import MagicMock, patch

from app.services.centralized_logging_service import CentralizedLoggingService


@contextlib.contextmanager
def _enabled(batch_size: int = 25):
    """Patch settings so centralized logging is enabled in unit tests."""
    with (
        patch("app.services.centralized_logging_service.settings.logging_enabled", True),
        patch(
            "app.services.centralized_logging_service.settings.logging_batch_size",
            batch_size,
        ),
    ):
        yield


def test_forward_mobile_logs_sends_batch() -> None:
    """Mobile log batches are normalized and forwarded."""
    mock_client = MagicMock()
    mock_client.is_configured = True
    mock_client.send_batch.return_value = True
    service = CentralizedLoggingService(client=mock_client)
    with _enabled():
        ok = service.forward_mobile_logs(
            [{"message": "screen viewed", "level": "INFO"}],
        )
    assert ok is True
    sent = mock_client.send_batch.call_args[0][0]
    assert sent[0]["source"] == "mobile"


def test_enqueue_flushes_at_batch_size() -> None:
    """Buffered logs flush when batch size is reached."""
    mock_client = MagicMock()
    mock_client.is_configured = True
    mock_client.send_batch.return_value = True
    service = CentralizedLoggingService(client=mock_client)
    with _enabled(batch_size=2):
        service.enqueue({"message": "a"})
        assert mock_client.send_batch.call_count == 0
        service.enqueue({"message": "b"})
        assert mock_client.send_batch.call_count == 1


def test_forwarding_disabled_without_endpoint() -> None:
    """Service is disabled when remote endpoint is not configured."""
    mock_client = MagicMock()
    mock_client.is_configured = False
    service = CentralizedLoggingService(client=mock_client)
    with _enabled():
        assert service.is_enabled is False
        service.enqueue({"message": "x"})
        mock_client.send_batch.assert_not_called()