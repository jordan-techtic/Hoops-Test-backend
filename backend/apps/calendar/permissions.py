from rest_framework.permissions import BasePermission

MARKETING_TEAM_MEMBER_ROLE = "Marketing Team Member"


class IsMarketingTeamMember(BasePermission):
    """Active authenticated users with the Marketing Team Member profile role."""

    message = "You do not have permission to access calendar data."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if not user.is_active:
            return False
        profile = getattr(user, "profile", None)
        if profile is None:
            return False
        return profile.role == MARKETING_TEAM_MEMBER_ROLE