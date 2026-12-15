"""Persistence layer for email status updates."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_status_update import EmailStatusUpdate


class EmailStatusRepository:
    """Database access for SendGrid email status rows."""

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    async def create_status_update(
        self,
        *,
        email: str,
        event: str,
        status: str,
        source: str,
    ) -> EmailStatusUpdate:
        """Insert a new email status update row."""
        row = EmailStatusUpdate(
            id=uuid.uuid4(),
            email=email.lower(),
            event=event,
            status=status,
            source=source,
        )
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return row

    async def list_distinct_emails(self, *, limit: int = 100) -> list[str]:
        """Return distinct recipient emails known to the system."""
        stmt = (
            select(EmailStatusUpdate.email)
            .group_by(EmailStatusUpdate.email)
            .order_by(EmailStatusUpdate.email.asc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def latest_status_for_email(self, email: str) -> EmailStatusUpdate | None:
        """Return the most recent status row for an email address."""
        stmt = (
            select(EmailStatusUpdate)
            .where(EmailStatusUpdate.email == email.lower())
            .order_by(EmailStatusUpdate.created_at.desc(), EmailStatusUpdate.id.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()