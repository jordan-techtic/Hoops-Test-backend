"""Handle Stripe payment failures, dunning, suspension, and reactivation."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.exceptions.http import BadRequestException, NotFoundException
from app.models.user_account import UserAccount
from app.repositories.user_account_repository import UserAccountRepository
from app.schemas.billing_notification import BillingEmailDispatchRequest
from app.schemas.payment_failure import StripePaymentFailureData
from app.services.billing_email_dispatch_service import BillingEmailDispatchService
from app.services.stripe_client import StripeClient, StripeClientError

_FAILURE_EVENT_TYPES = frozenset(
    {
        "invoice.payment_failed",
        "payment_intent.payment_failed",
    },
)
_SUCCESS_EVENT_TYPES = frozenset(
    {
        "invoice.payment_succeeded",
        "payment_intent.succeeded",
    },
)


class StripePaymentFailureService:
    """Process Stripe payment notifications and manage account dunning state."""

    def __init__(
        self,
        session: AsyncSession,
        stripe_client: StripeClient | None = None,
        notifier: BillingEmailDispatchService | None = None,
    ) -> None:
        """Initialize with database session and integration adapters."""
        self._repo = UserAccountRepository(session)
        self._stripe = stripe_client
        self._notifier = notifier or BillingEmailDispatchService()

    def _get_stripe(self) -> StripeClient:
        """Lazy Stripe client."""
        return self._stripe or StripeClient()

    @staticmethod
    def _extract_customer_id_from_event(event: dict[str, Any]) -> str | None:
        """Read Stripe customer id from event payload."""
        data = event.get("data") or {}
        obj = data.get("object") or {}
        customer = obj.get("customer")
        if isinstance(customer, str):
            return customer
        if isinstance(customer, dict):
            return customer.get("id")
        return None

    async def _notify_if_possible(
        self,
        account: UserAccount,
        event_type: str,
    ) -> None:
        """Send billing email when account has an email and templates are configured."""
        if not account.email:
            return
        billing_event = "dunning" if event_type != "invoice.payment_succeeded" else "receipt"
        try:
            await self._notifier.dispatch_billing_email(
                BillingEmailDispatchRequest(
                    event_type=billing_event,
                    user_email=account.email,
                ),
            )
        except BadRequestException:
            logger.info(
                "Skipping billing email for customer={cid}: SendGrid not configured",
                cid=account.stripe_customer_id,
            )

    async def _apply_grace_expiry(self, account: UserAccount) -> None:
        """Suspend account when grace period has ended without payment."""
        if account.dunning_status != "grace_period" or account.grace_period_end is None:
            return
        now = datetime.now(timezone.utc)
        grace_end = account.grace_period_end
        if grace_end.tzinfo is None:
            grace_end = grace_end.replace(tzinfo=timezone.utc)
        if now <= grace_end:
            return
        account.account_status = "suspended"
        account.dunning_status = "suspended"
        await self._repo.update(account)
        await self._notify_if_possible(account, "invoice.payment_failed")

    async def _start_dunning(self, account: UserAccount) -> None:
        """Begin grace period after a payment failure."""
        if account.dunning_status == "suspended" and account.account_status == "suspended":
            await self._notify_if_possible(account, "invoice.payment_failed")
            return
        grace_end = datetime.now(timezone.utc) + timedelta(
            days=settings.payment_dunning_grace_period_days,
        )
        account.dunning_status = "grace_period"
        account.grace_period_end = grace_end
        account.account_status = "active"
        await self._repo.update(account)
        await self._notify_if_possible(account, "invoice.payment_failed")

    async def _reactivate(self, account: UserAccount) -> None:
        """Clear dunning and restore active status after successful payment."""
        account.account_status = "active"
        account.dunning_status = "resolved"
        account.grace_period_end = None
        await self._repo.update(account)
        await self._notify_if_possible(account, "invoice.payment_succeeded")

    def _verify_webhook_sync(self, payload: bytes, signature_header: str) -> dict[str, Any]:
        """Verify Stripe webhook signature and return parsed event."""
        try:
            return self._get_stripe().construct_webhook_event(payload, signature_header)
        except StripeClientError as exc:
            raise BadRequestException("Unable to verify Stripe webhook signature") from exc

    async def process_webhook_notification(
        self,
        payload: bytes,
        stripe_signature: str,
    ) -> StripePaymentFailureData:
        """
        Process a Stripe webhook after signature verification.

        Args:
            payload: Raw request body from Stripe.
            stripe_signature: Stripe-Signature header value.

        Returns:
            Processing outcome with status success or failure.

        Raises:
            BadRequestException: Invalid webhook payload or unsupported event type.
            NotFoundException: No local account for the Stripe customer.
        """
        event = await asyncio.to_thread(self._verify_webhook_sync, payload, stripe_signature)
        event_id = str(event.get("id") or "").strip()
        if not event_id:
            raise BadRequestException("Stripe event is missing an id")

        customer_id = self._extract_customer_id_from_event(event)
        if not customer_id:
            raise BadRequestException("Stripe event does not include a customer id")

        return await self._process_verified_event(event, event_id, customer_id)

    async def _process_verified_event(
        self,
        event: dict[str, Any],
        event_id: str,
        customer_id: str,
    ) -> StripePaymentFailureData:
        """Apply dunning rules for a signature-verified Stripe event."""
        event_type = str(event.get("type", ""))

        account = await self._repo.get_by_stripe_customer_id(customer_id)
        if account is None:
            raise NotFoundException("User account not found for Stripe customer")

        try:
            await self._apply_grace_expiry(account)
            refreshed = await self._repo.get_by_stripe_customer_id(customer_id)
            if refreshed is not None:
                account = refreshed

            if event_type in _SUCCESS_EVENT_TYPES:
                await self._reactivate(account)
                description = "Account reactivated after successful payment"
            elif event_type in _FAILURE_EVENT_TYPES or "payment_failed" in event_type:
                await self._start_dunning(account)
                description = (
                    f"Dunning started; grace period ends in "
                    f"{settings.payment_dunning_grace_period_days} day(s)"
                )
            else:
                raise BadRequestException(
                    f"Unsupported Stripe event type for payment failure handling: {event_type}",
                )

            self._get_stripe().handle_webhook(event)
            return StripePaymentFailureData(
                event_id=event_id,
                customer_id=customer_id,
                status="success",
                description=description,
                message="Payment notification processed",
                link="/billing/account",
            )
        except BadRequestException:
            raise
        except Exception:
            logger.exception("Stripe payment failure processing error")
            return StripePaymentFailureData(
                event_id=event_id,
                customer_id=customer_id,
                status="failure",
                description="Payment notification could not be processed",
                message="An unexpected error occurred while updating account status",
                link="/billing/account",
            )
