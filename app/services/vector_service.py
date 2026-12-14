"""Business logic for super-admin vector configurations."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions.http import NotFoundException
from app.models.vector import Vector
from app.repositories.vector_repository import VectorRepository
from app.schemas.pagination import PaginationParams, build_paginated_data
from app.schemas.vector import (
    VectorCreateRequest,
    VectorDataSchema,
    VectorItemResponse,
    VectorListData,
    VectorMutationData,
    VectorUpdateRequest,
)


class VectorService:
    """CRUD operations for court vector graphics."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with a database session."""
        self._repo = VectorRepository(session)

    @staticmethod
    def _to_item(vector: Vector) -> VectorItemResponse:
        """Map ORM model to API response schema."""
        return VectorItemResponse(
            id=vector.id,
            vector_data=VectorDataSchema.model_validate(vector.vector_data),
            description=vector.description,
            link=vector.link,
            name=vector.name,
            status=vector.status,
            created_at=vector.created_at,
            updated_at=vector.updated_at,
        )

    async def list_vectors(self, params: PaginationParams) -> VectorListData:
        """
        List vector configurations with pagination and optional search.

        Args:
            params: Pagination and filter parameters.

        Returns:
            Paginated vector list data.
        """
        total = await self._repo.count(params.search)
        rows = await self._repo.list(params)
        items = [self._to_item(row) for row in rows]
        paginated = build_paginated_data(items, total, params.page, params.limit)
        return VectorListData(**paginated.model_dump())

    async def create_vector(self, body: VectorCreateRequest) -> VectorMutationData:
        """
        Create a vector configuration.

        Args:
            body: Validated create request.

        Returns:
            Mutation summary with new id.
        """
        entity = Vector(
            name=body.name,
            description=body.description,
            link=body.link,
            vector_data=body.vector_data.model_dump(),
            status="active",
        )
        saved = await self._repo.create(entity)
        return VectorMutationData(
            id=saved.id,
            status=saved.status,
            link=saved.link,
            description=saved.description,
        )

    async def update_vector(
        self,
        vector_id: uuid.UUID,
        body: VectorUpdateRequest,
    ) -> VectorMutationData:
        """
        Update an existing vector configuration.

        Args:
            vector_id: Target id.
            body: Update payload.

        Returns:
            Mutation summary.

        Raises:
            NotFoundException: When the vector does not exist.
        """
        entity = await self._repo.get_by_id(vector_id)
        if entity is None:
            raise NotFoundException("Vector configuration not found")
        entity.vector_data = body.vector_data.model_dump()
        if body.name is not None:
            entity.name = body.name
        if body.description is not None:
            entity.description = body.description
        if body.link is not None:
            entity.link = body.link
        if body.status is not None:
            entity.status = body.status
        saved = await self._repo.update(entity)
        return VectorMutationData(
            id=saved.id,
            status=saved.status,
            link=saved.link,
            description=saved.description,
        )

    async def delete_vector(self, vector_id: uuid.UUID) -> None:
        """
        Delete a vector configuration.

        Args:
            vector_id: Target id.

        Raises:
            NotFoundException: When the vector does not exist.
        """
        entity = await self._repo.get_by_id(vector_id)
        if entity is None:
            raise NotFoundException("Vector configuration not found")
        await self._repo.delete(entity)