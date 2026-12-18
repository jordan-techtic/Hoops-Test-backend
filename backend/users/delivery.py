import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils.module_loading import import_string

from users.models import UserInvitation

logger = logging.getLogger(__name__)


class InvitationDeliveryError(Exception):
    pass


def submit_invitation_delivery(invitation: UserInvitation) -> None:
    """Deliver a submitted invitation through the configured backend."""
    backend_path = settings.INVITATION_DELIVERY["BACKEND"]
    backend = import_string(backend_path)()
    backend.send(invitation)


def _inviter_name(invitation: UserInvitation) -> str:
    inviter = invitation.invited_by
    if inviter is None:
        return "A team manager"
    return inviter.get_full_name() or inviter.get_username()


class EmailInvitationDelivery:
    """Sends the invitation email with Django's configured EMAIL_BACKEND."""

    subject = "You have been invited to Hoops"

    def build_message(self, invitation: UserInvitation) -> str:
        return (
            f"Hello,\n\n"
            f"{_inviter_name(invitation)} has invited you to join Hoops as a team member.\n\n"
            f"An administrator will finish setting up your account and send you your sign-in "
            f"details. Once you have them, sign in at {settings.FRONTEND_ORIGIN}.\n\n"
            f"If you were not expecting this invitation, you can ignore this email.\n"
        )

    def send(self, invitation: UserInvitation) -> None:
        try:
            send_mail(
                subject=self.subject,
                message=self.build_message(invitation),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[invitation.email],
                fail_silently=False,
            )
        except Exception as exc:
            raise InvitationDeliveryError(
                f"Invitation email could not be sent (invitation id={invitation.pk})."
            ) from exc
        logger.info("Invitation email sent: id=%s", invitation.pk)


class LoggingInvitationDelivery:
    """Records the submission without sending mail (no recipient address is logged)."""

    def send(self, invitation: UserInvitation) -> None:
        logger.info("Invitation submitted for delivery: id=%s", invitation.pk)
