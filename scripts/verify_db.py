#!/usr/bin/env python3
"""Verify PostgreSQL connectivity with a simple SELECT 1 query."""

import asyncio
import sys

from sqlalchemy import text

from app.core.logging import setup_logging
from app.db.session import get_session_factory, init_db_engine


async def main() -> int:
    """Run connectivity check and return exit code."""
    setup_logging()
    init_db_engine()
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(text("SELECT 1"))
        value = result.scalar_one()
        if value != 1:
            print("Unexpected database response", file=sys.stderr)
            return 1
    print("Database connectivity OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))