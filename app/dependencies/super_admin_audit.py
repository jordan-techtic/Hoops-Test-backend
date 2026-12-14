"""Dependencies for Super Admin audit log endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.super_admin_audit_log_service import SuperAdminAuditLogService


def get_super_admin_audit_log_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SuperAdminAuditLogService:
    """Provide audit log query service with request-scoped database session."""
    return SuperAdminAuditLogService(session)