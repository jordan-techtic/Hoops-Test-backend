"""Data access for subscriptions and status audit logs."""

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.subscription import Subscription, SubscriptionStatusLog


class SubscriptionRepository:
    """PostgreSQL persistence for subscription lifecycle."""

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    async def list_trials_eligible_for_expiry(self, as_of: datetime) -> list[Subscription]:
        """
        Return trial subscriptions that exceeded the trial window.

        Args:
            as_of: Reference timestamp (typically UTC now).

        Returns:
            Subscriptions still in trial status that should expire.
        """
        as_of_date = as_of.date()
        trial_days = settings.subscription_trial_period_days
        started_cutoff = as_of - timedelta(days=trial_days)

        stmt = select(Subscription).where(
            Subscription.status == "trial",
            Subscription.plan_type == "trial",
            or_(
                and_(
                    Subscription.expiry_date.is_not(None),
                    Subscription.expiry_date <= as_of_date,
                ),
                and_(
                    Subscription.expiry_date.is_(None),
                    Subscription.started_at <= started_cutoff,
                ),
            ),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def expire_subscription(
        self,
        subscription: Subscription,
        *,
        expiry_date: date,
        reason: str,
    ) -> Subscription:
        """
        Mark a trial subscription expired and write an audit log row.

        Args:
            subscription: Trial subscription entity.
            expiry_date: Expiration date to persist.
            reason: Audit reason string.

        Returns:
            Updated subscription.
        """
        previous = subscription.status
        subscription.status = "expired"
        subscription.expiry_date = expiry_date
        log_row = SubscriptionStatusLog(
            subscription_id=subscription.id,
            previous_status=previous,
            new_status="expired",
            reason=reason,
        )
        self._session.add(log_row)
        await self._session.commit()
        await self._session.refresh(subscription)
        return subscription

    async def get_active_by_user_id(self, user_id: uuid.UUID) -> Subscription | None:
        """Fetch the active paid/trial subscription for a user."""
        stmt = (
            select(Subscription)
            .where(
                Subscription.user_id == user_id,
                Subscription.status.in_(("trial", "active")),
            )
            .order_by(Subscription.updated_at.desc(), Subscription.id.asc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_billing_after_proration(
        self,
        subscription: Subscription,
        *,
        new_plan_id: str,
        proration_amount: float,
    ) -> Subscription:
        """Persist plan change and last proration amount."""
        from decimal import Decimal

        subscription.stripe_plan_id = new_plan_id
        subscription.last_proration_amount = Decimal(str(proration_amount))
        subscription.plan_type = "paid"
        subscription.status = "active"
        await self._session.commit()
        await self._session.refresh(subscription)
        return subscription