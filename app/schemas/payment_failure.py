"""Schemas for Stripe payment failure processing."""

from typing import Literal

from pydantic import BaseModel, Field

ProcessStatus = Literal["success", "failure"]


class StripePaymentFailureRequest(BaseModel):
    """Notification payload for a Stripe payment failure event."""

    event_id: str = Field(
        min_length=1,
        description="Stripe event identifier to verify with the Stripe API",
        examples=["evt_1Hh1Y1J2eZvKYlo2C0F7"],
    )
    customer_id: str = Field(
        min_length=1,
        description="Stripe customer identifier associated with the failed payment",
        examples=["cus_J2eZvKYlo2C0F7"],
    )


class StripePaymentFailureData(BaseModel):
    """Outcome of processing a Stripe payment notification."""

    event_id: str = Field(description="Stripe event identifier processed")
    customer_id: str = Field(description="Stripe customer identifier")
    status: ProcessStatus = Field(
        description="Whether the notification was processed successfully",
        examples=["success"],
    )
    description: str | None = Field(
        default=None,
        description="UI-safe summary of dunning or reactivation actions taken",
    )
    message: str | None = Field(
        default=None,
        description="Additional detail for operators or UI toasts",
    )
    link: str | None = Field(
        default=None,
        description="Optional link to billing or account management",
        examples=["/billing/account"],
    )