"""Unit tests for coach service."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.exceptions.http import NotFoundError
from app.models.coach import Coach
from app.schemas.coach import CoachStatus, CoachStatusPatchRequest, CoachUpdateRequest
from app.services.coach_service import CoachService


@pytest.mark.asyncio
async def test_list_invalid_sort_raises_value_error() -> None:
    repo = MagicMock()
    service = CoachService(repo)
    with pytest.raises(ValueError):
        await service.list_coaches(
            page=1,
            limit=20,
            search=None,
            status=None,
            sort="invalid_field:asc",
        )


@pytest.mark.asyncio
async def test_set_status_updates_row() -> None:
    coach = Coach(
        id=uuid4(),
        name="A",
        email="a@b.com",
        organisation="Org",
        team="T",
        status="active",
    )
    repo = MagicMock()
    repo.get_by_id = AsyncMock(return_value=coach)
    repo.save = AsyncMock(return_value=coach)
    service = CoachService(repo)
    result = await service.set_status(
        coach.id,
        CoachStatusPatchRequest(status=CoachStatus.INACTIVE),
    )
    assert result.status == "inactive"


@pytest.mark.asyncio
async def test_update_not_found() -> None:
    repo = MagicMock()
    repo.get_by_id = AsyncMock(return_value=None)
    service = CoachService(repo)
    with pytest.raises(NotFoundError):
        await service.update_coach(uuid4(), CoachUpdateRequest(name="X"))