"""Unit tests for RoleBasedAccessControl."""

import pytest

from app.core.rbac import (
    PERMISSION_COACH_SESSION_READ,
    PERMISSION_COACH_SESSION_WRITE,
    PERMISSION_ORG_ADMIN_DRILLS_WRITE,
    PERMISSION_PLAYER_PROFILE_READ,
    PERMISSION_SUPER_ADMIN_AUDIT_READ,
    PERMISSION_SUPER_ADMIN_COLORS_WRITE,
    ROLE_COACH,
    ROLE_ORGANISATION_ADMIN,
    ROLE_PLAYER,
    ROLE_SUPER_ADMIN,
    RoleBasedAccessControl,
    default_rbac,
    normalize_role_name,
)


def test_normalize_role_name_variants() -> None:
    """Role slugs normalize hyphen and space forms."""
    assert normalize_role_name("Super Admin") == "super_admin"
    assert normalize_role_name("organisation-admin") == "organisation_admin"


def test_add_role_and_check_permission() -> None:
    """Granted permissions return True from check_permission."""
    rbac = RoleBasedAccessControl()
    rbac.add_role("coach", ["coach:session:read", "coach:session:write"])
    assert rbac.check_permission("coach", "coach:session:read") is True
    assert rbac.check_permission("coach", "coach:session:write") is True
    assert rbac.check_permission("coach", "player:profile:read") is False


def test_add_role_replaces_permissions() -> None:
    """Calling add_role again replaces the permission set."""
    rbac = RoleBasedAccessControl()
    rbac.add_role("player", ["player:profile:read"])
    assert rbac.check_permission("player", "player:profile:read") is True
    rbac.add_role("player", ["player:profile:write"])
    assert rbac.check_permission("player", "player:profile:read") is False
    assert rbac.check_permission("player", "player:profile:write") is True


def test_remove_role_revokes_access() -> None:
    """Removed roles no longer pass permission checks."""
    rbac = RoleBasedAccessControl()
    rbac.add_role("coach", ["coach:session:read"])
    assert rbac.check_permission("coach", "coach:session:read") is True
    rbac.remove_role("coach")
    assert rbac.check_permission("coach", "coach:session:read") is False
    assert "coach" not in rbac.list_roles()


def test_remove_role_missing_is_noop() -> None:
    """Removing unknown role does not raise."""
    rbac = RoleBasedAccessControl()
    rbac.remove_role("ghost")


def test_check_permission_unknown_role() -> None:
    """Unknown roles always deny."""
    rbac = RoleBasedAccessControl()
    rbac.add_role(ROLE_COACH, [PERMISSION_COACH_SESSION_READ])
    assert rbac.check_permission("referee", PERMISSION_COACH_SESSION_READ) is False


def test_check_permission_blank_inputs() -> None:
    """Blank role or permission denies access."""
    rbac = RoleBasedAccessControl()
    rbac.add_role(ROLE_COACH, [PERMISSION_COACH_SESSION_READ])
    assert rbac.check_permission("", PERMISSION_COACH_SESSION_READ) is False
    assert rbac.check_permission(ROLE_COACH, "") is False


def test_super_admin_wildcard_grants_any_permission() -> None:
    """Super Admin wildcard allows module permissions."""
    rbac = RoleBasedAccessControl()
    rbac.add_role(ROLE_SUPER_ADMIN, ["*"])
    assert rbac.check_permission(ROLE_SUPER_ADMIN, PERMISSION_SUPER_ADMIN_AUDIT_READ) is True
    assert rbac.check_permission(ROLE_SUPER_ADMIN, "organisation_admin:drills:delete") is True


def test_default_platform_roles_coach_player_org_admin() -> None:
    """Default registry scopes Coach, Player, and Organisation admin correctly."""
    rbac = RoleBasedAccessControl.with_default_platform_roles()
    assert rbac.check_permission(ROLE_COACH, PERMISSION_COACH_SESSION_READ) is True
    assert rbac.check_permission(ROLE_COACH, PERMISSION_PLAYER_PROFILE_READ) is False
    assert rbac.check_permission(ROLE_PLAYER, PERMISSION_PLAYER_PROFILE_READ) is True
    assert rbac.check_permission(ROLE_ORGANISATION_ADMIN, PERMISSION_ORG_ADMIN_DRILLS_WRITE) is True
    assert rbac.check_permission(ROLE_ORGANISATION_ADMIN, PERMISSION_COACH_SESSION_WRITE) is False


def test_default_platform_roles_super_admin() -> None:
    """Super Admin default role can access super-admin permissions."""
    rbac = RoleBasedAccessControl.with_default_platform_roles()
    assert rbac.check_permission(ROLE_SUPER_ADMIN, PERMISSION_SUPER_ADMIN_AUDIT_READ) is True
    assert rbac.check_permission(ROLE_SUPER_ADMIN, PERMISSION_SUPER_ADMIN_COLORS_WRITE) is True
    assert rbac.check_permission("Super Admin", PERMISSION_SUPER_ADMIN_COLORS_WRITE) is True


def test_module_singleton_default_rbac() -> None:
    """Module-level default_rbac is preconfigured."""
    assert default_rbac.check_permission(ROLE_COACH, PERMISSION_COACH_SESSION_WRITE) is True


def test_add_role_empty_name_raises() -> None:
    """Invalid role names raise ValueError."""
    rbac = RoleBasedAccessControl()
    with pytest.raises(ValueError):
        rbac.add_role("   ", ["coach:session:read"])


def test_permissions_for_role_snapshot() -> None:
    """permissions_for_role returns a copy of assigned permissions."""
    rbac = RoleBasedAccessControl()
    rbac.add_role(ROLE_COACH, [PERMISSION_COACH_SESSION_READ, PERMISSION_COACH_SESSION_WRITE])
    perms = rbac.permissions_for_role(ROLE_COACH)
    assert PERMISSION_COACH_SESSION_READ in perms
    assert PERMISSION_COACH_SESSION_WRITE in perms