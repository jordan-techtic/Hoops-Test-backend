"""Stripe proration and billing updates for plan changes."""

from __future__ import annotations

import asyncio
from uuid import UUID

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenPayload
from app.exceptions.http import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.repositories.subscription_repository import SubscriptionRepository
from app.repositories.user_account_repository import UserAccountRepository
from app.schemas.billing_notification import BillingEmailDispatchRequest
from app.schemas.billing_proration import StripeProrationData, StripeProrationRequest
from app.schemas.user_activity import subject_to_user_id
from app.services.billing_email_dispatch_service import BillingEmailDispatchService
from app.services.stripe_client import StripeClient, StripeClientError


class StripeProrationService:
    """Calculate proration, apply Stripe plan change, notify user."""

    def __init__(
        self,
        session: AsyncSession,
        stripe_client: StripeClient | None = None,
        notifier: BillingEmailDispatchService | None = None,
    ) -> None:
        """Initialize with database session and integration clients."""
        self._subs = SubscriptionRepository(session)
        self._accounts = UserAccountRepository(session)
        self._stripe = stripe_client
        self._notifier = notifier or BillingEmailDispatchService()

    def _client(self) -> StripeClient:
        return self._stripe or StripeClient()

    def _ensure_actor_may_change_plan(self, actor: TokenPayload, user_id: UUID) -> None:
        """Allow self-service or super admin."""
        if actor.role == "super_admin":
            return
        if subject_to_user_id(actor.sub) != user_id:
            raise ForbiddenException("You may only change your own subscription plan")

    async def apply_plan_change_proration(
        self,
        body: StripeProrationRequest,
        actor: TokenPayload,
    ) -> StripeProrationData:
        """
        Calculate proration, modify Stripe subscription, update local billing, notify user.

        Args:
            body: Target user and new Stripe plan id.
            actor: Authenticated JWT claims.

        Returns:
            Proration outcome data.

        Raises:
            ForbiddenException: When actor cannot change the user's plan.
            NotFoundException: When no subscription exists for the user.
            BadRequestException: When Stripe subscription is missing or Stripe fails.
        """
        self._ensure_actor_may_change_plan(actor, body.user_id)

        subscription = await self._subs.get_active_by_user_id(body.user_id)
        if subscription is None:
            raise NotFoundException("Active subscription not found for user")

        stripe_sub_id = subscription.stripe_subscription_id
        if not stripe_sub_id:
            raise BadRequestException("Subscription is not linked to Stripe")

        try:
            proration_amount = await asyncio.to_thread(
                self._client().calculate_and_apply_proration,
                stripe_sub_id,
                body.new_plan_id.strip(),
            )
        except StripeClientError as exc:
            raise BadRequestException("Unable to calculate Stripe proration") from exc

        await self._subs.update_billing_after_proration(
            subscription,
            new_plan_id=body.new_plan_id.strip(),
            proration_amount=proration_amount,
        )

        account_row = await self._accounts.get_by_id(body.user_id)
        if account_row and account_row.email:
            try:
                await self._notifier.dispatch_billing_email(
                    BillingEmailDispatchRequest(
                        event_type="invoice",
                        user_email=account_row.email,
                    ),
                )
            except BadRequestException:
                logger.info(
                    "Billing notification skipped for user_id={uid}: SendGrid not configured",
                    uid=body.user_id,
                )

        logger.bind(
            log_source="billing_management",
            event="plan_proration_applied",
            user_id=str(body.user_id),
            new_plan_id=body.new_plan_id,
            proration_amount=proration_amount,
        ).info("Stripe proration applied for plan change")

        return StripeProrationData(
            user_id=body.user_id,
            new_plan_id=body.new_plan_id.strip(),
            proration_amount=float(proration_amount),
            description="Plan changed with proration applied",
            status="updated",
            message=f"Proration amount: {proration_amount}",
            link="/billing-management/account",
        )