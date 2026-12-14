"""Shared SendGrid email dispatch for Coach and Organisation admin modules."""

from __future__ import annotations

import html
import re

from loguru import logger

from app.clients.sendgrid_client import SendGridClient, SendGridClientError

_EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class EmailService:
    """
    High-level email API for billing notifications and module alerts.

    Wraps :class:`SendGridClient` with validation, HTML composition, and
    boolean / per-recipient error results suitable for Coach and Organisation
    admin workflows.
    """

    def __init__(self, client: SendGridClient | None = None) -> None:
        """
        Initialize the service.

        Args:
            client: Optional SendGrid adapter (for tests). Defaults to a new
                :class:`SendGridClient` using application settings.
        """
        self._client = client or SendGridClient()

    @staticmethod
    def _normalize_recipient(address: str) -> str:
        """Validate and normalize a single recipient email."""
        cleaned = address.strip()
        if not cleaned or not _EMAIL_PATTERN.match(cleaned):
            raise ValueError("Invalid recipient email address")
        return cleaned

    @staticmethod
    def _body_to_html(body: str) -> str:
        """Convert plain-text body to a minimal safe HTML fragment."""
        escaped = html.escape(body)
        return f"<html><body><p>{escaped.replace(chr(10), '<br/>')}</p></body></html>"

    def send_email(self, to: str, subject: str, body: str) -> bool:
        """
        Send one transactional email.

        Args:
            to: Recipient address.
            subject: Email subject line.
            body: Plain-text message body (converted to HTML for SendGrid).

        Returns:
            True when SendGrid accepts the message; False on validation or API errors.
        """
        try:
            recipient = self._normalize_recipient(to)
        except ValueError:
            logger.warning("Email send skipped: invalid recipient")
            return False

        subject_clean = subject.strip()
        if not subject_clean:
            logger.warning("Email send skipped: empty subject for recipient={to}", to=recipient)
            return False

        if not self._client.is_configured:
            logger.warning("Email send skipped: SendGrid is not configured")
            return False

        try:
            self._client.send_plain_email(
                to_emails=[recipient],
                subject=subject_clean,
                html_content=self._body_to_html(body),
            )
            return True
        except SendGridClientError as exc:
            logger.warning(
                "Email send failed for recipient={to}: {reason}",
                to=recipient,
                reason=str(exc),
            )
            return False

    def send_bulk_emails(self, recipients: list[str], subject: str, body: str) -> list[str]:
        """
        Send the same message to multiple recipients.

        Each address is dispatched independently so partial success is possible.

        Args:
            recipients: Target email addresses.
            subject: Shared subject line.
            body: Shared plain-text body.

        Returns:
            List of recipient addresses that failed to send (empty when all succeed).
        """
        failed: list[str] = []
        seen: set[str] = set()
        for raw in recipients:
            if raw is None:
                continue
            stripped = str(raw).strip()
            if not stripped:
                continue
            key = stripped.lower()
            if key in seen:
                continue
            seen.add(key)
            if not self.send_email(stripped, subject, body):
                failed.append(stripped)
        return failed