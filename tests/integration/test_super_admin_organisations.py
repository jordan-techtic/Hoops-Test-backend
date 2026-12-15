"""Integration tests for Super Admin organisation endpoints."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.security import create_access_token
from app.dependencies.organisation import get_organisation_service
from app.exceptions.http import NotFoundError
from app.schemas.organisation import (
    OrganisationListData,
    OrganisationResponse,
    SubscriptionType,
)


@pytest.fixture
def organisation_id():
    """Sample organisation UUID."""
    return uuid4()


@pytest.fixture
def sample_organisation(organisation_id):
    """Sample organisation response object."""
    return OrganisationResponse(
        id=organisation_id,
        name="Example Organisation",
        contact_name="John Doe",
        email="contact@example.com",
        phone_number="123-456-7890",
        phone="123-456-7890",
        address="123 Example Street",
        subscription_type=SubscriptionType.PREMIUM.value,
        active=True,
        status="active",
        description="John Doe — 123 Example Street",
    )


@pytest.fixture
def mock_organisation_service(sample_organisation, organisation_id):
    """Mocked organisation service."""
    service = MagicMock()
    service.list_organisations = AsyncMock(
        return_value=OrganisationListData(
            organisations=[sample_organisation],
            items=[sample_organisation],
            total=1,
            page=1,
            limit=20,
            total_pages=1,
            has_next=False,
            has_previous=False,
        ),
    )
    service.create_organisation = AsyncMock(return_value=sample_organisation)
    service.update_organisation = AsyncMock(return_value=sample_organisation)
    service.set_status = AsyncMock(return_value=sample_organisation)
    service.delete_organisation = AsyncMock(return_value=None)
    return service


def _super_admin_token() -> str:
    return create_access_token("super-admin-user", role="super-admin")


def _coach_token() -> str:
    return create_access_token("coach-user", role="coach")


@pytest.mark.asyncio
async def test_list_organisations_200(
    async_client,
    test_app,
    mock_organisation_service,
) -> None:
    """GET /api/v1/super-admin/organisations returns 200 for super-admin."""
    test_app.dependency_overrides[get_organisation_service] = lambda: mock_organisation_service
    response = await async_client.get(
        "/api/v1/super-admin/organisations",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["total"] == 1
    assert len(body["data"]["organisations"]) == 1
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_create_organisation_201(
    async_client,
    test_app,
    mock_organisation_service,
) -> None:
    """POST creates organisation with 201."""
    test_app.dependency_overrides[get_organisation_service] = lambda: mock_organisation_service
    response = await async_client.post(
        "/api/v1/super-admin/organisations",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={
            "name": "Example Organisation",
            "contact_name": "John Doe",
            "email": "contact@example.com",
            "phone_number": "123-456-7890",
            "address": "123 Example Street",
            "subscription_type": "premium",
        },
    )
    assert response.status_code == 201
    assert response.json()["success"] is True
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_update_organisation_200(
    async_client,
    test_app,
    mock_organisation_service,
    organisation_id,
) -> None:
    """PUT updates organisation."""
    test_app.dependency_overrides[get_organisation_service] = lambda: mock_organisation_service
    response = await async_client.put(
        f"/api/v1/super-admin/organisations/{organisation_id}",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"name": "Updated Name"},
    )
    assert response.status_code == 200
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_patch_status_200(
    async_client,
    test_app,
    mock_organisation_service,
    organisation_id,
) -> None:
    """PATCH status toggles organisation."""
    test_app.dependency_overrides[get_organisation_service] = lambda: mock_organisation_service
    response = await async_client.patch(
        f"/api/v1/super-admin/organisations/{organisation_id}/status",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"active": False},
    )
    assert response.status_code == 200
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_delete_organisation_204(
    async_client,
    test_app,
    mock_organisation_service,
    organisation_id,
) -> None:
    """DELETE returns 204 without body."""
    test_app.dependency_overrides[get_organisation_service] = lambda: mock_organisation_service
    response = await async_client.delete(
        f"/api/v1/super-admin/organisations/{organisation_id}",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
    )
    assert response.status_code == 204
    assert response.content == b""
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_unauthenticated_401(async_client) -> None:
    """Missing token returns 401."""
    response = await async_client.get("/api/v1/super-admin/organisations")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_forbidden_403_for_non_super_admin(async_client) -> None:
    """Non super-admin role receives 403."""
    response = await async_client.get(
        "/api/v1/super-admin/organisations",
        headers={"Authorization": f"Bearer {_coach_token()}"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_validation_422(async_client, test_app, mock_organisation_service) -> None:
    """Invalid payload returns 422 with field errors."""
    test_app.dependency_overrides[get_organisation_service] = lambda: mock_organisation_service
    response = await async_client.post(
        "/api/v1/super-admin/organisations",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={
            "name": "",
            "contact_name": "John",
            "email": "bad-email",
            "phone_number": "x",
            "address": "Addr",
            "subscription_type": "premium",
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    test_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_not_found_404(async_client, test_app, organisation_id) -> None:
    """Missing organisation id returns 404."""
    service = MagicMock()
    service.update_organisation = AsyncMock(side_effect=NotFoundError("Organisation not found."))
    test_app.dependency_overrides[get_organisation_service] = lambda: service
    response = await async_client.put(
        f"/api/v1/super-admin/organisations/{organisation_id}",
        headers={"Authorization": f"Bearer {_super_admin_token()}"},
        json={"name": "Nope"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    test_app.dependency_overrides.clear()