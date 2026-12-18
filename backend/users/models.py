from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class UserInvitation(models.Model):
    ACCESS_TEAM_MEMBER = "team_member"
    STATUS_SUBMITTED = "submitted"

    ACCESS_CHOICES = [
        (ACCESS_TEAM_MEMBER, "Team member"),
    ]
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
    ]

    email = models.EmailField(max_length=254)
    access = models.CharField(
        max_length=50,
        choices=ACCESS_CHOICES,
        default=ACCESS_TEAM_MEMBER,
    )
    status = models.CharField(
        max_length=50,
        choices=STATUS_CHOICES,
        default=STATUS_SUBMITTED,
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # At most one pending (submitted) invitation per email address, case-insensitively.
            models.UniqueConstraint(
                Lower("email"),
                condition=models.Q(status="submitted"),
                name="users_unique_pending_invitation_email",
            ),
        ]

    def __str__(self) -> str:
        return f"Invitation({self.email})"