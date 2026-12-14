"""Data access for user billing accounts."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_account import UserAccount


class UserAccountRepository:
    """PostgreSQL persistence for user accounts."""

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    async def get_by_id(self, account_id: uuid.UUID) -> UserAccount | None:
        """Fetch account by primary key (platform user id)."""
        result = await self._session.execute(
            select(UserAccount).where(UserAccount.id == account_id),
        )
        return result.scalar_one_or_none()

    async def get_by_stripe_customer_id(self, customer_id: str) -> UserAccount | None:
        """Fetch account by Stripe customer id."""
        result = await self._session.execute(
            select(UserAccount).where(UserAccount.stripe_customer_id == customer_id),
        )
        return result.scalar_one_or_none()

    async def update(self, account: UserAccount) -> UserAccount:
        """Persist account changes."""
        await self._session.commit()
        await self._session.refresh(account)
        return account