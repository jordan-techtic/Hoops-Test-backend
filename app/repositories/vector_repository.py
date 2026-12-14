"""Data access for vector configurations."""

import uuid
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vector import Vector
from app.schemas.pagination import PaginationParams


class VectorRepository:
    """PostgreSQL persistence for vectors."""

    SORT_COLUMNS: dict[str, Any] = {
        "created_at": Vector.created_at,
        "updated_at": Vector.updated_at,
        "name": Vector.name,
    }

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    def _apply_search(self, stmt: Select, search: str | None) -> Select:
        """Apply case-insensitive search on name and description."""
        if not search:
            return stmt
        pattern = f"%{search.strip()}%"
        return stmt.where(
            or_(Vector.name.ilike(pattern), Vector.description.ilike(pattern)),
        )

    async def count(self, search: str | None) -> int:
        """Count rows matching optional search."""
        stmt = select(func.count()).select_from(Vector)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(Vector.name.ilike(pattern), Vector.description.ilike(pattern)),
            )
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list(self, params: PaginationParams) -> list[Vector]:
        """Return a page of vectors."""
        sort_col = self.SORT_COLUMNS.get(params.sort or "created_at", Vector.created_at)
        stmt = select(Vector)
        stmt = self._apply_search(stmt, params.search)
        stmt = stmt.order_by(sort_col.asc(), Vector.id.asc())
        offset = (params.page - 1) * params.limit
        stmt = stmt.offset(offset).limit(params.limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, vector_id: uuid.UUID) -> Vector | None:
        """Fetch a vector by primary key."""
        result = await self._session.execute(select(Vector).where(Vector.id == vector_id))
        return result.scalar_one_or_none()

    async def create(self, vector: Vector) -> Vector:
        """Insert a new vector."""
        self._session.add(vector)
        await self._session.commit()
        await self._session.refresh(vector)
        return vector

    async def update(self, vector: Vector) -> Vector:
        """Persist changes to an existing vector."""
        vector.touch()
        await self._session.commit()
        await self._session.refresh(vector)
        return vector

    async def delete(self, vector: Vector) -> None:
        """Delete a vector row."""
        await self._session.delete(vector)
        await self._session.commit()