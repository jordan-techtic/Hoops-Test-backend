"""Health check business logic."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import verify_database_connectivity


class HealthService:
    """Encapsulates health probe logic."""

    async def check_health(self, session: AsyncSession) -> dict[str, str]:
        """
        Verify API and database health.

        Args:
            session: Async database session.

        Returns:
            Dict with status, database, and message keys.

        Raises:
            Exception: Propagates database errors to the global handler.
        """
        await verify_database_connectivity(session)
        return {
            "status": "ok",
            "database": "connected",
            "message": "API is operational",
            "image": settings.health_status_image_url,
        }