"""Billing management Stripe proration endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.security import TokenPayload
from app.dependencies.auth import get_current_user
from app.dependencies.billing_management import get_stripe_proration_service
from app.schemas.billing_proration import StripeProrationData, StripeProrationRequest
from app.schemas.response import SuccessResponse
from app.services.stripe_proration_service import StripeProrationService

router = APIRouter(
    prefix="/billing-management/stripe",
    tags=["Billing Management - Stripe"],
)


@router.post(
    "/proration",
    response_model=SuccessResponse[StripeProrationData],
    status_code=status.HTTP_200_OK,
    summary="Calculate and apply Stripe proration on plan change",
    description=(
        "Authenticated users change a subscription plan by Stripe price/plan id. "
        "The service previews proration with Stripe, applies the plan change with "
        "``create_prorations``, updates local billing fields on the subscription, "
        "and sends an invoice billing email when SendGrid is configured."
    ),
    responses={
        200: {
            "description": "Proration calculated and plan change applied",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "Proration applied successfully.",
                        "data": {
                            "user_id": "550e8400-e29b-41d4-a716-446655440000",
                            "new_plan_id": "plan_J2eZvKYlo2C0F7",
                            "proration_amount": 15.0,
                            "description": "Plan changed with proration applied",
                            "status": "updated",
                            "message": "Proration amount: 15.0",
                            "link": "/billing-management/account",
                        },
                    },
                },
            },
        },
        400: {
            "description": "Stripe or billing state does not allow proration",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Subscription is not linked to Stripe",
                            "code": "BAD_REQUEST",
                        },
                    },
                },
            },
        },
        401: {
            "description": "Missing or invalid bearer token",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Not authenticated",
                            "code": "UNAUTHORIZED",
                        },
                    },
                },
            },
        },
        403: {
            "description": "Actor cannot change another user's plan",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "You may only change your own subscription plan",
                            "code": "FORBIDDEN",
                        },
                    },
                },
            },
        },
        404: {
            "description": "No active subscription for the user",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Active subscription not found for user",
                            "code": "NOT_FOUND",
                        },
                    },
                },
            },
        },
        422: {
            "description": "Validation failed",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Validation failed",
                            "code": "VALIDATION_ERROR",
                            "errors": [
                                {
                                    "field": "new_plan_id",
                                    "message": "String should have at least 1 character",
                                },
                            ],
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
                        "detail": {
                            "message": "Internal server error",
                            "code": "INTERNAL_ERROR",
                        },
                    },
                },
            },
        },
    },
)
async def apply_stripe_proration(
    body: StripeProrationRequest,
    actor: Annotated[TokenPayload, Depends(get_current_user)],
    service: Annotated[StripeProrationService, Depends(get_stripe_proration_service)],
) -> SuccessResponse[StripeProrationData]:
    """Calculate proration, update billing, and notify the user."""
    data = await service.apply_plan_change_proration(body, actor)
    return SuccessResponse(
        success=True,
        message="Proration applied successfully.",
        data=data,
    )