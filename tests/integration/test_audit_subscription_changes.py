"""Integration tests for audit subscription change logging."""

from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.dependencies.audit_system import get_subscription_audit_service
from app.main import app
from app.schemas.audit_log import SubscriptionChangeAuditData


def test_log_subscription_change_requires_auth(client: TestClient) -> None:
    """Missing JWT returns 401."""
    response = client.post(
        "/api/v1/audit-system/subscription-changes",
        json={
            "user_id": str(uuid4()),
            "change_details": "Changed plan from Basic to Premium",
        },
    )
    assert response.status_code == 401


def test_log_subscription_change_201(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Authenticated request creates audit log."""
    log_id = uuid4()
    user_id = uuid4()
    mock_service = AsyncMock()
    mock_service.log_subscription_change.return_value = SubscriptionChangeAuditData(
        log_id=log_id,
        user_id=user_id,
        change_details="Changed plan from Basic to Premium",
        description="Subscription change logged for compliance",
        status="recorded",
        message="ok",
        link="/audit-system/subscription-changes",
        created_at=None,
    )
    app.dependency_overrides[get_subscription_audit_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/audit-system/subscription-changes",
                headers=super_admin_headers,
                json={
                    "user_id": str(user_id),
                    "change_details": "Changed plan from Basic to Premium",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["log_id"] == str(log_id)


def test_log_subscription_change_422(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid payload returns 422 with field errors."""
    response = client.post(
        "/api/v1/audit-system/subscription-changes",
        headers=super_admin_headers,
        json={"user_id": "not-a-uuid", "change_details": ""},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"