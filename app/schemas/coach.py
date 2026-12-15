"""Coach API schemas."""

from enum import Enum
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.organisation import _validate_phone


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
    """Payload for updating coach details (Super Admin edit form)."""

    name: str | None = Field(default=None, min_length=1, max_length=100, examples=["John Doe"])
    email: EmailStr | None = Field(default=None, examples=["john.doe@example.com"])
    team: str | None = Field(default=None, min_length=1, max_length=100, examples=["Team A"])
    phone_number: str | None = Field(
        default=None,
        min_length=7,
        max_length=32,
        description="Contact phone number",
        examples=["123-456-7890"],
    )
    address: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Contact or mailing address",
        examples=["123 Example Street"],
    )

    @field_validator("phone_number")
    @classmethod
    def phone_format(cls, value: str | None) -> str | None:
        """Ensure phone number matches allowed format when provided."""
        if value is None:
            return None
        return _validate_phone(value)


class CoachStatusPatchRequest(BaseModel):
    """Payload for coach access management."""

    status: CoachStatus = Field(
        ...,
        description="Coach access status",
        examples=["active"],
    )


class CoachResponse(BaseModel):
    """Coach resource returned to clients."""

    id: UUID = Field(..., description="Coach UUID")
    name: str = Field(..., description="Coach full name")
    email: str = Field(..., description="Coach email address")
    organisation: str = Field(..., description="Organisation the coach belongs to")
    team: str = Field(..., description="Team assignment")
    status: str = Field(..., description="Access status: active, inactive, or removed")
    phone_number: str = Field(..., description="Contact phone number")
    phone: str = Field(..., description="Alias of phone_number for frontend compatibility")
    address: str = Field(..., description="Contact or mailing address")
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