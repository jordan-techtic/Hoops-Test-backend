"""Health check API routes."""

from fastapi import APIRouter, status

from app.core.config import get_settings
from app.schemas.common import ErrorResponse
from app.schemas.health import HealthSuccessResponse, build_health_data

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthSuccessResponse,
    status_code=status.HTTP_200_OK,
    operation_id="getApiV1Health",
    summary="API v1 health check",
    description=(
        "Returns service availability for monitors and load balancers. "
        "Public endpoint — does not require authentication."
    ),
    responses={
        200: {
            "description": "Service is healthy",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "message": "OK",
                        "data": {"status": "ok", "environment": "development"},
                    }
                }
            },
        },
        500: {
            "description": "Unexpected server error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "success": False,
                        "message": "An unexpected error occurred.",
                        "detail": "An unexpected error occurred.",
                        "error": {"code": "INTERNAL_ERROR", "details": None},
                    }
                }
            },
        },
    },
)
def api_v1_health_check() -> HealthSuccessResponse:
    """Versioned liveness probe under /api/v1."""
    settings = get_settings()
    return HealthSuccessResponse(
        message="OK",
        data=build_health_data(environment=settings.environment),
    )