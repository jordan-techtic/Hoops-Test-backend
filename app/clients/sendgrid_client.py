"""SendGrid API client encapsulating SDK calls."""

from __future__ import annotations

from typing import Any

from loguru import logger
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from app.core.config import settings


class SendGridClientError(RuntimeError):
    """Raised when SendGrid operations fail."""


class SendGridClient:
    """Adapter around the SendGrid Python SDK for transactional email."""

    def __init__(
        self,
        api_key: str | None = None,
        from_email: str | None = None,
    ) -> None:
        """
        Initialize the SendGrid client.

        Args:
            api_key: Override API key; defaults to application settings.
            from_email: Override sender address; defaults to application settings.
        """
        self._api_key = api_key or settings.sendgrid_api_key
        self._from_email = from_email or settings.sendgrid_from_email

    @property
    def is_configured(self) -> bool:
        """Return True when API key and sender are available."""
        return bool(self._api_key and self._from_email)

    def send_template_email(
        self,
        to_emails: list[str],
        template_id: str,
        dynamic_template_data: dict[str, Any],
    ) -> None:
        """
        Send email using a SendGrid dynamic template.

        Args:
            to_emails: Recipient addresses.
            template_id: SendGrid template id.
            dynamic_template_data: Template substitution payload.

        Raises:
            SendGridClientError: When SendGrid rejects the request.
        """
        if not self.is_configured:
            raise SendGridClientError("SendGrid is not fully configured")
        if not to_emails:
            raise SendGridClientError("At least one recipient is required")

        message = Mail(
            from_email=self._from_email,
            to_emails=to_emails,
        )
        message.template_id = template_id
        message.dynamic_template_data = dynamic_template_data

        try:
            client = SendGridAPIClient(self._api_key)
            response = client.send(message)
            if response.status_code >= 400:
                raise SendGridClientError(f"SendGrid returned status {response.status_code}")
        except SendGridClientError:
            raise
        except Exception as exc:
            logger.exception("SendGrid send failed")
            raise SendGridClientError("SendGrid send failed") from exc

    def send_plain_email(
        self,
        to_emails: list[str],
        subject: str,
        html_content: str,
    ) -> None:
        """
        Send a simple HTML email without a dynamic template.

        Args:
            to_emails: Recipient addresses.
            subject: Email subject line.
            html_content: HTML body.

        Raises:
            SendGridClientError: When SendGrid rejects the request.
        """
        if not self.is_configured:
            raise SendGridClientError("SendGrid is not fully configured")
        if not to_emails:
            raise SendGridClientError("At least one recipient is required")

        message = Mail(
            from_email=self._from_email,
            to_emails=to_emails,
            subject=subject,
            html_content=html_content,
        )
        try:
            client = SendGridAPIClient(self._api_key)
            response = client.send(message)
            if response.status_code >= 400:
                raise SendGridClientError(f"SendGrid returned status {response.status_code}")
        except SendGridClientError:
            raise
        except Exception as exc:
            logger.exception("SendGrid send failed")
            raise SendGridClientError("SendGrid send failed") from exc