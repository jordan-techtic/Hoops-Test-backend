"""Dependencies for organisation management."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories.organisation_repository import OrganisationRepository
from app.services.organisation_service import OrganisationService


async def get_organisation_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrganisationService:
    """Build organisation service with database session."""
    return OrganisationService(OrganisationRepository(db))