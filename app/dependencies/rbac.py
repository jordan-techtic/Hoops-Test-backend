"""Role-based route dependencies."""

from typing import Annotated

from fastapi import Depends

from app.core.rbac import (
    PERMISSION_NOTIFICATION_BILLING_DISPATCH,
    ROLE_SUPER_ADMIN,
    default_rbac,
)
from app.core.security import TokenPayload
from app.dependencies.auth import get_current_user
from app.exceptions.http import ForbiddenException

SUPER_ADMIN_ROLE = ROLE_SUPER_ADMIN


async def require_super_admin(
    current_user: Annotated[TokenPayload, Depends(get_current_user)],
) -> TokenPayload:
    """
    Ensure the caller is an authenticated super admin.

    Args:
        current_user: JWT claims from bearer token.

    Returns:
        Token payload when authorized.

    Raises:
        ForbiddenException: When role is not super_admin.
    """
    if current_user.role != SUPER_ADMIN_ROLE:
        raise ForbiddenException("Super Admin access required")
    return current_user


async def require_billing_email_dispatch(
    current_user: Annotated[TokenPayload, Depends(get_current_user)],
) -> TokenPayload:
    """
    Ensure the caller may dispatch billing notification emails.

    Args:
        current_user: JWT claims from bearer token.

    Returns:
        Token payload when authorized.

    Raises:
        ForbiddenException: When the role lacks notification_system:billing:dispatch.
    """
    role = current_user.role or ""
    if not default_rbac.check_permission(role, PERMISSION_NOTIFICATION_BILLING_DISPATCH):
        raise ForbiddenException("Billing email dispatch not permitted for this role")
    return current_user
