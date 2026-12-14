"""Schemas for billing email dispatch via SendGrid."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field

BillingEventType = Literal["invoice", "receipt", "dunning"]
EmailDeliveryStatus = Literal["sent", "failed"]


class BillingEmailDispatchRequest(BaseModel):
    """Request body to send a billing notification email."""

    event_type: BillingEventType = Field(
        description="Billing event that determines the SendGrid template",
        examples=["invoice"],
    )
    user_email: EmailStr = Field(
        description="Recipient email address for the billing notification",
        examples=["user@example.com"],
    )


class BillingEmailDispatchData(BaseModel):
    """Billing email dispatch outcome for the notification system UI."""

    event_type: BillingEventType = Field(description="Billing event that was processed")
    user_email: EmailStr = Field(description="Recipient email address")
    email_status: EmailDeliveryStatus = Field(
        description="Whether SendGrid accepted the message",
        examples=["sent"],
    )
    description: str | None = Field(
        default=None,
        description="Human-readable summary for UI toasts",
        examples=["Invoice notification sent"],
    )
    status: str = Field(
        default="completed",
        description="Dispatch workflow status",
        examples=["completed"],
    )
    message: str | None = Field(
        default=None,
        description="Additional UI-safe detail about the dispatch result",
    )