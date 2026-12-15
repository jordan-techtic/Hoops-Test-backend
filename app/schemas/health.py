"""Health check response schemas."""

import uuid

from pydantic import BaseModel, Field

SERVICE_NAME = "Hoops Test Backend"
_SERVICE_ID = str(uuid.uuid5(uuid.NAMESPACE_DNS, SERVICE_NAME))


class HealthData(BaseModel):
    """Health payload fields (includes stable service identity for admin UI smoke checks)."""

    status: str = Field(..., description="Service status", examples=["ok"])
    environment: str = Field(
        ...,
        description="Deployment environment name",
        examples=["development"],
    )
    id: str = Field(
        ...,
        description="Stable service identifier for clients and monitors",
        examples=[_SERVICE_ID],
    )
    name: str = Field(..., description="Service display name", examples=[SERVICE_NAME])
    email: str = Field(
        default="",
        description="Optional platform support contact email",
        examples=[""],
    )
    address: str = Field(
        default="",
        description="Optional platform contact address",
        examples=[""],
    )
    phone_number: str = Field(
        default="",
        description="Optional platform contact phone",
        examples=[""],
    )
    phone: str = Field(
        default="",
        description="Alias of phone_number for frontend compatibility",
        examples=[""],
    )


def build_health_data(*, environment: str) -> HealthData:
    """Build a consistent health payload for root and versioned probes."""
    return HealthData(
        status="ok",
        environment=environment,
        id=_SERVICE_ID,
        name=SERVICE_NAME,
        email="",
        address="",
        phone_number="",
        phone="",
    )


class HealthSuccessResponse(BaseModel):
    """Standard success envelope for health checks."""

    success: bool = Field(default=True, description="Always true for success")
    message: str = Field(..., description="Human-readable summary", examples=["OK"])
    data: HealthData