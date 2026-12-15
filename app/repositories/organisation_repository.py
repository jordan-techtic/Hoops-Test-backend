"""Organisation persistence layer."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organisation import Organisation
from app.schemas.pagination import pagination_offset


class OrganisationRepository:
    """Database access for organisations."""

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    async def get_by_id(self, organisation_id: uuid.UUID) -> Organisation | None:
        """Fetch an organisation by primary key."""
        result = await self._session.execute(
            select(Organisation).where(Organisation.id == organisation_id),
        )
        return result.scalar_one_or_none()

    async def create(self, organisation: Organisation) -> Organisation:
        """Persist a new organisation."""
        self._session.add(organisation)
        await self._session.flush()
        await self._session.refresh(organisation)
        return organisation

    async def delete(self, organisation: Organisation) -> None:
        """Permanently remove an organisation row."""
        await self._session.delete(organisation)
        await self._session.flush()

    async def save(self, organisation: Organisation) -> Organisation:
        """Flush pending changes and refresh the organisation."""
        await self._session.flush()
        await self._session.refresh(organisation)
        return organisation

    async def count(self, *, search: str | None = None) -> int:
        """Count organisations matching optional search."""
        stmt = select(func.count(Organisation.id))
        stmt = self._apply_search(stmt, search)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_page(
        self,
        *,
        page: int,
        limit: int,
        search: str | None = None,
    ) -> list[Organisation]:
        """Return one page of organisations ordered deterministically."""
        stmt = select(Organisation)
        stmt = self._apply_search(stmt, search)
        stmt = (
            stmt.order_by(Organisation.created_at.desc(), Organisation.id.desc())
            .offset(pagination_offset(page, limit))
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    def _apply_search(stmt, search: str | None):
        """Apply case-insensitive search across key text columns."""
        if not search or not search.strip():
            return stmt
        term = f"%{search.strip()}%"
        return stmt.where(
            or_(
                Organisation.name.ilike(term),
                Organisation.contact_name.ilike(term),
                Organisation.email.ilike(term),
            ),
        )