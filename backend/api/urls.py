from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from api.views.auth_status import AuthStatusView
from api.views.health import HealthView
from profiles.views import PrivateAvatarView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/status/", AuthStatusView.as_view(), name="auth_status"),
    path("me/", include("profiles.urls")),
    path("manage-users/", include("users.urls")),
    path("calendar/", include("apps.calendar.urls")),
    path("management/", include("apps.management.urls")),
    path(
        "media/private/avatars/<int:user_id>/",
        PrivateAvatarView.as_view(),
        name="profiles-private-avatar",
    ),
]