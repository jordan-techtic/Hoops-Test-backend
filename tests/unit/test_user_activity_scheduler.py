"""Unit tests for user activity background scheduler."""

import asyncio

import pytest

from app.services.user_activity_service import UserActivityService
from app.services.user_activity_buffer import UserActivityBuffer
from app.jobs.user_activity_scheduler import UserActivityScheduler


@pytest.mark.asyncio
async def test_scheduler_runs_flush_on_interval(monkeypatch) -> None:
    """Scheduler triggers flush without manual intervention."""
    buffer = UserActivityBuffer()
    service = UserActivityService(buffer=buffer)
    flush_calls = 0

    async def mock_flush(session=None):
        nonlocal flush_calls
        flush_calls += 1
        return 0

    monkeypatch.setattr(service, "flush_buffered_entries", mock_flush)
    monkeypatch.setattr(
        "app.jobs.user_activity_scheduler.settings.user_activity_logging_enabled",
        True,
    )
    monkeypatch.setattr(
        "app.jobs.user_activity_scheduler.settings.user_activity_flush_interval_seconds",
        0.05,
    )

    scheduler = UserActivityScheduler(service=service)
    scheduler.start()
    await asyncio.sleep(0.15)
    await scheduler.stop()
    assert flush_calls >= 1