"""Health check response schemas."""

from pydantic import BaseModel, Field


class HealthData(BaseModel):
    """Health payload fields."""

    status: str = Field(..., description="Service status", examples=["ok"])
    environment: str = Field(
        ...,
        description="Deployment environment name",
        examples=["development"],
    )


class HealthSuccessResponse(BaseModel):
    """Standard success envelope for health checks."""

    success: bool = Field(default=True, description="Always true for success")
    message: str = Field(..., description="Human-readable summary", examples=["OK"])
    data: HealthData