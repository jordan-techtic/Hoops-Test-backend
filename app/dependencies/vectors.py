"""Dependencies for vector endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.vector_service import VectorService


async def get_vector_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> VectorService:
    """
    Provide a VectorService bound to the request-scoped database session.

    Args:
        session: Async SQLAlchemy session.

    Returns:
        VectorService instance.
    """
    return VectorService(session)