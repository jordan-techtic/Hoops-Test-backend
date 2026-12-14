"""Data access for diagram color options."""

import uuid
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.color import DiagramColor
from app.schemas.pagination import PaginationParams


class ColorRepository:
    """PostgreSQL persistence for diagram colors."""

    SORT_COLUMNS: dict[str, Any] = {
        "color_name": DiagramColor.color_name,
        "id": DiagramColor.id,
    }

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    def _apply_search(self, stmt: Select, search: str | None) -> Select:
        """Apply case-insensitive search on color_name."""
        if not search:
            return stmt
        pattern = f"%{search.strip()}%"
        return stmt.where(DiagramColor.color_name.ilike(pattern))

    async def count(self, search: str | None) -> int:
        """Count rows matching optional search."""
        stmt = select(func.count()).select_from(DiagramColor)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(DiagramColor.color_name.ilike(pattern))
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list(self, params: PaginationParams) -> list[DiagramColor]:
        """Return a page of color options."""
        sort_col = self.SORT_COLUMNS.get(params.sort or "color_name", DiagramColor.color_name)
        stmt = select(DiagramColor)
        stmt = self._apply_search(stmt, params.search)
        stmt = stmt.order_by(sort_col.asc(), DiagramColor.id.asc())
        offset = (params.page - 1) * params.limit
        stmt = stmt.offset(offset).limit(params.limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, color_id: uuid.UUID) -> DiagramColor | None:
        """Fetch a color option by primary key."""
        result = await self._session.execute(
            select(DiagramColor).where(DiagramColor.id == color_id),
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, color_name: str) -> DiagramColor | None:
        """Fetch a color option by unique name."""
        result = await self._session.execute(
            select(DiagramColor).where(DiagramColor.color_name == color_name),
        )
        return result.scalar_one_or_none()

    async def create(self, color: DiagramColor) -> DiagramColor:
        """Insert a new color option."""
        self._session.add(color)
        await self._session.commit()
        await self._session.refresh(color)
        return color

    async def update(self, color: DiagramColor) -> DiagramColor:
        """Persist changes to an existing color option."""
        await self._session.commit()
        await self._session.refresh(color)
        return color

    async def delete(self, color: DiagramColor) -> None:
        """Delete a color option row."""
        await self._session.delete(color)
        await self._session.commit()