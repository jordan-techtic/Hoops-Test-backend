"""Data access for compliance audit logs."""

import uuid
from typing import Any

from sqlalchemy import Select, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.types import String

from app.models.audit_log import AuditLog
from app.schemas.pagination import PaginationParams


class AuditLogRepository:
    """PostgreSQL persistence for audit log entries."""

    SORT_COLUMNS: dict[str, Any] = {
        "created_at": AuditLog.created_at,
        "user_id": AuditLog.user_id,
        "log_id": AuditLog.id,
    }

    def __init__(self, session: AsyncSession) -> None:
        """Attach an async SQLAlchemy session."""
        self._session = session

    def _search_condition(self, search: str | None):
        """Build optional search filter for audit log queries."""
        if not search or not search.strip():
            return None
        pattern = f"%{search.strip()}%"
        user_id_text = cast(AuditLog.user_id, String)
        log_id_text = cast(AuditLog.id, String)
        return or_(
            AuditLog.change_details.ilike(pattern),
            AuditLog.actor_id.ilike(pattern),
            user_id_text.ilike(pattern),
            log_id_text.ilike(pattern),
        )

    def _search_filter(self, stmt: Select, search: str | None) -> Select:
        """Apply case-insensitive search on action text, actor, and user id."""
        condition = self._search_condition(search)
        if condition is None:
            return stmt
        return stmt.where(condition)

    async def count(self, search: str | None) -> int:
        """Count audit logs matching optional search."""
        stmt = select(func.count()).select_from(AuditLog)
        condition = self._search_condition(search)
        if condition is not None:
            stmt = stmt.where(condition)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_paginated(self, params: PaginationParams) -> list[AuditLog]:
        """Return a page of audit logs with stable ordering."""
        sort_key = params.sort or "created_at"
        sort_col = self.SORT_COLUMNS.get(sort_key, AuditLog.created_at)
        stmt = select(AuditLog)
        stmt = self._search_filter(stmt, params.search)
        if sort_key == "created_at":
            stmt = stmt.order_by(sort_col.desc(), AuditLog.id.desc())
        else:
            stmt = stmt.order_by(sort_col.asc(), AuditLog.id.asc())
        offset = (params.page - 1) * params.limit
        stmt = stmt.offset(offset).limit(params.limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        actor_id: str,
        change_details: str,
    ) -> AuditLog:
        """
        Insert an immutable audit log row.

        Args:
            user_id: Subject user UUID.
            actor_id: Authenticated actor identifier (JWT sub).
            change_details: Description of the change.

        Returns:
            Persisted audit log entity.
        """
        entry = AuditLog(
            user_id=user_id,
            actor_id=actor_id,
            change_details=change_details.strip(),
        )
        self._session.add(entry)
        await self._session.commit()
        await self._session.refresh(entry)
        return entry

    async def get_by_id(self, log_id: uuid.UUID) -> AuditLog | None:
        """Fetch a single audit log by id for compliance retrieval."""
        from sqlalchemy import select

        result = await self._session.execute(select(AuditLog).where(AuditLog.id == log_id))
        return result.scalar_one_or_none()