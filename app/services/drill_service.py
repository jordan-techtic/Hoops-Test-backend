"""Business logic for super-admin Diagram op-1 drill builder."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.exceptions.http import NotFoundException
from app.models.drill import Drill
from app.repositories.drill_repository import DrillRepository
from app.schemas.drill import (
    CourtSettingsSchema,
    DiagramViewSchema,
    DrillCreateRequest,
    DrillItemResponse,
    DrillListData,
    DrillMutationData,
    DrillUpdateRequest,
    PlayerPositionSchema,
    build_drill_list_data,
)
from app.schemas.pagination import PaginationParams
from app.services.drill_notification_service import DrillNotificationService

DIAGRAM_OP1_LINK = "/super-admin/diagram-op-1"


class DrillService:
    """Create, list, update, and delete drills with optional SendGrid notifications."""

    def __init__(
        self,
        session: AsyncSession,
        notifications: DrillNotificationService | None = None,
    ) -> None:
        """Initialize with database session and notification adapter."""
        self._repo = DrillRepository(session)
        self._notifications = notifications or DrillNotificationService()

    @staticmethod
    def _image_url(drill: Drill) -> str | None:
        """Resolve half-court image URL from stored settings or environment."""
        stored = drill.court_settings.get("image") if drill.court_settings else None
        if isinstance(stored, str) and stored.strip():
            return stored.strip()
        return settings.diagram_op1_half_court_image_url

    @classmethod
    def _mutation_data(cls, drill: Drill, *, message: str | None = None) -> DrillMutationData:
        """Map a drill entity to the API mutation payload."""
        summary = drill.description or f"{drill.drill_name} drill configuration"
        return DrillMutationData(
            id=drill.id,
            description=summary,
            message=message or "Drill saved to Diagram op-1",
            image=cls._image_url(drill),
            link=DIAGRAM_OP1_LINK,
            status="active",
        )

    @classmethod
    def _item_response(cls, drill: Drill) -> DrillItemResponse:
        """Map a drill entity to a list row."""
        return DrillItemResponse(
            id=drill.id,
            name=drill.drill_name,
            description=drill.description,
            image=cls._image_url(drill),
            message="Diagram op-1 drill ready to edit",
            link=DIAGRAM_OP1_LINK,
            status="active",
        )

    @staticmethod
    def _positions_payload(body: list[PlayerPositionSchema]) -> list[dict]:
        """Serialize player positions for JSONB storage."""
        return [item.model_dump(mode="json") for item in body]

    @staticmethod
    def _build_court_settings(
        court_settings: CourtSettingsSchema | None,
        diagram_view: DiagramViewSchema | None,
    ) -> dict:
        """Merge court, zoom, and full-view settings for persistence."""
        base = (court_settings or CourtSettingsSchema()).model_dump()
        view = diagram_view or DiagramViewSchema()
        base["zoom_level"] = view.zoom_level
        base["full_view"] = view.full_view
        image_url = settings.diagram_op1_half_court_image_url
        if image_url:
            base["image"] = image_url
        return base

    @staticmethod
    def _apply_diagram_view(
        court_settings: dict,
        diagram_view: DiagramViewSchema | None,
    ) -> dict:
        """Update zoom/full_view keys on existing court settings."""
        updated = dict(court_settings)
        if diagram_view is None:
            return updated
        updated["zoom_level"] = diagram_view.zoom_level
        updated["full_view"] = diagram_view.full_view
        return updated

    async def list_drills(self, params: PaginationParams) -> DrillListData:
        """
        List drills with pagination and optional search.

        Args:
            params: Pagination and filter parameters.

        Returns:
            Paginated drill list including ``drills`` for mobile clients.
        """
        total = await self._repo.count(params.search)
        rows = await self._repo.list_paginated(params)
        items = [self._item_response(row) for row in rows]
        return build_drill_list_data(items, total, params.page, params.limit)

    async def create_drill(self, body: DrillCreateRequest) -> DrillMutationData:
        """
        Create a drill for Diagram op-1.

        Args:
            body: Validated create request.

        Returns:
            Mutation summary with new id.
        """
        entity = Drill(
            drill_name=body.name,
            description=body.description,
            court_settings=self._build_court_settings(body.court_settings, body.diagram_view),
            player_positions=self._positions_payload(body.player_positions),
        )
        saved = await self._repo.create(entity)
        return self._mutation_data(saved, message="Drill created for Diagram op-1")

    async def update_drill(self, drill_id: uuid.UUID, body: DrillUpdateRequest) -> DrillMutationData:
        """
        Update a drill and send update notification via SendGrid when configured.

        Args:
            drill_id: Resource identifier.
            body: Update payload including name and description.

        Returns:
            Mutation summary.

        Raises:
            NotFoundException: When drill id does not exist.
        """
        drill = await self._repo.get_by_id(drill_id)
        if drill is None:
            raise NotFoundException("Drill not found")

        drill.drill_name = body.name
        drill.description = body.description
        if body.court_settings is not None:
            drill.court_settings = self._build_court_settings(
                body.court_settings,
                body.diagram_view,
            )
        elif body.diagram_view is not None:
            drill.court_settings = self._apply_diagram_view(
                drill.court_settings,
                body.diagram_view,
            )
        if body.player_positions is not None:
            drill.player_positions = self._positions_payload(body.player_positions)

        saved = await self._repo.update(drill)
        await self._notifications.notify_drill_change(
            drill_id=saved.id,
            drill_name=saved.drill_name,
            event="updated",
        )
        return self._mutation_data(saved, message="Drill updated on Diagram op-1")

    async def delete_drill(self, drill_id: uuid.UUID) -> None:
        """
        Delete a drill.

        Args:
            drill_id: Resource identifier.

        Raises:
            NotFoundException: When drill id does not exist.
        """
        drill = await self._repo.get_by_id(drill_id)
        if drill is None:
            raise NotFoundException("Drill not found")
        await self._repo.delete(drill)