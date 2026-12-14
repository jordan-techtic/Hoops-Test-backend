"""Role-based access control registry for platform modules."""

from __future__ import annotations

WILDCARD_PERMISSION = "*"

# Stable permission slugs used across Coach, Player, Organisation admin, Super Admin.
PERMISSION_COACH_SESSION_READ = "coach:session:read"
PERMISSION_COACH_SESSION_WRITE = "coach:session:write"
PERMISSION_PLAYER_PROFILE_READ = "player:profile:read"
PERMISSION_PLAYER_PROFILE_WRITE = "player:profile:write"
PERMISSION_ORG_ADMIN_DRILLS_READ = "organisation_admin:drills:read"
PERMISSION_ORG_ADMIN_DRILLS_WRITE = "organisation_admin:drills:write"
PERMISSION_SUPER_ADMIN_AUDIT_READ = "super_admin:audit_logs:read"
PERMISSION_SUPER_ADMIN_DRILLS_WRITE = "super_admin:drills:write"
PERMISSION_SUPER_ADMIN_COLORS_WRITE = "super_admin:colors:write"
PERMISSION_NOTIFICATION_BILLING_DISPATCH = "notification_system:billing:dispatch"

ROLE_COACH = "coach"
ROLE_PLAYER = "player"
ROLE_ORGANISATION_ADMIN = "organisation_admin"
ROLE_SUPER_ADMIN = "super_admin"


def normalize_role_name(role_name: str) -> str:
    """
    Normalize a role identifier for consistent lookups.

    Args:
        role_name: Raw role label (e.g. ``Super Admin``, ``super-admin``).

    Returns:
        Lowercase slug with underscores.

    Raises:
        ValueError: When role_name is empty after normalization.
    """
    normalized = role_name.strip().lower().replace("-", "_").replace(" ", "_")
    while "__" in normalized:
        normalized = normalized.replace("__", "_")
    if not normalized:
        raise ValueError("role_name must not be empty")
    return normalized


def normalize_permission_name(permission: str) -> str:
    """
    Normalize a permission identifier.

    Args:
        permission: Permission slug.

    Returns:
        Lowercase trimmed permission string.

    Raises:
        ValueError: When permission is empty after normalization.
    """
    normalized = permission.strip().lower()
    if not normalized:
        raise ValueError("permission must not be empty")
    return normalized


class RoleBasedAccessControl:
    """
    In-memory RBAC registry mapping roles to permission sets.

    Used to evaluate whether a JWT role claim may perform an action in a given
    module (Coach, Player, Organisation admin, Super Admin).
    """

    def __init__(self) -> None:
        """Initialize an empty role registry."""
        self._roles: dict[str, set[str]] = {}

    def add_role(self, role_name: str, permissions: list[str]) -> None:
        """
        Register or replace a role and its permissions.

        Args:
            role_name: Role slug (normalized internally).
            permissions: List of permission slugs granted to the role.

        Raises:
            ValueError: When role_name is blank.
        """
        normalized_role = normalize_role_name(role_name)
        cleaned: set[str] = set()
        for permission in permissions:
            if permission is None:
                continue
            stripped = str(permission).strip()
            if not stripped:
                continue
            cleaned.add(normalize_permission_name(stripped))
        self._roles[normalized_role] = cleaned

    def remove_role(self, role_name: str) -> None:
        """
        Remove a role from the registry.

        Args:
            role_name: Role slug to delete. No-op when the role does not exist.

        Raises:
            ValueError: When role_name is blank.
        """
        normalized_role = normalize_role_name(role_name)
        self._roles.pop(normalized_role, None)

    def check_permission(self, user_role: str, permission: str) -> bool:
        """
        Return whether ``user_role`` is granted ``permission``.

        A role that includes the wildcard permission ``*`` is treated as having
        every permission.

        Args:
            user_role: Role claim from the authenticated user.
            permission: Required permission slug.

        Returns:
            True when the role exists and holds the permission (or wildcard).
        """
        if not user_role or not str(user_role).strip():
            return False
        if not permission or not str(permission).strip():
            return False
        try:
            normalized_role = normalize_role_name(user_role)
            normalized_permission = normalize_permission_name(permission)
        except ValueError:
            return False

        role_permissions = self._roles.get(normalized_role)
        if role_permissions is None:
            return False
        if WILDCARD_PERMISSION in role_permissions:
            return True
        return normalized_permission in role_permissions

    def list_roles(self) -> frozenset[str]:
        """Return registered role names (for diagnostics and tests)."""
        return frozenset(self._roles.keys())

    def permissions_for_role(self, role_name: str) -> frozenset[str]:
        """
        Return permissions assigned to a role.

        Args:
            role_name: Role slug.

        Returns:
            Permission set, or empty frozenset when the role is unknown.
        """
        try:
            normalized_role = normalize_role_name(role_name)
        except ValueError:
            return frozenset()
        return frozenset(self._roles.get(normalized_role, set()))

    @classmethod
    def with_default_platform_roles(cls) -> RoleBasedAccessControl:
        """
        Build an RBAC instance with default Coach, Player, Organisation admin,
        and Super Admin permission sets for the Hoops platform modules.
        """
        registry = cls()
        registry.add_role(
            ROLE_COACH,
            [
                PERMISSION_COACH_SESSION_READ,
                PERMISSION_COACH_SESSION_WRITE,
            ],
        )
        registry.add_role(
            ROLE_PLAYER,
            [
                PERMISSION_PLAYER_PROFILE_READ,
                PERMISSION_PLAYER_PROFILE_WRITE,
            ],
        )
        registry.add_role(
            ROLE_ORGANISATION_ADMIN,
            [
                PERMISSION_ORG_ADMIN_DRILLS_READ,
                PERMISSION_ORG_ADMIN_DRILLS_WRITE,
                PERMISSION_NOTIFICATION_BILLING_DISPATCH,
            ],
        )
        registry.add_role(
            ROLE_SUPER_ADMIN,
            [
                WILDCARD_PERMISSION,
                PERMISSION_SUPER_ADMIN_AUDIT_READ,
                PERMISSION_SUPER_ADMIN_DRILLS_WRITE,
                PERMISSION_SUPER_ADMIN_COLORS_WRITE,
            ],
        )
        return registry


default_rbac = RoleBasedAccessControl.with_default_platform_roles()