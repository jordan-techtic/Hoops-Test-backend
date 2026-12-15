"""Coach business logic for Super Admin."""

from __future__ import annotations

import uuid
from typing import Literal

from app.exceptions.http import NotFoundError
from app.models.coach import Coach
from app.repositories.coach_repository import CoachRepository
from app.schemas.coach import (
    CoachListData,
    CoachResponse,
    CoachSortField,
    CoachStatus,
    CoachStatusPatchRequest,
    CoachUpdateRequest,
)
from app.schemas.pagination import PaginationMeta

SortDirection = Literal["asc", "desc"]


class CoachService:
    """Super Admin coach management use cases."""

    def __init__(self, repository: CoachRepository) -> None:
        """Inject coach repository."""
        self._repository = repository

    @staticmethod
    def _to_response(coach: Coach) -> CoachResponse:
        """Map ORM model to API response."""
        description = f"{coach.organisation} — {coach.team}"
        phone_number = coach.phone_number or ""
        return CoachResponse(
            id=coach.id,
            name=coach.name,
            email=coach.email,
            organisation=coach.organisation,
            team=coach.team,
            status=coach.status,
            phone_number=phone_number,
            phone=phone_number,
            address=coach.address or "",
            description=description,
        )

    @staticmethod
    def _parse_sort(sort: str | None) -> tuple[CoachSortField, SortDirection]:
        """Parse sort query param field:direction with allow-list enforcement."""
        if not sort or not sort.strip():
            return CoachSortField.CREATED_AT, "desc"
        if ":" in sort:
            field_part, direction_part = sort.split(":", 1)
            direction: SortDirection = "desc" if direction_part.lower() == "desc" else "asc"
        else:
            field_part = sort
            direction = "asc"
        try:
            field = CoachSortField(field_part.strip().lower())
        except ValueError as exc:
            raise ValueError("Invalid sort field.") from exc
        return field, direction

    async def list_coaches(
        self,
        *,
        page: int,
        limit: int,
        search: str | None,
        status: str | None,
        sort: str | None,
    ) -> CoachListData:
        """Return a paginated coach collection."""
        sort_field, sort_direction = self._parse_sort(sort)
        if status and status not in {item.value for item in CoachStatus}:
            raise ValueError("Invalid status filter.")
        total = await self._repository.count(search=search, status=status)
        rows = await self._repository.list_page(
            page=page,
            limit=limit,
            search=search,
            status=status,
            sort_field=sort_field,
            sort_direction=sort_direction,
        )
        coaches = [self._to_response(row) for row in rows]
        meta = PaginationMeta.from_totals(total=total, page=page, limit=limit)
        return CoachListData(
            coaches=coaches,
            items=coaches,
            total=meta.total,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )

    async def update_coach(
        self,
        coach_id: uuid.UUID,
        payload: CoachUpdateRequest,
    ) -> CoachResponse:
        """Update coach profile fields."""
        coach = await self._get_or_404(coach_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return self._to_response(coach)
        if "email" in updates and updates["email"] is not None:
            updates["email"] = str(updates["email"]).lower()
        if "name" in updates and isinstance(updates["name"], str):
            updates["name"] = updates["name"].strip()
        if "team" in updates and isinstance(updates["team"], str):
            updates["team"] = updates["team"].strip()
        if "address" in updates and isinstance(updates["address"], str):
            updates["address"] = updates["address"].strip()
        for field, value in updates.items():
            setattr(coach, field, value)
        saved = await self._repository.save(coach)
        return self._to_response(saved)

    async def set_status(
        self,
        coach_id: uuid.UUID,
        payload: CoachStatusPatchRequest,
    ) -> CoachResponse:
        """Set coach access status."""
        coach = await self._get_or_404(coach_id)
        coach.status = payload.status.value
        saved = await self._repository.save(coach)
        return self._to_response(saved)

    async def _get_or_404(self, coach_id: uuid.UUID) -> Coach:
        """Load coach or raise NotFoundError."""
        coach = await self._repository.get_by_id(coach_id)
        if coach is None:
            raise NotFoundError("Coach not found.")
        return coach