from django.urls import path

from users.views import InvitationCreateView, ManageUserListView, UserStatusUpdateView

urlpatterns = [
    path("users/", ManageUserListView.as_view(), name="manage-users-list"),
    path("invitations/", InvitationCreateView.as_view(), name="manage-users-invitations"),
    path(
        "users/<int:user_id>/status/",
        UserStatusUpdateView.as_view(),
        name="manage-users-status",
    ),
]