"""SendGrid webhook processing and scheduled status sync."""

from __future__ import annotations

import asyncio

from loguru import logger

from app.clients.sendgrid_client import SendGridClient
from app.core.config import get_settings
from app.exceptions.http import AppHTTPException, IntegrationNotConfiguredError
from app.models.email_status_update import EmailStatusUpdate
from app.repositories.email_status_repository import EmailStatusRepository
from app.schemas.sendgrid import SendGridWebhookRequest

_MAX_RETRIES = 3
_RETRY_BASE_SECONDS = 0.2


class SendGridIntegrationService:
    """Business logic for SendGrid status webhooks and sync jobs."""

    def __init__(
        self,
        repository: EmailStatusRepository,
        sendgrid_client: SendGridClient | None = None,
    ) -> None:
        """Inject repository and optional SendGrid client adapter."""
        self._repository = repository
        self._sendgrid_client = sendgrid_client or SendGridClient()

    async def _retry_async(self, operation: str, callback):
        """Run an async callable with bounded exponential backoff."""
        last_error: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                return await callback()
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "{} failed on attempt {}/{}: {}",
                    operation,
                    attempt + 1,
                    _MAX_RETRIES,
                    type(exc).__name__,
                )
                if attempt < _MAX_RETRIES - 1:
                    await asyncio.sleep(_RETRY_BASE_SECONDS * (2**attempt))
        assert last_error is not None
        raise last_error

    async def process_webhook(self, payload: SendGridWebhookRequest) -> EmailStatusUpdate:
        """Persist a webhook event with retries."""

        async def _persist() -> EmailStatusUpdate:
            return await self._repository.create_status_update(
                email=str(payload.email),
                event=payload.event.value,
                status=payload.status.value,
                source="webhook",
            )

        try:
            return await self._retry_async("webhook_persist", _persist)
        except Exception as exc:
            logger.error("Webhook processing failed after retries: {}", type(exc).__name__)
            raise AppHTTPException(
                status_code=500,
                message="Unable to process SendGrid webhook.",
                code="WEBHOOK_PROCESSING_FAILED",
                details=None,
            ) from exc

    async def sync_statuses(self) -> int:
        """Sync email statuses from SendGrid for known recipients."""
        if not get_settings().sendgrid_api_key_present():
            raise IntegrationNotConfiguredError(
                "SendGrid",
                details={"missing": ["SENDGRID_API_KEY"]},
            )

        emails = await self._repository.list_distinct_emails(limit=100)
        synced_count = 0

        async def _sync_email(email: str) -> int:
            created = 0

            def _fetch():
                return self._sendgrid_client.fetch_statuses_for_email(email)

            try:
                remote_rows = await asyncio.to_thread(_fetch)
            except Exception as exc:
                logger.error("SendGrid sync fetch failed for {}: {}", email, type(exc).__name__)
                raise

            latest = await self._repository.latest_status_for_email(email)
            for remote in remote_rows:
                if latest and latest.status == remote.status and latest.event == remote.event:
                    continue
                await self._repository.create_status_update(
                    email=remote.email,
                    event=remote.event,
                    status=remote.status,
                    source="sync",
                )
                created += 1
            return created

        try:
            for email in emails:
                synced_count += await self._retry_async(
                    f"sync_{email}",
                    lambda email=email: _sync_email(email),
                )
        except IntegrationNotConfiguredError:
            raise
        except Exception as exc:
            logger.error("SendGrid sync failed after retries: {}", type(exc).__name__)
            raise AppHTTPException(
                status_code=500,
                message="Unable to sync email statuses from SendGrid.",
                code="SENDGRID_SYNC_FAILED",
                details=None,
            ) from exc

        return synced_count