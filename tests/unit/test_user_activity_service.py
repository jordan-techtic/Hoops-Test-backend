"""Unit tests for user activity logging."""

from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest

from app.schemas.user_activity import UNKNOWN_USER_ID, subject_to_user_id
from app.services.user_activity_buffer import UserActivityBuffer
from app.services.user_activity_service import UserActivityService


@pytest.mark.asyncio
async def test_buffer_drain_returns_enqueued_entries(monkeypatch) -> None:
    """Buffered events are returned once on drain."""
    monkeypatch.setattr(
        "app.services.user_activity_service.settings.user_activity_logging_enabled",
        True,
    )
    buffer = UserActivityBuffer()
    service = UserActivityService(buffer=buffer)
    user_id = uuid4()
    await service.record_action(user_id, "GET /api/v1/health")
    assert await buffer.size() == 1
    entries = await buffer.drain()
    assert len(entries) == 1
    assert entries[0].user_id == user_id
    assert await buffer.size() == 0


def test_subject_to_user_id_parses_uuid_string() -> None:
    """UUID subjects parse directly."""
    uid = uuid4()
    assert subject_to_user_id(str(uid)) == uid


def test_subject_to_user_id_hashes_non_uuid() -> None:
    """Non-UUID subjects map to deterministic UUIDs."""
    a = subject_to_user_id("admin-1")
    b = subject_to_user_id("admin-1")
    assert a == b
    assert isinstance(a, UUID)


@pytest.mark.asyncio
async def test_record_login_attempt_failed_uses_unknown_user(monkeypatch) -> None:
    """Failed login attempts without a subject use the unknown user id."""
    monkeypatch.setattr(
        "app.services.user_activity_service.settings.user_activity_logging_enabled",
        True,
    )
    buffer = UserActivityBuffer()
    service = UserActivityService(buffer=buffer)
    await service.record_login_attempt(subject=None, success=False)
    entries = await buffer.drain()
    assert entries[0].user_id == UNKNOWN_USER_ID
    assert entries[0].action == "login_attempt_failed"


@pytest.mark.asyncio
async def test_flush_persists_via_repository(monkeypatch) -> None:
    """Flush delegates bulk insert to the repository."""
    monkeypatch.setattr(
        "app.services.user_activity_service.settings.user_activity_logging_enabled",
        True,
    )
    buffer = UserActivityBuffer()
    service = UserActivityService(buffer=buffer)
    await service.record_action(uuid4(), "page_visit")

    mock_repo = AsyncMock()
    mock_repo.bulk_create.return_value = 1
    monkeypatch.setattr(
        "app.services.user_activity_service.UserActivityLogRepository",
        lambda session: mock_repo,
    )

    session = AsyncMock()
    count = await service.flush_buffered_entries(session=session)
    assert count == 1
    mock_repo.bulk_create.assert_awaited_once()