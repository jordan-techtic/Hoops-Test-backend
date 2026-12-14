"""Background scheduler that periodically flushes user activity logs."""

from __future__ import annotations

import asyncio
from functools import lru_cache

from loguru import logger

from app.core.config import settings
from app.services.user_activity_service import (
    UserActivityService,
    get_user_activity_service,
)


class UserActivityScheduler:
    """Runs an asyncio loop task to flush buffered activity on an interval."""

    def __init__(self, service: UserActivityService | None = None) -> None:
        """Initialize scheduler with optional service override."""
        self._service = service or get_user_activity_service()
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def _run_loop(self) -> None:
        """Flush buffered activity until stopped."""
        interval = settings.user_activity_flush_interval_seconds
        logger.info(
            "User activity scheduler started (interval={interval}s)",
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
                await self._service.flush_buffered_entries()
            except Exception:
                logger.warning("Scheduled user activity flush failed; will retry")

        try:
            await self._service.flush_buffered_entries()
        except Exception:
            logger.warning("Final user activity flush on shutdown failed")
        logger.info("User activity scheduler stopped")

    def start(self) -> None:
        """Start the background flush task."""
        if not settings.user_activity_logging_enabled:
            logger.info("User activity scheduler disabled via configuration")
            return
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop(), name="user-activity-scheduler")

    async def stop(self) -> None:
        """Signal shutdown and wait for the task to finish."""
        if self._task is None:
            return
        self._stop_event.set()
        await self._task
        self._task = None


@lru_cache
def get_user_activity_scheduler() -> UserActivityScheduler:
    """Return the process-wide scheduler singleton."""
    return UserActivityScheduler()