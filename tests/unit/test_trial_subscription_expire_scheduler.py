"""Unit tests for daily trial expiration scheduler."""

import asyncio

import pytest

from app.jobs.trial_subscription_expire_scheduler import TrialSubscriptionExpireScheduler


@pytest.mark.asyncio
async def test_scheduler_invokes_job(monkeypatch) -> None:
    """Scheduler runs the expiration job on interval."""
    calls = 0

    async def fake_job():
        nonlocal calls
        calls += 1
        return None

    monkeypatch.setattr(
        "app.jobs.trial_subscription_expire_scheduler.settings.subscription_trial_expire_job_enabled",
        True,
    )
    monkeypatch.setattr(
        "app.jobs.trial_subscription_expire_scheduler.settings.subscription_trial_expire_interval_seconds",
        0.05,
    )
    monkeypatch.setattr(
        "app.jobs.trial_subscription_expire_scheduler.run_trial_subscription_expire_job",
        fake_job,
    )

    scheduler = TrialSubscriptionExpireScheduler()
    scheduler.start()
    await asyncio.sleep(0.15)
    await scheduler.stop()
    assert calls >= 1