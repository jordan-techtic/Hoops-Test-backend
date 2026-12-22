from rest_framework.permissions import BasePermission


class CanManageCategories(BasePermission):
    """Active authenticated users with existing management authorisation."""

    message = "You do not have permission to manage categories."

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


class CanManageHolidays(BasePermission):
    """Active authenticated users with existing management authorisation."""

    message = "You do not have permission to manage holidays."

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


class CanManageActivityTypes(BasePermission):
    """Active authenticated users with existing management authorisation."""

    message = "You do not have permission to manage activity types."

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
