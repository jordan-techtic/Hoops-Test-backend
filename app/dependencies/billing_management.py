"""Dependencies for billing-management endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.stripe_proration_service import StripeProrationService


def get_stripe_proration_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> StripeProrationService:
    """Provide Stripe proration service with request-scoped database session."""
    return StripeProrationService(session)