"""Integration tests for Super Admin coach endpoints."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.security import create_access_token
from app.dependencies.coach import get_coach_service
from app.exceptions.http import NotFoundError
from app.schemas.coach import CoachListData, CoachResponse


@pytest.fixture
def coach_id():
    return uuid4()


@pytest.fixture
def sample_coach(coach_id):
    return CoachResponse(
        id=coach_id,
        name="John Doe",
        email="john.doe@example.com",
        organisation="Example Org",
        team="Team A",
        status="active",
        phone_number="123-456-7890",
        phone="123-456-7890",
        address="123 Example Street",
        description="Example Org — Team A",
    )


@pytest.fixture
def mock_coach_service(sample_coach):
    service = MagicMock()
    service.list_coaches = AsyncMock(
        return_value=CoachListData(
            coaches=[sample_coach],
            items=[sample_coach],
            total=1,
            page=1,
            limit=20,
            total_pages=1,
            has_next=False,
            has_previous=False,
        ),
    )
    service.update_coach = AsyncMock(return_value=sample_coach)
    service.set_status = AsyncMock(return_value=sample_coach)
    return service


def _super_admin_token() -> str:
    return create_access_token("super-admin-user", role="super-admin")


def _coach_user_token() -> str:
    return create_access_token("coach-user", role="coach")


@pytest.mark.asyncio
async def test_list_coaches_200(async_client, test_app, mock_coach_service) -> None:
    test_app.dependency_overrides[get_coach_service] = lambda: mock_coach_service
    response = await async_client.get(
        "/api/v1/super-admin/coaches",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["coaches"][0]["name"] == "John Doe"
    assert "description" in body["data"]["coaches"][0]
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_coaches_page_past_end(async_client, test_app, mock_coach_service) -> None:
    mock_coach_service.list_coaches = AsyncMock(
        return_value=CoachListData(
            coaches=[],
            items=[],
            total=5,
            page=99,
            limit=20,
            total_pages=1,
            has_next=False,
            has_previous=True,
        ),
    )
    test_app.dependency_overrides[get_coach_service] = lambda: mock_coach_service
    response = await async_client.get(
        "/api/v1/super-admin/coaches?page=99",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["total"] == 5
    assert body["data"]["items"] == []
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_update_coach_200(async_client, test_app, mock_coach_service, coach_id) -> None:
    test_app.dependency_overrides[get_coach_service] = lambda: mock_coach_service
    response = await async_client.put(
        f"/api/v1/super-admin/coaches/{coach_id}",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"name": "Updated", "team": "Team B"},
    )
    assert response.status_code == 200
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_patch_status_200(async_client, test_app, mock_coach_service, coach_id) -> None:
    test_app.dependency_overrides[get_coach_service] = lambda: mock_coach_service
    response = await async_client.patch(
        f"/api/v1/super-admin/coaches/{coach_id}/status",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"status": "removed"},
    )
    assert response.status_code == 200
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_unauthenticated_401(async_client) -> None:
    response = await async_client.get("/api/v1/super-admin/coaches")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_forbidden_403(async_client) -> None:
    response = await async_client.get(
        "/api/v1/super-admin/coaches",
        headers={"Authorization": f"Bearer {_coach_user_token()}"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_validation_422(async_client, test_app, mock_coach_service, coach_id) -> None:
    test_app.dependency_overrides[get_coach_service] = lambda: mock_coach_service
    response = await async_client.put(
        f"/api/v1/super-admin/coaches/{coach_id}",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"email": "not-an-email"},
    )
    assert response.status_code == 422
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_invalid_limit_422(async_client, test_app, mock_coach_service) -> None:
    test_app.dependency_overrides[get_coach_service] = lambda: mock_coach_service
    response = await async_client.get(
        "/api/v1/super-admin/coaches?limit=101",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
    )
    assert response.status_code == 422
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_not_found_404(async_client, test_app, coach_id) -> None:
    service = MagicMock()
    service.update_coach = AsyncMock(side_effect=NotFoundError("Coach not found."))
    test_app.dependency_overrides[get_coach_service] = lambda: service
    response = await async_client.put(
        f"/api/v1/super-admin/coaches/{coach_id}",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"name": "Missing"},
    )
    assert response.status_code == 404
    test_app.dependency_overrides.clear()