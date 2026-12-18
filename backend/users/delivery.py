import logging

from users.models import UserInvitation

logger = logging.getLogger(__name__)


class InvitationDeliveryError(Exception):
    pass


def submit_invitation_delivery(invitation: UserInvitation) -> None:
    """Deliver a submitted invitation through the configured backend."""
    from django.conf import settings
    from django.utils.module_loading import import_string

    backend_path = settings.INVITATION_DELIVERY["BACKEND"]
    backend = import_string(backend_path)()
    backend.send(invitation)


class LoggingInvitationDelivery:
    """Default delivery backend that records submission without sending mail."""

    def send(self, invitation: UserInvitation) -> None:
        logger.info(
            "Invitation submitted for delivery: id=%s email=%s",
            invitation.pk,
            invitation.email,
        )