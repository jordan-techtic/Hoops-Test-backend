"""Dependencies for audit-system endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.subscription_audit_service import SubscriptionAuditService


async def get_subscription_audit_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SubscriptionAuditService:
    """Provide a SubscriptionAuditService for the request scope."""
    return SubscriptionAuditService(session)