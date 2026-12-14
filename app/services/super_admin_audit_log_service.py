"""Super Admin audit log query service."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.repositories.audit_log_repository import AuditLogRepository
from app.schemas.audit_log import (
    AuditLogItemResponse,
    AuditLogListData,
    build_audit_log_list_data,
)
from app.schemas.pagination import PaginationParams


class SuperAdminAuditLogService:
    """List and search audit logs for Super Admin transparency tooling."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with a database session."""
        self._repo = AuditLogRepository(session)

    @staticmethod
    def _to_item(entry: AuditLog) -> AuditLogItemResponse:
        """Map ORM row to API audit log item."""
        return AuditLogItemResponse(
            log_id=entry.id,
            action=entry.change_details,
            user_id=entry.user_id,
            timestamp=entry.created_at,
        )

    async def list_audit_logs(self, params: PaginationParams) -> AuditLogListData:
        """
        Return paginated audit logs with optional search and allow-listed sort.

        Args:
            params: Pagination and filter parameters.

        Returns:
            Paginated audit log data including ``audit_logs`` array for the UI.
        """
        total = await self._repo.count(params.search)
        rows = await self._repo.list_paginated(params)
        items = [self._to_item(row) for row in rows]
        return build_audit_log_list_data(items, total, params.page, params.limit)