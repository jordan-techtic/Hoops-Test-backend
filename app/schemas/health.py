"""Health check API schemas."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response payload for the health check endpoint."""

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