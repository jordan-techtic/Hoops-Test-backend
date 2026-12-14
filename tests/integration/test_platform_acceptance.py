"""Cross-cutting API acceptance tests with mocked third parties."""

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.dependencies.audit_system import get_subscription_audit_service
from app.dependencies.billing_notifications import get_billing_email_dispatch_service
from app.dependencies.payment_processing import get_stripe_payment_failure_service
from app.main import app
from app.schemas.audit_log import SubscriptionChangeAuditData
from app.schemas.billing_notification import BillingEmailDispatchData
from app.schemas.payment_failure import StripePaymentFailureData


def test_jaw9979_health_and_openapi(client_with_db: TestClient, client: TestClient) -> None:
    """Health endpoint and OpenAPI documentation are exposed."""
    health = client_with_db.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    assert "/api/v1/health" in spec.json()["paths"]


def test_jaw9979_validation_error_envelope(
    client: TestClient,
    regular_user_headers: dict,
) -> None:
    """Validation failures return standard detail envelope."""
    response = client.post(
        "/api/v1/audit-system/subscription-changes",
        headers=regular_user_headers,
        json={"user_id": "not-a-uuid", "change_details": ""},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_jaw10001_session_get_and_renew(
    client: TestClient,
    admin_headers: dict,
    refresh_token_for_admin: str,
) -> None:
    """Session check and renew endpoints return 200."""
    assert client.get("/api/v1/super-admin/session", headers=admin_headers).status_code == 200
    renew = client.post(
        "/api/v1/super-admin/session/renew",
        json={"token": refresh_token_for_admin},
    )
    assert renew.status_code == 200
    assert renew.json()["data"]["token"]


def test_jaw10001_session_renew_422(client: TestClient) -> None:
    """Renew without refresh token body returns 422."""
    assert client.post("/api/v1/super-admin/session/renew", json={}).status_code == 422


def test_jaw10008_audit_subscription_change_201(
    client: TestClient,
    regular_user_headers: dict,
) -> None:
    """Audit-system subscription change logging returns 201."""
    from uuid import uuid4

    log_id = uuid4()
    user_id = uuid4()
    mock_service = AsyncMock()
    mock_service.log_subscription_change.return_value = SubscriptionChangeAuditData(
        log_id=log_id,
        user_id=user_id,
        change_details="Changed plan",
    )
    app.dependency_overrides[get_subscription_audit_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/audit-system/subscription-changes",
                headers=regular_user_headers,
                json={"user_id": str(user_id), "change_details": "Changed plan from Basic to Premium"},
            )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 201
    assert response.json()["data"]["log_id"] == str(log_id)


def test_jaw10005_stripe_failure_webhook_mocked(client: TestClient) -> None:
    """Payment failure webhook returns 200 when service verifies signature."""
    mock_service = AsyncMock()
    mock_service.process_webhook_notification.return_value = StripePaymentFailureData(
        event_id="evt_1",
        customer_id="cus_1",
        status="success",
        description="ok",
        message="ok",
        link="/billing",
    )
    app.dependency_overrides[get_stripe_payment_failure_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/payment-processing/stripe/failure",
                content=b"{}",
                headers={"Stripe-Signature": "t=0,v1=test"},
            )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "success"


def test_jaw10007_billing_dispatch_mocked(
    client: TestClient,
    regular_user_headers: dict,
) -> None:
    """Billing SendGrid dispatch mocked; no external HTTP."""
    mock_service = AsyncMock()
    mock_service.dispatch_billing_email.return_value = BillingEmailDispatchData(
        event_type="invoice",
        user_email="user@example.com",
        email_status="sent",
        description="sent",
        status="completed",
        message="ok",
    )
    app.dependency_overrides[get_billing_email_dispatch_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/notification-system/notifications/sendgrid/billing",
                headers=regular_user_headers,
                json={"event_type": "invoice", "user_email": "user@example.com"},
            )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["data"]["email_status"] == "sent"


def test_jaw9979_expired_token_401(client: TestClient, expired_token_headers: dict) -> None:
    """Expired JWT is rejected with 401 on protected route."""
    response = client.get("/api/v1/super-admin/session", headers=expired_token_headers)
    assert response.status_code == 401
