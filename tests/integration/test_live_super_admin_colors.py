"""Live-database integration tests for super-admin colors (JAW-9997)."""

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.asyncio


def test_jaw9997_list_colors_200(live_client: TestClient, admin_headers: dict) -> None:
    """GET /super-admin/colors returns 200 success envelope."""
    response = live_client.get("/api/v1/super-admin/colors", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert "colors" in data
    assert data["page"] == 1
    assert data["limit"] == 20


def test_jaw9997_create_color_201(
    live_client: TestClient,
    admin_headers: dict,
    sample_color_body: dict,
) -> None:
    """POST creates color and returns 201."""
    response = live_client.post(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        json=sample_color_body,
    )
    assert response.status_code == 201
    assert response.json()["success"] is True


def test_jaw9997_duplicate_name_409(
    live_client: TestClient,
    admin_headers: dict,
    sample_color_body: dict,
) -> None:
    """Duplicate color_name yields 409."""
    live_client.post(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        json=sample_color_body,
    )
    dup = live_client.post(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        json=sample_color_body,
    )
    assert dup.status_code == 409
    assert dup.json()["detail"]["code"] == "CONFLICT"


def test_jaw9997_invalid_hex_422(live_client: TestClient, admin_headers: dict) -> None:
    """Invalid color_value returns validation envelope."""
    response = live_client.post(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        json={"color_name": "Bad", "color_value": "not-a-hex"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_jaw9997_unauthorized_401(live_client: TestClient) -> None:
    """Missing bearer token returns 401."""
    assert live_client.get("/api/v1/super-admin/colors").status_code == 401


def test_jaw9997_forbidden_coach_403(live_client: TestClient, coach_headers: dict) -> None:
    """Coach role cannot create colors."""
    response = live_client.post(
        "/api/v1/super-admin/colors",
        headers=coach_headers,
        json={"color_name": "X", "color_value": "#000000"},
    )
    assert response.status_code == 403


def test_jaw9997_update_delete_roundtrip(
    live_client: TestClient,
    admin_headers: dict,
    sample_color_body: dict,
) -> None:
    """PUT returns 200; DELETE returns 204; missing id returns 404."""
    created = live_client.post(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        json=sample_color_body,
    )
    color_id = created.json()["data"]["id"]
    updated = live_client.put(
        f"/api/v1/super-admin/colors/{color_id}",
        headers=admin_headers,
        json={"color_name": "Court Blue Updated", "color_value": "#112233"},
    )
    assert updated.status_code == 200
    assert live_client.delete(
        f"/api/v1/super-admin/colors/{color_id}",
        headers=admin_headers,
    ).status_code == 204
    from uuid import uuid4

    assert live_client.put(
        f"/api/v1/super-admin/colors/{uuid4()}",
        headers=admin_headers,
        json={"color_name": "Missing", "color_value": "#111111"},
    ).status_code == 404


def test_jaw9997_pagination_limit_max_422(live_client: TestClient, admin_headers: dict) -> None:
    """limit above maximum is rejected with 422."""
    response = live_client.get(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        params={"limit": 500},
    )
    assert response.status_code == 422


def test_jaw9997_pagination_page_past_end(
    live_client: TestClient,
    admin_headers: dict,
) -> None:
    """Page beyond last page returns empty list and stable total."""
    live_client.post(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        json={"color_name": "Only One", "color_value": "#ABCDEF"},
    )
    first = live_client.get(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        params={"page": 1, "limit": 20},
    )
    total = first.json()["data"]["total"]
    past = live_client.get(
        "/api/v1/super-admin/colors",
        headers=admin_headers,
        params={"page": 99, "limit": 20},
    )
    assert past.status_code == 200
    body = past.json()["data"]
    assert body["items"] == []
    assert body["total"] == total
