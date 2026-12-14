"""Payment processing Stripe failure notification endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, status

from app.dependencies.payment_processing import get_stripe_payment_failure_service
from app.exceptions.http import BadRequestException
from app.schemas.payment_failure import StripePaymentFailureData
from app.schemas.response import SuccessResponse
from app.services.stripe_payment_failure_service import StripePaymentFailureService

router = APIRouter(
    prefix="/payment-processing/stripe",
    tags=["Payment Processing - Stripe"],
)


@router.post(
    "/failure",
    response_model=SuccessResponse[StripePaymentFailureData],
    status_code=status.HTTP_200_OK,
    summary="Handle Stripe payment failure webhook",
    description=(
        "Stripe webhook endpoint for payment failure and success notifications. "
        "Requires a valid ``Stripe-Signature`` header and raw JSON body from Stripe; "
        "the payload is verified with ``STRIPE_WEBHOOK_SECRET`` before dunning, "
        "suspension, or reactivation is applied. Customer identity is taken from the "
        "verified event—callers cannot replay arbitrary event and customer pairs."
    ),
    responses={
        200: {
            "description": "Notification handled; see data.status (success|failure)",
        },
        400: {
            "description": "Missing signature or invalid Stripe webhook payload",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Unable to verify Stripe webhook signature",
                            "code": "BAD_REQUEST",
                        },
                    },
                },
            },
        },
        404: {
            "description": "No user account for Stripe customer",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "User account not found for Stripe customer",
                            "code": "NOT_FOUND",
                        },
                    },
                },
            },
        },
        500: {
            "description": "Unexpected server error",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {"message": "Internal server error", "code": "INTERNAL_ERROR"},
                    },
                },
            },
        },
    },
)
async def handle_stripe_payment_failure(
    request: Request,
    service: Annotated[StripePaymentFailureService, Depends(get_stripe_payment_failure_service)],
    stripe_signature: Annotated[
        str | None,
        Header(
            alias="Stripe-Signature",
            description="Stripe webhook signature header",
        ),
    ] = None,
) -> SuccessResponse[StripePaymentFailureData]:
    """Process a verified Stripe payment webhook."""
    if not stripe_signature or not stripe_signature.strip():
        raise BadRequestException("Missing Stripe-Signature header")
    payload = await request.body()
    if not payload:
        raise BadRequestException("Empty webhook payload")
    data = await service.process_webhook_notification(payload, stripe_signature.strip())
    message = (
        "Payment notification processed successfully."
        if data.status == "success"
        else "Payment notification processing failed."
    )
    return SuccessResponse(success=True, message=message, data=data)
