#!/usr/bin/env python3
"""Verify PostgreSQL connectivity using the application settings."""

import asyncio
import sys

from sqlalchemy import text

from app.db.session import AsyncSessionLocal


async def main() -> int:
    """
    Run SELECT 1 against the configured database.

    Returns:
        Process exit code (0 success, 1 failure).
    """
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        print("Database connectivity: OK")
        return 0
    except Exception as exc:
        print(f"Database connectivity: FAILED ({exc})", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))