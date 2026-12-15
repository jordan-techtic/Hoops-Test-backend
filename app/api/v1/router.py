"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    super_admin_coaches,
    super_admin_organisations,
    system_sendgrid,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(system_sendgrid.router)
api_v1_router.include_router(super_admin_organisations.router)
api_v1_router.include_router(super_admin_coaches.router)