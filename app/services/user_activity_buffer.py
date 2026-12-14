"""In-memory buffer for user activity events awaiting scheduled flush."""

import asyncio
from functools import lru_cache

from app.schemas.user_activity import UserActivityEntry


class UserActivityBuffer:
    """Thread-safe asyncio buffer for activity records."""

    def __init__(self) -> None:
        """Initialize an empty buffer."""
        self._lock = asyncio.Lock()
        self._items: list[UserActivityEntry] = []

    async def enqueue(self, entry: UserActivityEntry) -> None:
        """
        Add an activity entry to the buffer.

        Args:
            entry: Activity event to persist on the next flush.
        """
        async with self._lock:
            self._items.append(entry)

    async def drain(self) -> list[UserActivityEntry]:
        """
        Remove and return all buffered entries.

        Returns:
            Snapshot of buffered activity events.
        """
        async with self._lock:
            drained = list(self._items)
            self._items.clear()
            return drained

    async def size(self) -> int:
        """Return current buffer length."""
        async with self._lock:
            return len(self._items)


@lru_cache
def get_user_activity_buffer() -> UserActivityBuffer:
    """Return the process-wide user activity buffer singleton."""
    return UserActivityBuffer()