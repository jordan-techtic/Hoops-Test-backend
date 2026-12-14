"""Daily scheduler for trial subscription auto-expiration."""

from __future__ import annotations

import asyncio
from functools import lru_cache

from loguru import logger

from app.core.config import settings
from app.services.trial_subscription_expire_service import (
    run_trial_subscription_expire_job,
)


class TrialSubscriptionExpireScheduler:
    """Runs the trial expiration job on a daily interval."""

    def __init__(self) -> None:
        """Initialize scheduler state."""
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def _run_loop(self) -> None:
        """Execute expiration job until stopped."""
        interval = settings.subscription_trial_expire_interval_seconds
        logger.info(
            "Trial subscription expire scheduler started (interval={interval}s)",
            interval=interval,
        )
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except TimeoutError:
                pass
            if self._stop_event.is_set():
                break
            try:
                await run_trial_subscription_expire_job()
            except Exception:
                logger.exception("Trial subscription auto-expire job failed; will retry")

        logger.info("Trial subscription expire scheduler stopped")

    def start(self) -> None:
        """Start background scheduler task."""
        if not settings.subscription_trial_expire_job_enabled:
            logger.info("Trial subscription expire scheduler disabled via configuration")
            return
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(
            self._run_loop(),
            name="trial-subscription-expire-scheduler",
        )

    async def stop(self) -> None:
        """Stop scheduler and wait for task completion."""
        if self._task is None:
            return
        self._stop_event.set()
        await self._task
        self._task = None


@lru_cache
def get_trial_subscription_expire_scheduler() -> TrialSubscriptionExpireScheduler:
    """Process-wide scheduler singleton."""
    return TrialSubscriptionExpireScheduler()