"""Dependencies for super-admin drill endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.drill_notification_service import DrillNotificationService
from app.services.drill_service import DrillService


def get_drill_notification_service() -> DrillNotificationService:
    """Provide a drill notification service instance."""
    return DrillNotificationService()


async def get_drill_service(
    session: Annotated[AsyncSession, Depends(get_db)],
    notifications: Annotated[DrillNotificationService, Depends(get_drill_notification_service)],
) -> DrillService:
    """
    Provide a DrillService bound to the request-scoped database session.

    Args:
        session: Async SQLAlchemy session.
        notifications: SendGrid notification adapter.

    Returns:
        DrillService instance.
    """
    return DrillService(session, notifications)