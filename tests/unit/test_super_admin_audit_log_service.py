"""Unit tests for SuperAdminAuditLogService."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.models.audit_log import AuditLog
from app.schemas.pagination import PaginationParams
from app.services.super_admin_audit_log_service import SuperAdminAuditLogService


@pytest.mark.asyncio
async def test_list_audit_logs_maps_fields() -> None:
    """Service maps ORM rows to ticket fields."""
    log_id = uuid4()
    user_id = uuid4()
    created = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    entry = AuditLog(
        id=log_id,
        user_id=user_id,
        actor_id="admin-1",
        change_details="User login recorded",
        created_at=created,
    )
    repo = AsyncMock()
    repo.count.return_value = 1
    repo.list_paginated.return_value = [entry]
    service = SuperAdminAuditLogService(AsyncMock())
    service._repo = repo

    data = await service.list_audit_logs(PaginationParams(page=1, limit=20))

    assert data.total == 1
    assert len(data.items) == 1
    row = data.items[0]
    assert row.log_id == log_id
    assert row.action == "User login recorded"
    assert row.user_id == user_id
    assert row.timestamp == created