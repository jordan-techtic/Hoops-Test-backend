"""Audit logging for subscription changes."""

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenPayload
from app.repositories.audit_log_repository import AuditLogRepository
from app.schemas.audit_log import (
    SubscriptionChangeAuditData,
    SubscriptionChangeAuditRequest,
)


class SubscriptionAuditService:
    """Record subscription change events for compliance."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with a database session."""
        self._repo = AuditLogRepository(session)

    async def log_subscription_change(
        self,
        body: SubscriptionChangeAuditRequest,
        actor: TokenPayload,
    ) -> SubscriptionChangeAuditData:
        """
        Persist an audit log entry for a subscription change.

        Args:
            body: Validated change details and affected user id.
            actor: Authenticated JWT claims (who performed the action).

        Returns:
            Created audit log metadata.
        """
        entry = await self._repo.create(
            user_id=body.user_id,
            actor_id=actor.sub,
            change_details=body.change_details,
        )
        logger.bind(
            log_source="audit_system",
            event="subscription_change_logged",
            log_id=str(entry.id),
            user_id=str(entry.user_id),
            actor_id=entry.actor_id,
        ).info("Subscription change audit log recorded")
        return SubscriptionChangeAuditData(
            log_id=entry.id,
            user_id=entry.user_id,
            change_details=entry.change_details,
            description="Subscription change logged for compliance",
            status="recorded",
            message=f"Change recorded by actor {entry.actor_id}",
            link="/audit-system/subscription-changes",
            created_at=entry.created_at,
        )