"""Dependencies for diagram color endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.color_service import ColorService


async def get_color_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> ColorService:
    """
    Provide a ColorService bound to the request-scoped database session.

    Args:
        session: Async SQLAlchemy session.

    Returns:
        ColorService instance.
    """
    return ColorService(session)