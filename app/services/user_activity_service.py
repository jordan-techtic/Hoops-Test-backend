"""User activity capture and scheduled persistence."""

from __future__ import annotations

import uuid
from functools import lru_cache

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.repositories.user_activity_log_repository import UserActivityLogRepository
from app.schemas.user_activity import (
    UNKNOWN_USER_ID,
    UserActivityEntry,
    subject_to_user_id,
)
from app.services.user_activity_buffer import (
    UserActivityBuffer,
    get_user_activity_buffer,
)


class UserActivityService:
    """Enqueue user actions and flush them to the database on a schedule."""

    def __init__(self, buffer: UserActivityBuffer | None = None) -> None:
        """Initialize with optional buffer override (for tests)."""
        self._buffer = buffer or get_user_activity_buffer()

    @property
    def enabled(self) -> bool:
        """Whether activity capture is enabled."""
        return settings.user_activity_logging_enabled

    async def record_action(self, user_id: uuid.UUID, action: str) -> None:
        """
        Buffer a user action for later persistence.

        Args:
            user_id: User identifier.
            action: Action label (e.g. page visit or API call).
        """
        if not self.enabled:
            return
        await self._buffer.enqueue(UserActivityEntry(user_id=user_id, action=action))

    async def record_subject_action(self, subject: str, action: str) -> None:
        """Record an action for a JWT subject string."""
        await self.record_action(subject_to_user_id(subject), action)

    async def record_login_attempt(self, *, subject: str | None, success: bool) -> None:
        """
        Log a login attempt outcome.

        Args:
            subject: Authenticated user subject when known.
            success: Whether authentication succeeded.
        """
        if not self.enabled:
            return
        user_id = subject_to_user_id(subject) if subject else UNKNOWN_USER_ID
        action = "login_success" if success else "login_attempt_failed"
        await self.record_action(user_id, action)

    async def flush_buffered_entries(self, session: AsyncSession | None = None) -> int:
        """
        Persist all buffered entries to PostgreSQL.

        Args:
            session: Optional session; creates one when omitted.

        Returns:
            Number of rows written.
        """
        entries = await self._buffer.drain()
        if not entries:
            return 0

        if session is not None:
            return await UserActivityLogRepository(session).bulk_create(entries)

        async with AsyncSessionLocal() as owned_session:
            try:
                count = await UserActivityLogRepository(owned_session).bulk_create(entries)
                logger.info("Flushed {count} user activity log rows", count=count)
                return count
            except Exception:
                await owned_session.rollback()
                logger.exception("Failed to flush user activity logs; re-queueing entries")
                for entry in entries:
                    await self._buffer.enqueue(entry)
                raise


@lru_cache
def get_user_activity_service() -> UserActivityService:
    """Process-wide user activity service singleton."""
    return UserActivityService()