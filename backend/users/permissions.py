from rest_framework.permissions import BasePermission


class CanManageUsers(BasePermission):
    """Active authenticated users with explicit user-management permission."""

    message = "You do not have permission to manage users."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if not user.is_active:
            return False
        profile = getattr(user, "profile", None)
        if profile is None:
            return False
        return bool(profile.can_manage_users)