"""Data access for super-admin drills."""

import uuid
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.drill import Drill
from app.schemas.pagination import PaginationParams


class DrillRepository:
    """PostgreSQL persistence for drills."""

    SORT_COLUMNS: dict[str, Any] = {
        "name": Drill.drill_name,
        "created_at": Drill.created_at,
        "updated_at": Drill.updated_at,
        "id": Drill.id,
    }

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    def _search_condition(self, search: str | None):
        """Build optional search filter on name and description."""
        if not search or not search.strip():
            return None
        pattern = f"%{search.strip()}%"
        return or_(
            Drill.drill_name.ilike(pattern),
            Drill.description.ilike(pattern),
        )

    async def count(self, search: str | None) -> int:
        """Count drills matching optional search."""
        stmt = select(func.count()).select_from(Drill)
        condition = self._search_condition(search)
        if condition is not None:
            stmt = stmt.where(condition)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_paginated(self, params: PaginationParams) -> list[Drill]:
        """Return a page of drills with stable ordering."""
        sort_key = params.sort or "created_at"
        sort_col = self.SORT_COLUMNS.get(sort_key, Drill.created_at)
        stmt = select(Drill)
        condition = self._search_condition(params.search)
        if condition is not None:
            stmt = stmt.where(condition)
        if sort_key == "created_at":
            stmt = stmt.order_by(sort_col.desc(), Drill.id.desc())
        else:
            stmt = stmt.order_by(sort_col.asc(), Drill.id.asc())
        offset = (params.page - 1) * params.limit
        stmt = stmt.offset(offset).limit(params.limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, drill_id: uuid.UUID) -> Drill | None:
        """Fetch a drill by primary key."""
        result = await self._session.execute(select(Drill).where(Drill.id == drill_id))
        return result.scalar_one_or_none()

    async def create(self, drill: Drill) -> Drill:
        """Insert a new drill."""
        self._session.add(drill)
        await self._session.commit()
        await self._session.refresh(drill)
        return drill

    async def update(self, drill: Drill) -> Drill:
        """Persist changes to an existing drill."""
        drill.touch()
        await self._session.commit()
        await self._session.refresh(drill)
        return drill

    async def delete(self, drill: Drill) -> None:
        """Delete a drill row."""
        await self._session.delete(drill)
        await self._session.commit()