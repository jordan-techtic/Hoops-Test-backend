"""Schemas for billing-management Stripe proration."""

from uuid import UUID

from pydantic import BaseModel, Field


class StripeProrationRequest(BaseModel):
    """Request body to change plan with Stripe proration."""

    user_id: UUID = Field(
        description="UUID of the user changing subscription plan",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    new_plan_id: str = Field(
        min_length=1,
        max_length=255,
        description="Stripe price or plan identifier for the new subscription tier",
        examples=["plan_J2eZvKYlo2C0F7"],
    )


class StripeProrationData(BaseModel):
    """Proration result returned to billing management UI."""

    user_id: UUID = Field(description="User whose plan was updated")
    new_plan_id: str = Field(description="Applied Stripe plan identifier")
    proration_amount: float = Field(
        description="Calculated proration amount in major currency units",
        examples=[15.0],
    )
    description: str | None = Field(
        default=None,
        description="UI-safe billing update summary",
        examples=["Plan changed with proration applied"],
    )
    status: str = Field(default="updated", description="Billing update status")
    message: str | None = Field(
        default=None,
        description="Additional billing notification detail",
    )
    link: str | None = Field(
        default=None,
        description="Link to billing settings in the app",
        examples=["/billing-management/account"],
    )