"""Organisation API schemas."""

import re
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

_PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-().]{6,24}$")


class SubscriptionType(str, Enum):
    """Allowed organisation subscription plans."""

    TRIAL = "trial"
    BASIC = "basic"
    STANDARD = "standard"
    PREMIUM = "premium"


def _validate_phone(value: str) -> str:
    """Validate phone number format."""
    if not _PHONE_RE.match(value.strip()):
        raise ValueError("Invalid phone number format.")
    return value.strip()


class OrganisationCreateRequest(BaseModel):
    """Payload for creating an organisation."""

    name: str = Field(..., min_length=1, max_length=255, examples=["Example Organisation"])
    contact_name: str = Field(..., min_length=1, max_length=255, examples=["John Doe"])
    email: EmailStr = Field(..., examples=["contact@example.com"])
    phone_number: str = Field(..., min_length=7, max_length=32, examples=["123-456-7890"])
    address: str = Field(..., min_length=1, max_length=255, examples=["123 Example Street"])
    subscription_type: SubscriptionType = Field(..., examples=["premium"])

    @field_validator("phone_number")
    @classmethod
    def phone_format(cls, value: str) -> str:
        """Ensure phone number matches allowed format."""
        return _validate_phone(value)


class OrganisationUpdateRequest(BaseModel):
    """Payload for updating an organisation (partial)."""

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Organisation display name",
        examples=["Example Organisation"],
    )
    contact_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Primary contact person",
        examples=["John Doe"],
    )
    email: EmailStr | None = Field(
        default=None,
        description="Contact email address",
        examples=["contact@example.com"],
    )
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
        description="Postal or street address",
        examples=["123 Example Street"],
    )
    subscription_type: SubscriptionType | None = Field(
        default=None,
        description="Subscription plan tier",
        examples=["premium"],
    )

    @field_validator("phone_number")
    @classmethod
    def phone_format(cls, value: str | None) -> str | None:
        """Ensure phone number matches allowed format when provided."""
        if value is None:
            return None
        return _validate_phone(value)


class OrganisationStatusPatchRequest(BaseModel):
    """Activate or deactivate an organisation."""

    active: bool = Field(..., description="True to activate, false to deactivate", examples=[True])


class OrganisationResponse(BaseModel):
    """Organisation resource returned to clients."""

    id: UUID = Field(..., description="Organisation UUID")
    name: str = Field(..., description="Organisation name")
    contact_name: str = Field(..., description="Primary contact name")
    email: str = Field(..., description="Contact email address")
    phone_number: str = Field(..., description="Contact phone number")
    phone: str = Field(..., description="Alias of phone_number for frontend compatibility")
    address: str = Field(..., description="Organisation address")
    subscription_type: str = Field(..., description="Subscription plan code")
    active: bool = Field(..., description="Whether the organisation is active on the platform")
    status: str = Field(..., description="active or inactive derived from active flag")
    description: str = Field(
        ...,
        description="Human-readable summary for UI lists (contact and location)",
    )

    model_config = {"from_attributes": True}


class OrganisationListData(BaseModel):
    """Paginated organisation list payload."""

    organisations: list[OrganisationResponse]
    items: list[OrganisationResponse] = Field(
        ...,
        description="Same collection as organisations (pagination standard)",
    )
    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool


class OrganisationListSuccessResponse(BaseModel):
    """Success envelope for organisation list."""

    success: bool = True
    message: str
    data: OrganisationListData


class OrganisationSuccessResponse(BaseModel):
    """Success envelope for a single organisation."""

    success: bool = True
    message: str
    data: OrganisationResponse