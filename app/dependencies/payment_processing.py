"""Dependencies for payment-processing Stripe routes."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.stripe_payment_failure_service import StripePaymentFailureService


async def get_stripe_payment_failure_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> StripePaymentFailureService:
    """
    Provide StripePaymentFailureService bound to the request session.

    Args:
        session: Async SQLAlchemy session.

    Returns:
        Service instance for payment failure handling.
    """
    return StripePaymentFailureService(session)