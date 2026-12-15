"""Dependencies for SendGrid system integration."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories.email_status_repository import EmailStatusRepository
from app.services.sendgrid_integration_service import SendGridIntegrationService


async def get_sendgrid_integration_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SendGridIntegrationService:
    """Build SendGrid integration service with database session."""
    return SendGridIntegrationService(EmailStatusRepository(db))