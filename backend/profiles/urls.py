from django.urls import path

from profiles.views import PasswordChangeView, PasswordLastUpdatedView, ProfileView

urlpatterns = [
    path("profile/", ProfileView.as_view(), name="me-profile"),
    path("password/", PasswordChangeView.as_view(), name="me-password"),
    path(
        "password/last-updated/",
        PasswordLastUpdatedView.as_view(),
        name="me-password-last-updated",
    ),
]