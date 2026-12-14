"""Test database session configuration for pytest."""

import os
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", settings.database_url)

test_engine = create_async_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_test_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield a test-scoped async database session.

    Yields:
        AsyncSession for integration tests.
    """
    async with TestAsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()