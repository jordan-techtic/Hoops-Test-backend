"""Dependencies for notification-system billing email routes."""

from app.services.billing_email_dispatch_service import BillingEmailDispatchService


def get_billing_email_dispatch_service() -> BillingEmailDispatchService:
    """Provide a billing email dispatch service instance."""
    return BillingEmailDispatchService()