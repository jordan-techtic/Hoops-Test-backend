"""Business logic for super-admin diagram color options."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions.http import ConflictException, NotFoundException
from app.models.color import DiagramColor
from app.repositories.color_repository import ColorRepository
from app.schemas.color import (
    ColorCreateRequest,
    ColorItemResponse,
    ColorListData,
    ColorMutationData,
    ColorUpdateRequest,
    build_color_list_data,
)
from app.schemas.pagination import PaginationParams


class ColorService:
    """CRUD operations for diagram color options."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with a database session."""
        self._repo = ColorRepository(session)

    @staticmethod
    def _to_item(color: DiagramColor) -> ColorItemResponse:
        """Map ORM model to API response schema."""
        return ColorItemResponse(
            id=color.id,
            color_name=color.color_name,
            color_value=color.color_value,
            description=f"{color.color_name} diagram color",
            link=None,
            status="active",
        )

    async def list_colors(self, params: PaginationParams) -> ColorListData:
        """
        List diagram color options with pagination and optional search.

        Args:
            params: Pagination and filter parameters.

        Returns:
            Paginated color list data including `colors` array.
        """
        total = await self._repo.count(params.search)
        rows = await self._repo.list(params)
        items = [self._to_item(row) for row in rows]
        return build_color_list_data(items, total, params.page, params.limit)

    async def create_color(self, body: ColorCreateRequest) -> ColorMutationData:
        """
        Create a diagram color option.

        Args:
            body: Validated create request.

        Returns:
            Mutation summary with new id.

        Raises:
            ConflictException: When color_name already exists.
        """
        existing = await self._repo.get_by_name(body.color_name)
        if existing is not None:
            raise ConflictException("A color option with this name already exists")

        entity = DiagramColor(
            color_name=body.color_name,
            color_value=body.color_value,
        )
        try:
            saved = await self._repo.create(entity)
        except IntegrityError as exc:
            raise ConflictException("A color option with this name already exists") from exc

        return ColorMutationData(
            id=saved.id,
            description=f"{saved.color_name} diagram color",
            link=None,
            status="active",
        )

    async def update_color(self, color_id: uuid.UUID, body: ColorUpdateRequest) -> ColorMutationData:
        """
        Update an existing diagram color option.

        Args:
            color_id: Resource identifier.
            body: Partial update fields.

        Returns:
            Mutation summary with id.

        Raises:
            NotFoundException: When id does not exist.
            ConflictException: When color_name conflicts with another row.
        """
        color = await self._repo.get_by_id(color_id)
        if color is None:
            raise NotFoundException("Diagram color option not found")

        if body.color_name is not None and body.color_name != color.color_name:
            duplicate = await self._repo.get_by_name(body.color_name)
            if duplicate is not None and duplicate.id != color_id:
                raise ConflictException("A color option with this name already exists")
            color.color_name = body.color_name

        if body.color_value is not None:
            color.color_value = body.color_value

        try:
            saved = await self._repo.update(color)
        except IntegrityError as exc:
            raise ConflictException("A color option with this name already exists") from exc

        return ColorMutationData(
            id=saved.id,
            description=f"{saved.color_name} diagram color",
            link=None,
            status="active",
        )

    async def delete_color(self, color_id: uuid.UUID) -> None:
        """
        Delete a diagram color option.

        Args:
            color_id: Resource identifier.

        Raises:
            NotFoundException: When id does not exist.
        """
        color = await self._repo.get_by_id(color_id)
        if color is None:
            raise NotFoundException("Diagram color option not found")
        await self._repo.delete(color)