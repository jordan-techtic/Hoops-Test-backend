"""Data access for user activity logs."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_activity_log import UserActivityLog
from app.schemas.user_activity import UserActivityEntry


class UserActivityLogRepository:
    """PostgreSQL persistence for user activity audit rows."""

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    async def bulk_create(self, entries: list[UserActivityEntry]) -> int:
        """
        Insert multiple activity log rows in one transaction.

        Args:
            entries: Buffered events to persist.

        Returns:
            Number of rows inserted.
        """
        if not entries:
            return 0
        rows = [
            UserActivityLog(
                user_id=entry.user_id,
                action=entry.action,
                timestamp=entry.timestamp,
            )
            for entry in entries
        ]
        self._session.add_all(rows)
        await self._session.commit()
        return len(rows)