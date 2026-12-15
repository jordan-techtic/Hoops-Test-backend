"""Integration tests for SendGrid system endpoints."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.security import create_access_token
from app.dependencies.sendgrid_integration import get_sendgrid_integration_service
from app.models.email_status_update import EmailStatusUpdate


@pytest.fixture
def mock_integration_service():
    """Mocked SendGrid integration service."""
    service = MagicMock()
    service.process_webhook = AsyncMock(
        return_value=EmailStatusUpdate(
            email="user@example.com",
            event="delivered",
            status="delivered",
            source="webhook",
        ),
    )
    service.sync_statuses = AsyncMock(return_value=2)
    return service


@pytest.mark.asyncio
async def test_webhook_success_200(async_client, test_app, mock_integration_service) -> None:
    """POST /api/v1/system/sendgrid/webhook returns 200 on success."""
    test_app.dependency_overrides[get_sendgrid_integration_service] = (
        lambda: mock_integration_service
    )
    response = await async_client.post(
        "/api/v1/system/sendgrid/webhook",
        json={
            "event": "delivered",
            "email": "user@example.com",
            "status": "delivered",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["email"] == "user@example.com"
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_webhook_invalid_payload_422(async_client, test_app) -> None:
    """Invalid webhook payloads return 422 with field errors."""
    response = await async_client.post(
        "/api/v1/system/sendgrid/webhook",
        json={"event": "delivered", "email": "not-an-email", "status": "delivered"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body.get("detail") == "Invalid input"
    assert isinstance(body.get("errors"), list)


@pytest.mark.asyncio
async def test_sync_unauthorized_401(async_client) -> None:
    """POST /api/v1/system/sendgrid/sync without token returns 401."""
    response = await async_client.post("/api/v1/system/sendgrid/sync")
    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_sync_success_200(async_client, test_app, mock_integration_service) -> None:
    """Authenticated sync returns 200 with synced_count."""
    test_app.dependency_overrides[get_sendgrid_integration_service] = (
        lambda: mock_integration_service
    )
    token = create_access_token("scheduler-user")
    response = await async_client.post(
        "/api/v1/system/sendgrid/sync",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["synced_count"] == 2
    test_app.dependency_overrides.clear()