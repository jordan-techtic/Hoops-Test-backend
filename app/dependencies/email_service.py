"""Dependency injection helpers for email services."""

from functools import lru_cache

from app.services.email_service import SendGridEmailService


@lru_cache
def get_sendgrid_email_service() -> SendGridEmailService:
    """Return a shared SendGridEmailService instance for route handlers."""
    return SendGridEmailService()