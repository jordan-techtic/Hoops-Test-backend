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

    name: str | None = Field(default=None, min_length=1, max_length=255)
    contact_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone_number: str | None = Field(default=None, min_length=7, max_length=32)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    subscription_type: SubscriptionType | None = None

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

    id: UUID
    name: str
    contact_name: str
    email: str
    phone_number: str
    phone: str = Field(..., description="Alias of phone_number for frontend compatibility")
    address: str
    subscription_type: str
    active: bool
    status: str = Field(..., description="active or inactive derived from active flag")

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