"""Canonical secret identifiers managed by the secrets infrastructure."""

from enum import StrEnum


class ManagedSecretName(StrEnum):
    """Secret keys stored in the configured secrets manager."""

    DATABASE_URL = "DATABASE_URL"
    JWT_SECRET = "JWT_SECRET"
    STRIPE_API_KEY = "STRIPE_API_KEY"
    STRIPE_WEBHOOK_SECRET = "STRIPE_WEBHOOK_SECRET"
    SENDGRID_API_KEY = "SENDGRID_API_KEY"
    SUPABASE_API_KEY = "SUPABASE_API_KEY"
    LOGGING_API_KEY = "LOGGING_API_KEY"


ALL_MANAGED_SECRETS: frozenset[str] = frozenset(ManagedSecretName)