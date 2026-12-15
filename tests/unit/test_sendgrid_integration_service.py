"""Unit tests for SendGrid integration service."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.clients.sendgrid_client import SendGridRemoteStatus
from app.exceptions.http import AppHTTPException, IntegrationNotConfiguredError
from app.models.email_status_update import EmailStatusUpdate
from app.schemas.sendgrid import (
    SendGridEventType,
    SendGridStatusType,
    SendGridWebhookRequest,
)
from app.services.sendgrid_integration_service import SendGridIntegrationService


@pytest.mark.asyncio
async def test_process_webhook_persists_row() -> None:
    """Webhook processing stores a status row via the repository."""
    repo = MagicMock()
    row = EmailStatusUpdate(
        email="user@example.com",
        event="delivered",
        status="delivered",
        source="webhook",
    )
    repo.create_status_update = AsyncMock(return_value=row)
    service = SendGridIntegrationService(repository=repo)
    payload = SendGridWebhookRequest(
        event=SendGridEventType.DELIVERED,
        email="user@example.com",
        status=SendGridStatusType.DELIVERED,
    )
    result = await service.process_webhook(payload)
    assert result.email == "user@example.com"
    repo.create_status_update.assert_awaited_once()


@pytest.mark.asyncio
async def test_process_webhook_retries_then_raises(settings_from_env, monkeypatch) -> None:
    """Webhook persistence failures surface as 500 after retries."""
    import asyncio

    monkeypatch.setenv("JWT_SECRET", "x")
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    repo = MagicMock()
    repo.create_status_update = AsyncMock(side_effect=RuntimeError("db down"))
    service = SendGridIntegrationService(repository=repo)
    payload = SendGridWebhookRequest(
        event=SendGridEventType.DELIVERED,
        email="user@example.com",
        status=SendGridStatusType.DELIVERED,
    )
    with pytest.raises(AppHTTPException) as exc_info:
        await service.process_webhook(payload)
    assert exc_info.value.code == "WEBHOOK_PROCESSING_FAILED"
    assert repo.create_status_update.await_count == 3


@pytest.mark.asyncio
async def test_sync_requires_sendgrid_api_key(settings_from_env, monkeypatch) -> None:
    """Sync fails closed when SendGrid API key is missing."""
    monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
    repo = MagicMock()
    repo.list_distinct_emails = AsyncMock(return_value=[])
    service = SendGridIntegrationService(repository=repo)
    with pytest.raises(IntegrationNotConfiguredError):
        await service.sync_statuses()


@pytest.mark.asyncio
async def test_sync_creates_new_rows(settings_from_env, monkeypatch) -> None:
    """Sync inserts rows when SendGrid reports new statuses."""
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.test")
    repo = MagicMock()
    repo.list_distinct_emails = AsyncMock(return_value=["user@example.com"])
    repo.latest_status_for_email = AsyncMock(return_value=None)
    repo.create_status_update = AsyncMock(
        return_value=EmailStatusUpdate(
            email="user@example.com",
            event="delivered",
            status="delivered",
            source="sync",
        ),
    )
    client = MagicMock()
    client.fetch_statuses_for_email = MagicMock(
        return_value=[
            SendGridRemoteStatus(
                email="user@example.com",
                event="delivered",
                status="delivered",
            ),
        ],
    )
    service = SendGridIntegrationService(repository=repo, sendgrid_client=client)
    count = await service.sync_statuses()
    assert count == 1