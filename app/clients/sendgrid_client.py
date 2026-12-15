"""SendGrid HTTP API adapter."""

from __future__ import annotations

import json
from dataclasses import dataclass

from loguru import logger
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Content, Email, Mail, To

from app.core.config import Settings, get_settings
from app.exceptions.http import IntegrationNotConfiguredError


@dataclass
class SendGridRemoteStatus:
    """Normalized status row returned from SendGrid APIs."""

    email: str
    event: str
    status: str


@dataclass
class SendGridSendResult:
    """Result of a SendGrid send attempt."""

    ok: bool
    status_code: int | None = None


class SendGridClient:
    """Encapsulates SendGrid SDK usage and configuration checks."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Initialize with settings; API key is read from environment only."""
        self._settings = settings or get_settings()

    def _require_configured(self) -> str:
        """Return API key secret or raise when SendGrid is not configured."""
        if not self._settings.sendgrid_configured():
            raise IntegrationNotConfiguredError(
                "SendGrid",
                details={"missing": self._missing_sendgrid_fields(self._settings)},
            )
        assert self._settings.sendgrid_api_key is not None
        return self._settings.sendgrid_api_key.get_secret_value()

    @staticmethod
    def _missing_sendgrid_fields(settings: Settings) -> list[str]:
        """List unset SendGrid-related settings fields."""
        missing: list[str] = []
        if not settings.sendgrid_api_key or not settings.sendgrid_api_key.get_secret_value().strip():
            missing.append("SENDGRID_API_KEY")
        if not settings.sendgrid_from_email.strip():
            missing.append("SENDGRID_FROM_EMAIL")
        return missing

    def send_plain_text(self, to: str, subject: str, body: str) -> SendGridSendResult:
        """Send a plain-text email via SendGrid."""
        api_key = self._require_configured()
        from_email = self._settings.sendgrid_from_email.strip()
        message = Mail(
            from_email=Email(from_email),
            to_emails=To(to),
            subject=subject,
            plain_text_content=Content("text/plain", body),
        )
        try:
            client = SendGridAPIClient(api_key)
            response = client.send(message)
            status = int(response.status_code)
            ok = 200 <= status < 300
            if not ok:
                logger.warning("SendGrid send failed with status {}", status)
            return SendGridSendResult(ok=ok, status_code=status)
        except Exception as exc:
            logger.error("SendGrid send error: {}", type(exc).__name__)
            return SendGridSendResult(ok=False, status_code=None)

    def _require_api_key_for_sync(self) -> str:
        """Return API key for read/sync operations (sender not required)."""
        if not self._settings.sendgrid_api_key_present():
            raise IntegrationNotConfiguredError(
                "SendGrid",
                details={"missing": ["SENDGRID_API_KEY"]},
            )
        assert self._settings.sendgrid_api_key is not None
        return self._settings.sendgrid_api_key.get_secret_value()

    def fetch_statuses_for_email(self, email: str, *, limit: int = 10) -> list[SendGridRemoteStatus]:
        """
        Query SendGrid Messages API for recent statuses for a recipient.

        Raises IntegrationNotConfiguredError when API key is missing.
        Returns an empty list when SendGrid returns no messages.
        """
        api_key = self._require_api_key_for_sync()
        client = SendGridAPIClient(api_key)
        query = f'to_email="{email.lower()}"'
        try:
            response = client.client.messages.get(query_params={"query": query, "limit": limit})
            if int(response.status_code) >= 400:
                logger.warning("SendGrid messages API returned {}", response.status_code)
                return []
            body = response.body
            if not body:
                return []
            payload = json.loads(body.decode("utf-8"))
        except Exception as exc:
            logger.error("SendGrid messages API error: {}", type(exc).__name__)
            raise

        messages = payload.get("messages", [])
        results: list[SendGridRemoteStatus] = []
        for message in messages:
            status_value = str(message.get("status", "processed")).lower()
            results.append(
                SendGridRemoteStatus(
                    email=email.lower(),
                    event=status_value,
                    status=status_value,
                ),
            )
        return results