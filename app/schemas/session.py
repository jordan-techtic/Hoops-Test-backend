"""Pydantic schemas for Super Admin session endpoints."""

from pydantic import BaseModel, Field


class SessionRenewRequest(BaseModel):
    """Request body to renew a Super Admin access token."""

    token: str = Field(
        min_length=1,
        description="Valid Super Admin refresh JWT used to mint a new access token",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )


class SessionData(BaseModel):
    """Active session token metadata for the Super Admin client."""

    token: str = Field(description="JWT access token", examples=["eyJhbGciOi..."])
    expires_in: int = Field(
        description="Seconds until the access token expires",
        examples=[1800],
        ge=0,
    )
    description: str | None = Field(
        default=None,
        description="Human-readable session status for UI messaging",
        examples=["Super Admin session is active"],
    )
    status: str = Field(
        default="active",
        description="Session lifecycle status",
        examples=["active"],
    )
    link: str | None = Field(
        default=None,
        description="Optional navigation target after session validation",
        examples=["/super-admin/dashboard"],
    )