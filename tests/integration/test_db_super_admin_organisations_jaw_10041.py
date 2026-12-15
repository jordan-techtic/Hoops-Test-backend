"""DB-backed Super Admin organisation integration tests (JAW-10041)."""

from uuid import uuid4

import pytest

ORG_CREATE_JSON = {
    "name": "Example Organisation",
    "contact_name": "John Doe",
    "email": "contact@example.com",
    "phone_number": "123-456-7890",
    "address": "123 Example Street",
    "subscription_type": "premium",
}


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_list_organisations_200(async_client_db, super_admin_headers) -> None:
    """JAW-10041: GET list returns paginated organisations."""
    create = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json=ORG_CREATE_JSON,
    )
    assert create.status_code == 201
    response = await async_client_db.get(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] >= 1
    assert data["limit"] == 20
    assert "organisations" in data


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_create_organisation_201(async_client_db, super_admin_headers) -> None:
    """JAW-10041: POST creates organisation with required fields."""
    response = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json=ORG_CREATE_JSON,
    )
    assert response.status_code == 201
    body = response.json()["data"]
    assert body["email"] == ORG_CREATE_JSON["email"]
    assert body["phone"] == ORG_CREATE_JSON["phone_number"]


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_update_organisation_200(async_client_db, super_admin_headers) -> None:
    """JAW-10041: PUT updates organisation details."""
    created = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json={**ORG_CREATE_JSON, "name": "Org To Update"},
    )
    org_id = created.json()["data"]["id"]
    response = await async_client_db.put(
        f"/api/v1/super-admin/organisations/{org_id}",
        headers=super_admin_headers,
        json={"name": "Updated Organisation", "contact_name": "Jane Doe"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Updated Organisation"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_patch_status_toggle_200(async_client_db, super_admin_headers) -> None:
    """JAW-10041: PATCH status activates/deactivates organisation."""
    created = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json={**ORG_CREATE_JSON, "name": "Toggle Org"},
    )
    org_id = created.json()["data"]["id"]
    deactivate = await async_client_db.patch(
        f"/api/v1/super-admin/organisations/{org_id}/status",
        headers=super_admin_headers,
        json={"active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["data"]["status"] == "inactive"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_delete_organisation_204(async_client_db, super_admin_headers) -> None:
    """JAW-10041: DELETE permanently removes organisation."""
    created = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json={**ORG_CREATE_JSON, "name": "Delete Me Org"},
    )
    org_id = created.json()["data"]["id"]
    response = await async_client_db.delete(
        f"/api/v1/super-admin/organisations/{org_id}",
        headers=super_admin_headers,
    )
    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_validation_422(async_client_db, super_admin_headers) -> None:
    """JAW-10041: Invalid payloads return 422 with detail."""
    response = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json={**ORG_CREATE_JSON, "email": "bad", "phone_number": "x"},
    )
    assert response.status_code == 422
    assert response.json().get("detail") == "Invalid input"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_unauthenticated_401(async_client_db) -> None:
    """JAW-10041: Missing token returns 401."""
    response = await async_client_db.get("/api/v1/super-admin/organisations")
    assert response.status_code == 401
    assert response.json().get("detail")


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_forbidden_403(async_client_db, regular_user_headers) -> None:
    """JAW-10041: Non super-admin receives 403."""
    response = await async_client_db.get(
        "/api/v1/super-admin/organisations",
        headers=regular_user_headers,
    )
    assert response.status_code == 403
    assert response.json().get("detail")


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_not_found_404(async_client_db, super_admin_headers) -> None:
    """JAW-10041: Unknown organisation id returns 404."""
    response = await async_client_db.put(
        f"/api/v1/super-admin/organisations/{uuid4()}",
        headers=super_admin_headers,
        json={"name": "Missing"},
    )
    assert response.status_code == 404
    assert response.json().get("detail")


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_duplicate_name_conflict(async_client_db, super_admin_headers) -> None:
    """Data integrity: duplicate organisation names return 409 conflict."""
    payload = {**ORG_CREATE_JSON, "name": "Unique Org Name"}
    first = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json=payload,
    )
    assert first.status_code == 201
    second = await async_client_db.post(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        json=payload,
    )
    assert second.status_code == 409


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10041_pagination_limits_and_empty_page(async_client_db, super_admin_headers) -> None:
    """Pagination: invalid limit 422, page past end returns empty items with stable total."""
    for idx in range(25):
        await async_client_db.post(
            "/api/v1/super-admin/organisations",
            headers=super_admin_headers,
            json={**ORG_CREATE_JSON, "name": f"Paged Org {idx:02d}", "email": f"org{idx}@example.com"},
        )
    bad_limit = await async_client_db.get(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        params={"limit": 101},
    )
    assert bad_limit.status_code == 422
    page_end = await async_client_db.get(
        "/api/v1/super-admin/organisations",
        headers=super_admin_headers,
        params={"page": 999, "limit": 20},
    )
    assert page_end.status_code == 200
    data = page_end.json()["data"]
    assert data["items"] == []
    assert data["total"] >= 25
