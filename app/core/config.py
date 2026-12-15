"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Any

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root (directory containing alembic.ini), regardless of process cwd.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Central settings; secrets use SecretStr and are never logged in repr."""

    model_config = SettingsConfigDict(
        env_file=_PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/hoops",
        validation_alias="DATABASE_URL",
    )
    port: int = Field(default=8000, validation_alias="PORT")
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"],
        validation_alias="CORS_ORIGINS",
    )
    environment: str = Field(default="development", validation_alias="ENVIRONMENT")
    jwt_secret: SecretStr = Field(
        default=SecretStr("change-me-in-production"),
        validation_alias=AliasChoices("JWT_SECRET", "JWT_SECRET_KEY", "SECRET_KEY"),
    )
    jwt_algorithm: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=30,
        validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES",
    )
    refresh_token_expire_days: int = Field(
        default=7,
        validation_alias="REFRESH_TOKEN_EXPIRE_DAYS",
    )
    auth_strategy: str = Field(default="jwt", validation_alias="AUTH_STRATEGY")

    sendgrid_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="SENDGRID_API_KEY",
    )
    sendgrid_from_email: str = Field(default="", validation_alias="SENDGRID_FROM_EMAIL")

    stripe_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="STRIPE_API_KEY",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Parse CORS_ORIGINS from JSON array string or comma-separated list."""
        if value is None or value == "":
            return ["http://localhost:3000"]
        if isinstance(value, list):
            return [str(item) for item in value]
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                return [str(item) for item in parsed]
            return [part.strip() for part in stripped.split(",") if part.strip()]
        return list(value)

    def sendgrid_api_key_present(self) -> bool:
        """Return True when SendGrid API key is set (sync and send operations)."""
        key = self.sendgrid_api_key
        return bool(key and key.get_secret_value().strip())

    def sendgrid_configured(self) -> bool:
        """Return True when SendGrid API key and sender are present."""
        return self.sendgrid_api_key_present() and bool(self.sendgrid_from_email.strip())

    def stripe_configured(self) -> bool:
        """Return True when Stripe API key is present."""
        key = self.stripe_api_key
        return bool(key and key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()