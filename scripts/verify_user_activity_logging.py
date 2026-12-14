#!/usr/bin/env python3
"""Verify user activity buffer flush against the database."""

import asyncio
import sys
from uuid import uuid4

from app.services.user_activity_service import UserActivityService


async def main() -> int:
    """Enqueue a sample event and flush it."""
    service = UserActivityService()
    await service.record_action(uuid4(), "verify_user_activity_logging")
    written = await service.flush_buffered_entries()
    print(f"Flushed {written} user activity row(s)")
    return 0 if written == 1 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))