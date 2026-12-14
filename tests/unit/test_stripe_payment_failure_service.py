"""Unit tests for Stripe payment failure dunning service."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.user_account import UserAccount
from app.repositories.user_account_repository import UserAccountRepository
from app.services.stripe_payment_failure_service import StripePaymentFailureService


@pytest.mark.asyncio
async def test_start_dunning_on_payment_failed(monkeypatch) -> None:
    """Payment failed event starts grace period."""
    monkeypatch.setattr(
        "app.services.stripe_payment_failure_service.settings.payment_dunning_grace_period_days",
        7,
    )
    session = AsyncMock()
    account = UserAccount(
        stripe_customer_id="cus_1",
        email="user@example.com",
        account_status="active",
        dunning_status="none",
    )
    repo = MagicMock(spec=UserAccountRepository)
    repo.get_by_stripe_customer_id = AsyncMock(return_value=account)
    repo.update = AsyncMock(return_value=account)

    stripe = MagicMock()
    stripe.construct_webhook_event.return_value = {
        "id": "evt_1",
        "type": "invoice.payment_failed",
        "data": {"object": {"customer": "cus_1"}},
    }
    stripe.handle_webhook = MagicMock()

    notifier = AsyncMock()
    notifier.dispatch_billing_email = AsyncMock()

    service = StripePaymentFailureService(session, stripe_client=stripe, notifier=notifier)
    service._repo = repo

    result = await service.process_webhook_notification(b"{}", "sig")

    assert result.status == "success"
    assert account.dunning_status == "grace_period"
    assert account.grace_period_end is not None
    repo.update.assert_awaited()


@pytest.mark.asyncio
async def test_suspend_after_grace_expired(monkeypatch) -> None:
    """Expired grace period suspends the account before handling a new failure."""
    account = UserAccount(
        stripe_customer_id="cus_1",
        email="user@example.com",
        account_status="active",
        dunning_status="grace_period",
        grace_period_end=datetime.now(timezone.utc) - timedelta(days=1),
    )
    repo = MagicMock(spec=UserAccountRepository)
    repo.get_by_stripe_customer_id = AsyncMock(side_effect=[account, account])
    repo.update = AsyncMock(return_value=account)

    stripe = MagicMock()
    stripe.construct_webhook_event.return_value = {
        "id": "evt_2",
        "type": "invoice.payment_failed",
        "data": {"object": {"customer": "cus_1"}},
    }
    stripe.handle_webhook = MagicMock()

    service = StripePaymentFailureService(AsyncMock(), stripe_client=stripe)
    service._repo = repo

    await service.process_webhook_notification(b"{}", "sig")

    assert account.account_status == "suspended"
    assert account.dunning_status == "suspended"


@pytest.mark.asyncio
async def test_reactivate_on_payment_succeeded() -> None:
    """Successful payment clears dunning and restores active status."""
    account = UserAccount(
        stripe_customer_id="cus_1",
        email="user@example.com",
        account_status="suspended",
        dunning_status="suspended",
        grace_period_end=datetime.now(timezone.utc),
    )
    repo = MagicMock(spec=UserAccountRepository)
    repo.get_by_stripe_customer_id = AsyncMock(side_effect=[account, account])
    repo.update = AsyncMock(return_value=account)

    stripe = MagicMock()
    stripe.construct_webhook_event.return_value = {
        "id": "evt_3",
        "type": "invoice.payment_succeeded",
        "data": {"object": {"customer": "cus_1"}},
    }
    stripe.handle_webhook = MagicMock()

    service = StripePaymentFailureService(AsyncMock(), stripe_client=stripe)
    service._repo = repo

    result = await service.process_webhook_notification(b"{}", "sig")

    assert result.status == "success"
    assert account.account_status == "active"
    assert account.dunning_status == "resolved"
    assert account.grace_period_end is None
