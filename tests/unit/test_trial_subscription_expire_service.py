"""Unit tests for trial subscription auto-expiration."""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.subscription import Subscription
from app.services.trial_subscription_expire_service import (
    TrialSubscriptionExpireService,
)


@pytest.mark.asyncio
async def test_expire_eligible_trials_updates_status(monkeypatch) -> None:
    """Trials past expiry are marked expired and summarized."""
    sub_id = uuid4()
    expiry = date.today() - timedelta(days=1)
    subscription = Subscription(
        id=sub_id,
        status="trial",
        plan_type="trial",
        started_at=datetime.now(UTC) - timedelta(days=31),
        expiry_date=expiry,
    )
    expired = Subscription(
        id=sub_id,
        status="expired",
        plan_type="trial",
        started_at=subscription.started_at,
        expiry_date=expiry,
    )

    mock_repo = MagicMock()
    mock_repo.list_trials_eligible_for_expiry = AsyncMock(return_value=[subscription])
    mock_repo.expire_subscription = AsyncMock(return_value=expired)

    monkeypatch.setattr(
        "app.services.trial_subscription_expire_service.SubscriptionRepository",
        lambda _session: mock_repo,
    )

    service = TrialSubscriptionExpireService(session=AsyncMock())
    result = await service.expire_eligible_trials()

    assert result.expired_count == 1
    assert result.items[0].subscription_id == sub_id
    assert result.items[0].status == "Expired"
    assert result.items[0].expiry_date == expiry.isoformat()
    mock_repo.expire_subscription.assert_awaited_once()


@pytest.mark.asyncio
async def test_expire_skipped_when_job_disabled(monkeypatch) -> None:
    """Disabled job returns zero expired subscriptions."""
    from app.services.trial_subscription_expire_service import (
        run_trial_subscription_expire_job,
    )

    monkeypatch.setattr(
        "app.services.trial_subscription_expire_service.settings.subscription_trial_expire_job_enabled",
        False,
    )
    result = await run_trial_subscription_expire_job()
    assert result.expired_count == 0