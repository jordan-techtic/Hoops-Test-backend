"""Database-backed background job tests (JAW-10002, JAW-10004)."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.subscription import Subscription
from app.services.trial_subscription_expire_service import TrialSubscriptionExpireService
from app.services.user_activity_buffer import UserActivityBuffer
from app.services.user_activity_service import UserActivityService


@pytest.mark.asyncio
async def test_jaw10002_flush_user_activity_to_database(db_session: AsyncSession) -> None:
    """Buffered login action is persisted to user_activity_logs."""
    service = UserActivityService(buffer=UserActivityBuffer())
    user_id = uuid4()
    await service.record_action(user_id, "login_attempt")
    written = await service.flush_buffered_entries(db_session)
    assert written == 1


@pytest.mark.asyncio
async def test_jaw10004_trial_subscription_auto_expire(db_session: AsyncSession) -> None:
    """Eligible trial subscriptions are expired by the service."""
    subscription = Subscription(
        status="trial",
        plan_type="trial",
        started_at=datetime.now(timezone.utc) - timedelta(days=31),
    )
    db_session.add(subscription)
    await db_session.commit()
    service = TrialSubscriptionExpireService(session=db_session)
    result = await service.expire_eligible_trials()
    assert result.expired_count >= 1
