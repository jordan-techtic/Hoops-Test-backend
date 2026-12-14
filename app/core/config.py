"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings for the API process."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: int = Field(default=8000, description="Uvicorn listen port")
    environment: str = Field(default="development", description="Runtime environment name")
    log_level: str = Field(default="INFO", description="Loguru log level")

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/hoops_test",
        description="Async SQLAlchemy database URL",
    )

    cors_origins: str = Field(
        default="http://localhost:3000",
        description="Comma-separated allowed CORS origins",
    )
    health_status_image_url: str = Field(
        default="/assets/super-admin/court-lines-basket-diagram.png",
        description="Diagram image URL returned by GET /health for mobile bootstrap",
    )

    jwt_secret: str = Field(
        default="dev-insecure-jwt-secret-change-in-production",
        min_length=16,
        description="Secret key for signing JWTs",
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    access_token_expire_minutes: int = Field(
        default=30,
        ge=1,
        description="Access token lifetime in minutes",
    )
    refresh_token_expire_days: int = Field(
        default=7,
        ge=1,
        description="Refresh token lifetime in days",
    )

    rate_limit_default: str = Field(
        default="100/minute",
        description="Default slowapi rate limit rule",
    )

    user_activity_logging_enabled: bool = Field(
        default=True,
        description="Enable buffering and scheduled persistence of user activity logs",
    )
    user_activity_flush_interval_seconds: int = Field(
        default=60,
        ge=10,
        le=3600,
        description="Interval for background job that flushes activity logs to PostgreSQL",
    )

    coach_session_sync_url: str | None = Field(
        default=None,
        description=(
            "Base URL for Coach offline session sync "
            "(PUT {base_url}/{session_id} with JSON body)"
        ),
    )
    coach_session_sync_timeout_seconds: float = Field(
        default=10.0,
        ge=1.0,
        le=120.0,
        description="HTTP timeout for Coach session sync requests",
    )

    logging_enabled: bool = Field(
        default=True,
        description="Enable forwarding logs to LOGGING_ENDPOINT when configured",
    )
    logging_endpoint: str | None = Field(
        default=None,
        description="HTTP intake URL for centralized log aggregation",
    )
    logging_query_endpoint: str | None = Field(
        default=None,
        description="Optional HTTP URL to query recent aggregated logs for verification",
    )
    logging_api_key: str | None = Field(
        default=None,
        description="Bearer/API key for log aggregation (store via secrets manager in prod)",
    )
    logging_service_name: str = Field(
        default="hoops-api",
        description="Service name included on all shipped log records",
    )
    logging_batch_size: int = Field(
        default=25,
        ge=1,
        le=500,
        description="Max buffered records before an automatic flush to the aggregator",
    )
    logging_http_timeout_seconds: float = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
        description="HTTP timeout when posting or querying centralized logs",
    )

    secrets_backend: str = Field(
        default="env",
        description="Secrets store backend: env, vault, or aws",
    )
    secrets_service_identity: str = Field(
        default="hoops-api",
        description="Runtime service identity used for secrets access policy checks",
    )
    secrets_hydrate_on_startup: bool = Field(
        default=True,
        description="Load managed secrets into Settings during application startup",
    )
    secrets_http_timeout_seconds: float = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
        description="HTTP timeout for Vault secrets API calls",
    )
    vault_addr: str | None = Field(
        default=None,
        description="HashiCorp Vault base URL",
    )
    vault_token: str | None = Field(
        default=None,
        description="Vault token with read access to application secrets",
    )
    vault_mount_path: str = Field(
        default="secret",
        description="Vault KV v2 mount path",
    )
    aws_secrets_region: str | None = Field(
        default=None,
        description="AWS region for Secrets Manager",
    )
    aws_secrets_id_prefix: str = Field(
        default="hoops/",
        description="AWS Secrets Manager name/ARN prefix",
    )

    stripe_api_key: str | None = Field(
        default=None,
        description="Stripe API key (hydrated from secrets manager in production)",
    )
    stripe_webhook_secret: str | None = Field(
        default=None,
        description="Stripe webhook signing secret (hydrated from secrets manager)",
    )
    sendgrid_api_key: str | None = Field(
        default=None,
        description="SendGrid API key (hydrated from secrets manager in production)",
    )
    sendgrid_from_email: str | None = Field(
        default=None,
        description="Verified SendGrid sender address for transactional mail",
    )
    sendgrid_drill_update_template_id: str | None = Field(
        default=None,
        description="SendGrid dynamic template id for super-admin drill update notifications",
    )
    sendgrid_drill_notification_to: str | None = Field(
        default=None,
        description="Comma-separated recipients for drill create/update notifications",
    )
    diagram_op1_half_court_image_url: str | None = Field(
        default=None,
        description="Static half-court diagram image URL for Super Admin Diagram op-1",
    )
    sendgrid_billing_invoice_template_id: str | None = Field(
        default=None,
        description="SendGrid template id for billing invoice emails",
    )
    sendgrid_billing_receipt_template_id: str | None = Field(
        default=None,
        description="SendGrid template id for payment receipt emails",
    )
    sendgrid_billing_dunning_template_id: str | None = Field(
        default=None,
        description="SendGrid template id for billing dunning emails",
    )

    payment_dunning_grace_period_days: int = Field(
        default=7,
        ge=1,
        le=90,
        description="Grace period days before suspending account after payment failure",
    )

    subscription_trial_period_days: int = Field(
        default=30,
        ge=1,
        le=365,
        description="Trial length in days before auto-expiration when not converted to paid",
    )
    subscription_trial_expire_job_enabled: bool = Field(
        default=True,
        description="Enable daily background job to expire trial subscriptions",
    )
    subscription_trial_expire_interval_seconds: int = Field(
        default=86400,
        ge=3600,
        le=604800,
        description="Interval between trial expiration job runs (default 24 hours)",
    )
    supabase_api_key: str | None = Field(
        default=None,
        description="Supabase API key (hydrated from secrets manager in production)",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse CORS origins from a comma-separated string."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()