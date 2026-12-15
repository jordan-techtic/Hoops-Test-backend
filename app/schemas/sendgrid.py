"""SendGrid system integration request and response schemas."""

from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class SendGridEventType(str, Enum):
    """Supported SendGrid webhook event types."""

    PROCESSED = "processed"
    DROPPED = "dropped"
    DELIVERED = "delivered"
    DEFERRED = "deferred"
    BOUNCE = "bounce"
    OPEN = "open"
    CLICK = "click"
    SPAMREPORT = "spamreport"
    UNSUBSCRIBE = "unsubscribe"
    GROUP_UNSUBSCRIBE = "group_unsubscribe"
    GROUP_RESUBSCRIBE = "group_resubscribe"


class SendGridStatusType(str, Enum):
    """Supported delivery status values."""

    PROCESSED = "processed"
    DROPPED = "dropped"
    DELIVERED = "delivered"
    DEFERRED = "deferred"
    BOUNCE = "bounce"
    OPEN = "open"
    CLICK = "click"
    SPAMREPORT = "spamreport"
    UNSUBSCRIBE = "unsubscribe"
    NOT_DELIVERED = "not_delivered"


class SendGridWebhookRequest(BaseModel):
    """Inbound webhook payload for a single SendGrid status event."""

    event: SendGridEventType = Field(
        ...,
        description="SendGrid event type",
        examples=["delivered"],
    )
    email: EmailStr = Field(
        ...,
        description="Recipient email address",
        examples=["user@example.com"],
    )
    status: SendGridStatusType = Field(
        ...,
        description="Delivery status for the email",
        examples=["delivered"],
    )


class SendGridWebhookResultData(BaseModel):
    """Webhook processing result payload."""

    email: str = Field(..., description="Recipient email address")
    event: str = Field(..., description="Recorded event type")
    status: str = Field(..., description="Recorded status")


class SendGridWebhookSuccessResponse(BaseModel):
    """Success envelope for webhook processing."""

    success: bool = Field(default=True)
    message: str = Field(..., examples=["Webhook processed successfully."])
    data: SendGridWebhookResultData


class SendGridSyncResultData(BaseModel):
    """Scheduled sync result payload."""

    synced_count: int = Field(
        ...,
        description="Number of status rows created or updated during sync",
        examples=[3],
    )


class SendGridSyncSuccessResponse(BaseModel):
    """Success envelope for sync job."""

    success: bool = Field(default=True)
    message: str = Field(..., examples=["Email statuses synced successfully."])
    data: SendGridSyncResultData