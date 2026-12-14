"""Unit tests for subscription audit logging service."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.security import TokenPayload
from app.models.audit_log import AuditLog
from app.repositories.audit_log_repository import AuditLogRepository
from app.schemas.audit_log import SubscriptionChangeAuditRequest
from app.services.subscription_audit_service import SubscriptionAuditService


@pytest.mark.asyncio
async def test_log_subscription_change_persists_entry() -> None:
    """Service stores user, actor, and change details."""
    user_id = uuid4()
    log_id = uuid4()
    entry = AuditLog(
        id=log_id,
        user_id=user_id,
        actor_id="admin-1",
        change_details="Upgrade to Premium",
    )
    repo = MagicMock(spec=AuditLogRepository)
    repo.create = AsyncMock(return_value=entry)

    service = SubscriptionAuditService(session=AsyncMock())
    service._repo = repo

    body = SubscriptionChangeAuditRequest(
        user_id=user_id,
        change_details="Upgrade to Premium",
    )
    actor = TokenPayload(sub="admin-1", role="super_admin", token_type="access")
    result = await service.log_subscription_change(body, actor)

    assert result.log_id == log_id
    assert result.user_id == user_id
    repo.create.assert_awaited_once_with(
        user_id=user_id,
        actor_id="admin-1",
        change_details="Upgrade to Premium",
    )