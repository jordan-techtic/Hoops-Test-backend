"""Integration tests for billing-management Stripe proration."""

from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.dependencies.billing_management import get_stripe_proration_service
from app.main import app
from app.schemas.billing_proration import StripeProrationData
from app.core.security import create_access_token


def test_proration_requires_auth(client: TestClient) -> None:
    """Missing JWT returns 401."""
    response = client.post(
        "/api/v1/billing-management/stripe/proration",
        json={"user_id": str(uuid4()), "new_plan_id": "plan_J2eZvKYlo2C0F7"},
    )
    assert response.status_code == 401


def test_proration_200(client: TestClient) -> None:
    """Authenticated request returns proration amount."""
    user_id = uuid4()
    token = create_access_token(subject=str(user_id), role="coach")
    headers = {"Authorization": f"Bearer {token}"}
    mock_service = AsyncMock()
    mock_service.apply_plan_change_proration.return_value = StripeProrationData(
        user_id=user_id,
        new_plan_id="plan_J2eZvKYlo2C0F7",
        proration_amount=15.0,
        description="Plan changed with proration applied",
        status="updated",
        message="Proration amount: 15.0",
        link="/billing-management/account",
    )
    app.dependency_overrides[get_stripe_proration_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/billing-management/stripe/proration",
                headers=headers,
                json={
                    "user_id": str(user_id),
                    "new_plan_id": "plan_J2eZvKYlo2C0F7",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["proration_amount"] == 15.0


def test_proration_422(client: TestClient) -> None:
    """Invalid payload returns validation errors."""
    user_id = uuid4()
    token = create_access_token(subject=str(user_id), role="coach")
    response = client.post(
        "/api/v1/billing-management/stripe/proration",
        headers={"Authorization": f"Bearer {token}"},
        json={"user_id": "bad-uuid", "new_plan_id": ""},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"