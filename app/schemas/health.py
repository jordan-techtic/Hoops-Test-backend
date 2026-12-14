"""Health check API schemas."""

from pydantic import BaseModel, Field

_HEALTH_PROBE_ID = "00000000-0000-4000-8000-000000000001"
_DEFAULT_HEALTH_IMAGE = "/assets/super-admin/court-lines-basket-diagram.png"


class HealthResponse(BaseModel):
    """Response payload for the health check endpoint."""

    id: str = Field(
        default=_HEALTH_PROBE_ID,
        description="Stable identifier for the health probe resource (mobile shell bootstrap)",
        examples=[_HEALTH_PROBE_ID],
    )
    status: str = Field(
        description="Overall API health status",
        examples=["ok"],
    )
    database: str = Field(
        description="Database connectivity status",
        examples=["connected"],
    )
    message: str = Field(
        description="Human-readable health summary",
        examples=["API is operational"],
    )
    description: str | None = Field(
        default="API and database connectivity status for Super Admin mobile clients",
        description="Longer summary for loading states",
    )
    error: str | None = Field(
        default=None,
        description="Error detail when the API or database is unhealthy",
    )
    link: str | None = Field(
        default="/api/v1/health",
        description="Self link for health polling",
    )
    image: str | None = Field(
        default=_DEFAULT_HEALTH_IMAGE,
        description="Court diagram preview used by mobile splash and status screens",
        examples=[_DEFAULT_HEALTH_IMAGE],
    )