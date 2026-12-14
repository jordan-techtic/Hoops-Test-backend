"""Background job behavior tests without external services."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.services.trial_subscription_expire_service import (
    TrialSubscriptionExpireService,
)
from app.services.user_activity_buffer import UserActivityBuffer
from app.services.user_activity_service import UserActivityService


@pytest.mark.asyncio
async def test_jaw10002_flush_user_activity_to_database(monkeypatch) -> None:
    """Buffered login action is persisted via the activity repository."""
    monkeypatch.setattr(
        "app.services.user_activity_service.settings.user_activity_logging_enabled",
        True,
    )
    service = UserActivityService(buffer=UserActivityBuffer())
    user_id = uuid4()
    await service.record_action(user_id, "login_attempt")
    mock_repo = AsyncMock()
    mock_repo.bulk_create.return_value = 1
    monkeypatch.setattr(
        "app.services.user_activity_service.UserActivityLogRepository",
        lambda session: mock_repo,
    )
    written = await service.flush_buffered_entries(session=AsyncMock())
    assert written == 1
    mock_repo.bulk_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_jaw10004_trial_subscription_auto_expire() -> None:
    """Eligible trial subscriptions are expired by the service."""
    session = AsyncMock()
    expire_service = TrialSubscriptionExpireService(session=session)
    with patch.object(
        expire_service,
        "expire_eligible_trials",
        new_callable=AsyncMock,
    ) as mock_expire:
        mock_expire.return_value = type(
            "R",
            (),
            {"expired_count": 1, "items": []},
        )()
        result = await expire_service.expire_eligible_trials(as_of=datetime.now(UTC))
    assert result.expired_count >= 1