"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    audit_system_subscription_changes,
    billing_management_stripe,
    health,
    notification_system_sendgrid_billing,
    payment_processing_stripe,
    super_admin_audit_logs,
    super_admin_colors,
    super_admin_drills,
    super_admin_session,
    super_admin_vectors,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(audit_system_subscription_changes.router)
api_router.include_router(billing_management_stripe.router)
api_router.include_router(notification_system_sendgrid_billing.router)
api_router.include_router(payment_processing_stripe.router)
api_router.include_router(super_admin_audit_logs.router)
api_router.include_router(super_admin_vectors.router)
api_router.include_router(super_admin_colors.router)
api_router.include_router(super_admin_drills.router)
api_router.include_router(super_admin_session.router)