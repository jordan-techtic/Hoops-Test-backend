"""Expire trial subscriptions after the configured trial period."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from loguru import logger
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.repositories.subscription_repository import SubscriptionRepository


class ExpiredTrialRecord(BaseModel):
    """Summary of a subscription auto-expired by the daily job."""

    subscription_id: UUID = Field(description="Subscription identifier")
    status: str = Field(description="New status after expiration", examples=["Expired"])
    expiry_date: str = Field(description="ISO expiry date applied to the subscription")


class TrialExpireRunResult(BaseModel):
    """Outcome of a single trial expiration job run."""

    expired_count: int = Field(description="Number of subscriptions expired")
    items: list[ExpiredTrialRecord] = Field(default_factory=list)


class TrialSubscriptionExpireService:
    """System process that expires stale trial subscriptions."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        """Optional session for tests; creates own session when omitted."""
        self._session = session

    async def expire_eligible_trials(
        self,
        *,
        as_of: datetime | None = None,
    ) -> TrialExpireRunResult:
        """
        Expire trial subscriptions that reached the trial period limit.

        Args:
            as_of: Reference time for eligibility (defaults to UTC now).

        Returns:
            Summary of expired subscriptions.
        """
        reference = as_of or datetime.now(timezone.utc)

        async def _run(session: AsyncSession) -> TrialExpireRunResult:
            repo = SubscriptionRepository(session)
            candidates = await repo.list_trials_eligible_for_expiry(reference)
            expired_items: list[ExpiredTrialRecord] = []

            for subscription in candidates:
                expiry = subscription.expiry_date or reference.date()
                updated = await repo.expire_subscription(
                    subscription,
                    expiry_date=expiry,
                    reason="trial_period_elapsed_auto_expire",
                )
                logger.bind(
                    log_source="subscription_management",
                    event="subscription_status_changed",
                    subscription_id=str(updated.id),
                    previous_status="trial",
                    new_status="Expired",
                    expiry_date=expiry.isoformat(),
                ).info("Trial subscription expired automatically")
                expired_items.append(
                    ExpiredTrialRecord(
                        subscription_id=updated.id,
                        status="Expired",
                        expiry_date=expiry.isoformat(),
                    ),
                )

            return TrialExpireRunResult(
                expired_count=len(expired_items),
                items=expired_items,
            )

        if self._session is not None:
            return await _run(self._session)

        async with AsyncSessionLocal() as session:
            return await _run(session)


async def run_trial_subscription_expire_job() -> TrialExpireRunResult:
    """Entry point for the daily background scheduler."""
    if not settings.subscription_trial_expire_job_enabled:
        logger.info("Trial subscription auto-expire job is disabled")
        return TrialExpireRunResult(expired_count=0, items=[])
    service = TrialSubscriptionExpireService()
    result = await service.expire_eligible_trials()
    logger.info(
        "Trial auto-expire job completed expired_count={count}",
        count=result.expired_count,
    )
    return result