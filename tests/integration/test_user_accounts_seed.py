"""User account seeding and data-integrity tests."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_account import UserAccount


@pytest.mark.asyncio
async def test_seed_five_personas_four_rows_in_database(
    db_session: AsyncSession,
    seeded_user_accounts: dict,
    test_users: dict,
) -> None:
    """Four personas are persisted; new-user persona is not."""
    result = await db_session.execute(select(UserAccount))
    rows = list(result.scalars().all())
    assert len(rows) == 4
    assert test_users["new"]["subject"] is None
    assert "inactive" in seeded_user_accounts


@pytest.mark.asyncio
async def test_inactive_account_row_marked_suspended(
    db_session: AsyncSession,
    seeded_user_accounts: dict,
) -> None:
    """Inactive persona maps to suspended account_status in the database."""
    account_id = seeded_user_accounts["inactive"]
    row = await db_session.get(UserAccount, account_id)
    assert row is not None
    assert row.account_status == "suspended"
