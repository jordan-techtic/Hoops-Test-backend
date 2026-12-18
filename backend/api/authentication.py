from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication

from profiles.services import record_user_activity


class ActivityTrackingJWTAuthentication(JWTAuthentication):
    """JWT authentication that records the user's last activity (throttled)."""

    def authenticate(self, request: Request):
        result = super().authenticate(request)
        if result is not None:
            user, _token = result
            record_user_activity(user.pk)
        return result
