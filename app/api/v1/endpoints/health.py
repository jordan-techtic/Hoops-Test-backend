"""Health check endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["Health"])
_health_service = HealthService()


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service health check",
    description=(
        "Returns API and database connectivity status. Used by load balancers "
        "and deployment pipelines. Does not require authentication."
    ),
    responses={
        200: {
            "description": "Service is healthy and database is reachable",
            "content": {
                "application/json": {
                    "example": {
                        "status": "ok",
                        "database": "connected",
                        "message": "API is operational",
                    }
                }
            },
        },
        500: {
            "description": "Service unhealthy (database unreachable)",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Internal server error",
                            "code": "INTERNAL_ERROR",
                        }
                    }
                }
            },
        },
    },
)
async def health_check(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> HealthResponse:
    """
    Check application and database health.

    Args:
        session: Injected async database session.

    Returns:
        HealthResponse with status fields.
    """
    result = await _health_service.check_health(session)
    return HealthResponse(**result)