"""Unit tests for StripeProrationService."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from app.core.security import TokenPayload
from app.exceptions.http import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models.subscription import Subscription
from app.models.user_account import UserAccount
from app.schemas.billing_proration import StripeProrationRequest
from app.services.stripe_client import StripeClientError
from app.services.stripe_proration_service import StripeProrationService


@pytest.fixture
def user_id() -> UUID:
    return uuid4()


@pytest.fixture
def actor_token(user_id: UUID) -> TokenPayload:
    return TokenPayload(
        sub=str(user_id),
        role="coach",
        token_type="access",
        exp=9999999999,
    )


def _subscription(user_id: UUID) -> Subscription:
    sub = Subscription(
        id=uuid4(),
        status="active",
        plan_type="paid",
        user_id=user_id,
        stripe_subscription_id="sub_123",
        stripe_plan_id="plan_old",
    )
    return sub


@pytest.mark.asyncio
async def test_proration_success_notifies_user(user_id: UUID, actor_token: TokenPayload) -> None:
    """Happy path applies Stripe proration and dispatches invoice email."""
    session = AsyncMock()
    mock_sub_repo = AsyncMock()
    mock_acct_repo = AsyncMock()
    stripe_mock = MagicMock()
    stripe_mock.calculate_and_apply_proration.return_value = 15.0
    notifier = AsyncMock()

    subscription = _subscription(user_id)
    mock_sub_repo.get_active_by_user_id.return_value = subscription
    mock_sub_repo.update_billing_after_proration.return_value = subscription
    mock_acct_repo.get_by_id.return_value = UserAccount(
        id=user_id,
        stripe_customer_id="cus_1",
        email="user@example.com",
    )

    service = StripeProrationService(session, stripe_client=stripe_mock, notifier=notifier)
    service._subs = mock_sub_repo
    service._accounts = mock_acct_repo

    body = StripeProrationRequest(user_id=user_id, new_plan_id="plan_J2eZvKYlo2C0F7")
    with patch.object(
        StripeProrationService,
        "_client",
        return_value=stripe_mock,
    ):
        result = await service.apply_plan_change_proration(body, actor_token)

    assert result.proration_amount == 15.0
    assert result.new_plan_id == "plan_J2eZvKYlo2C0F7"
    mock_sub_repo.update_billing_after_proration.assert_awaited_once()
    notifier.dispatch_billing_email.assert_awaited_once()


@pytest.mark.asyncio
async def test_proration_forbidden_other_user(user_id: UUID) -> None:
    """Non-admin cannot change another user's plan."""
    other = uuid4()
    actor = TokenPayload(sub=str(other), role="coach", token_type="access", exp=9)
    service = StripeProrationService(AsyncMock())
    body = StripeProrationRequest(user_id=user_id, new_plan_id="plan_x")
    with pytest.raises(ForbiddenException):
        await service.apply_plan_change_proration(body, actor)


@pytest.mark.asyncio
async def test_proration_super_admin_any_user(user_id: UUID) -> None:
    """Super admin may change any user's plan."""
    mock_sub_repo = AsyncMock()
    mock_sub_repo.get_active_by_user_id.return_value = None
    service = StripeProrationService(AsyncMock())
    service._subs = mock_sub_repo
    actor = TokenPayload(sub="admin", role="super_admin", token_type="access", exp=9)
    body = StripeProrationRequest(user_id=user_id, new_plan_id="plan_x")
    with pytest.raises(NotFoundException):
        await service.apply_plan_change_proration(body, actor)


@pytest.mark.asyncio
async def test_proration_no_stripe_subscription(user_id: UUID, actor_token: TokenPayload) -> None:
    """Missing stripe_subscription_id yields 400."""
    sub = _subscription(user_id)
    sub.stripe_subscription_id = None
    mock_sub_repo = AsyncMock()
    mock_sub_repo.get_active_by_user_id.return_value = sub
    service = StripeProrationService(AsyncMock())
    service._subs = mock_sub_repo
    body = StripeProrationRequest(user_id=user_id, new_plan_id="plan_x")
    with pytest.raises(BadRequestException):
        await service.apply_plan_change_proration(body, actor_token)


@pytest.mark.asyncio
async def test_proration_stripe_error(user_id: UUID, actor_token: TokenPayload) -> None:
    """Stripe failures map to BadRequestException."""
    mock_sub_repo = AsyncMock()
    mock_sub_repo.get_active_by_user_id.return_value = _subscription(user_id)
    stripe_mock = MagicMock()
    stripe_mock.calculate_and_apply_proration.side_effect = StripeClientError("fail")
    service = StripeProrationService(AsyncMock(), stripe_client=stripe_mock)
    service._subs = mock_sub_repo
    body = StripeProrationRequest(user_id=user_id, new_plan_id="plan_x")
    with patch.object(StripeProrationService, "_client", return_value=stripe_mock):
        with pytest.raises(BadRequestException):
            await service.apply_plan_change_proration(body, actor_token)