"""Dependencies for coach management."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories.coach_repository import CoachRepository
from app.services.coach_service import CoachService


async def get_coach_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CoachService:
    """Build coach service with database session."""
    return CoachService(CoachRepository(db))