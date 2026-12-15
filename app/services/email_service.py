"""Shared email sending service."""

from __future__ import annotations

import re

from loguru import logger

from app.clients.sendgrid_client import SendGridClient
from app.exceptions.http import IntegrationNotConfiguredError

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SendGridEmailService:
    """Application-facing email API backed by SendGrid."""

    def __init__(self, client: SendGridClient | None = None) -> None:
        """Inject SendGrid client adapter (default constructs from settings)."""
        self._client = client or SendGridClient()

    @staticmethod
    def _is_valid_recipient(email: str) -> bool:
        """Return whether the recipient looks like a valid email address."""
        return bool(_EMAIL_PATTERN.match(email.strip()))

    def send_email(self, to: str, subject: str, body: str) -> bool:
        """
        Send an email via SendGrid.

        Args:
            to: Recipient email address.
            subject: Message subject line.
            body: Plain-text message body.

        Returns:
            True when SendGrid accepts the message (2xx). False on API failures
            or invalid input.

        Raises:
            IntegrationNotConfiguredError: When SendGrid env configuration is missing.
        """
        recipient = to.strip()
        subject_line = subject.strip()
        text_body = body.strip()

        if not recipient or not subject_line or not text_body:
            logger.warning("Email send rejected: to, subject, and body are required")
            return False
        if not self._is_valid_recipient(recipient):
            logger.warning("Email send rejected: invalid recipient format")
            return False

        try:
            result = self._client.send_plain_text(
                to=recipient,
                subject=subject_line,
                body=text_body,
            )
            return result.ok
        except IntegrationNotConfiguredError:
            raise
        except Exception as exc:
            logger.error("Unexpected email send failure: {}", type(exc).__name__)
            return False