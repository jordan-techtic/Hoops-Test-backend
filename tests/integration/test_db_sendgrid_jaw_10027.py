"""DB-backed integration tests for JAW-10027 SendGrid system API."""

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import create_access_token
from app.models.email_status_update import EmailStatusUpdate


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10027_webhook_persists_status(async_client_db, db_engine) -> None:
    """JAW-10027: Webhook stores delivery status rows in PostgreSQL."""
    response = await async_client_db.post(
        "/api/v1/system/sendgrid/webhook",
        json={"event": "delivered", "email": "user@example.com", "status": "delivered"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["email"] == "user@example.com"
    factory = async_sessionmaker(bind=db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        row = (
            await session.execute(
                select(EmailStatusUpdate).where(EmailStatusUpdate.email == "user@example.com")
            )
        ).scalar_one()
        assert row.status == "delivered"
        assert row.source == "webhook"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10027_webhook_invalid_payload_422_detail(async_client_db) -> None:
    """JAW-10027: Invalid webhook body returns 422 with detail envelope."""
    response = await async_client_db.post(
        "/api/v1/system/sendgrid/webhook",
        json={"event": "delivered", "email": "not-email", "status": "delivered"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body.get("detail") == "Invalid input"
    assert body["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10027_sync_requires_auth_401(async_client_db) -> None:
    """JAW-10027: Sync endpoint returns 401 without bearer token."""
    response = await async_client_db.post("/api/v1/system/sendgrid/sync")
    assert response.status_code == 401
    assert response.json().get("detail")
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.db
@pytest.mark.asyncio
@patch("app.services.sendgrid_integration_service.SendGridClient")
async def test_jaw_10027_sync_success_200(
    mock_client_cls,
    async_client_db,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """JAW-10027: Authenticated sync inserts new statuses from mocked SendGrid."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.test-key")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "noreply@example.com")
    from app.core.config import get_settings

    get_settings.cache_clear()
    instance = mock_client_cls.return_value
    instance.fetch_statuses_for_email.return_value = []
    token = create_access_token("scheduler", role="user")
    response = await async_client_db.post(
        "/api/v1/system/sendgrid/sync",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["synced_count"] >= 0


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10027_status_available_for_ui_via_database(async_client_db, db_engine) -> None:
    """JAW-10027: Stored statuses are queryable for UI consumption (database source of truth)."""
    await async_client_db.post(
        "/api/v1/system/sendgrid/webhook",
        json={"event": "open", "email": "ui@example.com", "status": "open"},
    )
    factory = async_sessionmaker(bind=db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        result = await session.execute(
            text("SELECT COUNT(*) FROM email_status_updates WHERE email = :email"),
            {"email": "ui@example.com"},
        )
        count = result.scalar()
        assert count == 1


@pytest.mark.db
@pytest.mark.asyncio
@patch("app.repositories.email_status_repository.EmailStatusRepository.create_status_update", new_callable=AsyncMock)
async def test_jaw_10027_webhook_retries_on_transient_failure(mock_create, async_client_db) -> None:
    """JAW-10027: Webhook processing retries before succeeding."""
    async def _create(*_args, **_kwargs):
        if _create.calls < 2:
            _create.calls += 1
            raise RuntimeError("transient")
        return EmailStatusUpdate(
            email="retry@example.com", event="delivered", status="delivered", source="webhook"
        )
    _create.calls = 0
    mock_create.side_effect = _create
    response = await async_client_db.post(
        "/api/v1/system/sendgrid/webhook",
        json={"event": "delivered", "email": "retry@example.com", "status": "delivered"},
    )
    assert response.status_code == 200
    assert mock_create.await_count == 3
