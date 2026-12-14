"""Integration tests for billing SendGrid dispatch endpoint."""

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.dependencies.billing_notifications import get_billing_email_dispatch_service
from app.main import app
from app.schemas.billing_notification import BillingEmailDispatchData


def test_dispatch_requires_auth(client: TestClient) -> None:
    """Missing JWT returns 401."""
    response = client.post(
        "/api/v1/notification-system/notifications/sendgrid/billing",
        json={"event_type": "invoice", "user_email": "user@example.com"},
    )
    assert response.status_code == 401


def test_dispatch_success_200(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Successful dispatch returns 200 with email_status sent."""
    mock_service = AsyncMock()
    mock_service.dispatch_billing_email.return_value = BillingEmailDispatchData(
        event_type="invoice",
        user_email="user@example.com",
        email_status="sent",
        description="Invoice notification sent",
        status="completed",
        message="Email accepted by SendGrid",
    )
    app.dependency_overrides[get_billing_email_dispatch_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/notification-system/notifications/sendgrid/billing",
                headers=super_admin_headers,
                json={"event_type": "invoice", "user_email": "user@example.com"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["email_status"] == "sent"


def test_dispatch_422_invalid_email(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid email returns 422 with validation detail."""
    response = client.post(
        "/api/v1/notification-system/notifications/sendgrid/billing",
        headers=super_admin_headers,
        json={"event_type": "invoice", "user_email": "not-an-email"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_dispatch_422_invalid_event_type(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid event_type returns 422."""
    response = client.post(
        "/api/v1/notification-system/notifications/sendgrid/billing",
        headers=super_admin_headers,
        json={"event_type": "unknown", "user_email": "user@example.com"},
    )
    assert response.status_code == 422

def test_dispatch_forbidden_for_coach(
    client: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Coach role cannot dispatch billing emails."""
    response = client.post(
        "/api/v1/notification-system/notifications/sendgrid/billing",
        headers=coach_headers,
        json={"event_type": "invoice", "user_email": "user@example.com"},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"
