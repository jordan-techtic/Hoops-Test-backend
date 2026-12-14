"""Integration tests for Stripe payment failure endpoint."""

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.dependencies.payment_processing import get_stripe_payment_failure_service
from app.exceptions.http import NotFoundException
from app.main import app
from app.schemas.payment_failure import StripePaymentFailureData


def test_stripe_failure_requires_signature(client: TestClient) -> None:
    """Webhook endpoint rejects requests without Stripe-Signature."""
    response = client.post(
        "/api/v1/payment-processing/stripe/failure",
        content=b"{}",
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "BAD_REQUEST"


def test_stripe_failure_200_with_signature(client: TestClient) -> None:
    """Verified webhook returns success envelope."""
    mock_service = AsyncMock()
    mock_service.process_webhook_notification.return_value = StripePaymentFailureData(
        event_id="evt_123",
        customer_id="cus_abc",
        status="success",
        description="Dunning started",
        message="ok",
        link="/billing/account",
    )
    app.dependency_overrides[get_stripe_payment_failure_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/payment-processing/stripe/failure",
                content=b'{"id":"evt_123"}',
                headers={"Stripe-Signature": "t=1,v1=test"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "success"
    mock_service.process_webhook_notification.assert_awaited_once()


def test_stripe_failure_404(client: TestClient) -> None:
    """Unknown customer returns 404."""
    mock_service = AsyncMock()
    mock_service.process_webhook_notification.side_effect = NotFoundException(
        "User account not found for Stripe customer",
    )
    app.dependency_overrides[get_stripe_payment_failure_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/payment-processing/stripe/failure",
                content=b'{"id":"evt_123"}',
                headers={"Stripe-Signature": "t=1,v1=test"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
