"""Coach API schemas."""

from enum import Enum
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class CoachStatus(str, Enum):
    """Allowed coach access statuses."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    REMOVED = "removed"


class CoachSortField(str, Enum):
    """Allow-listed coach list sort fields."""

    NAME = "name"
    EMAIL = "email"
    ORGANISATION = "organisation"
    TEAM = "team"
    STATUS = "status"
    CREATED_AT = "created_at"


class CoachUpdateRequest(BaseModel):
    """Payload for updating coach details."""

    name: str | None = Field(default=None, min_length=1, max_length=100, examples=["John Doe"])
    email: EmailStr | None = Field(default=None, examples=["john.doe@example.com"])
    team: str | None = Field(default=None, min_length=1, max_length=100, examples=["Team A"])


class CoachStatusPatchRequest(BaseModel):
    """Payload for coach access management."""

    status: CoachStatus = Field(
        ...,
        description="Coach access status",
        examples=["active"],
    )


class CoachResponse(BaseModel):
    """Coach resource returned to clients."""

    id: UUID
    name: str
    email: str
    organisation: str
    team: str
    status: str
    description: str = Field(
        ...,
        description="Human-readable summary for UI display",
    )

    model_config = {"from_attributes": True}


class CoachListData(BaseModel):
    """Paginated coach list payload."""

    coaches: list[CoachResponse]
    items: list[CoachResponse] = Field(
        ...,
        description="Same collection as coaches (pagination standard)",
    )
    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool


class CoachListSuccessResponse(BaseModel):
    """Success envelope for coach list."""

    success: bool = True
    message: str
    data: CoachListData


class CoachSuccessResponse(BaseModel):
    """Success envelope for a single coach."""

    success: bool = True
    message: str
    data: CoachResponse