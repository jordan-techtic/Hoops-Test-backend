"""Coach persistence layer."""

from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.coach import Coach
from app.schemas.coach import CoachSortField
from app.schemas.pagination import pagination_offset

SortDirection = Literal["asc", "desc"]


class CoachRepository:
    """Database access for coaches."""

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    async def get_by_id(self, coach_id: uuid.UUID) -> Coach | None:
        """Fetch a coach by primary key."""
        result = await self._session.execute(select(Coach).where(Coach.id == coach_id))
        return result.scalar_one_or_none()

    async def save(self, coach: Coach) -> Coach:
        """Flush pending changes and refresh the coach."""
        await self._session.flush()
        await self._session.refresh(coach)
        return coach

    async def count(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
    ) -> int:
        """Count coaches matching filters."""
        stmt = select(func.count(Coach.id))
        stmt = self._apply_filters(stmt, search=search, status=status)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_page(
        self,
        *,
        page: int,
        limit: int,
        search: str | None = None,
        status: str | None = None,
        sort_field: CoachSortField = CoachSortField.CREATED_AT,
        sort_direction: SortDirection = "desc",
    ) -> list[Coach]:
        """Return one page of coaches with deterministic ordering."""
        stmt = select(Coach)
        stmt = self._apply_filters(stmt, search=search, status=status)
        order_column = self._sort_column(sort_field)
        direction = desc if sort_direction == "desc" else asc
        stmt = (
            stmt.order_by(direction(order_column), desc(Coach.id))
            .offset(pagination_offset(page, limit))
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    def _sort_column(sort_field: CoachSortField):
        """Map allow-listed sort field to ORM column."""
        mapping = {
            CoachSortField.NAME: Coach.name,
            CoachSortField.EMAIL: Coach.email,
            CoachSortField.ORGANISATION: Coach.organisation,
            CoachSortField.TEAM: Coach.team,
            CoachSortField.STATUS: Coach.status,
            CoachSortField.CREATED_AT: Coach.created_at,
        }
        return mapping[sort_field]

    @staticmethod
    def _apply_filters(stmt, *, search: str | None, status: str | None):
        """Apply search and status filters."""
        if status and status.strip():
            stmt = stmt.where(Coach.status == status.strip().lower())
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Coach.name.ilike(term),
                    Coach.email.ilike(term),
                    Coach.organisation.ilike(term),
                    Coach.team.ilike(term),
                ),
            )
        return stmt