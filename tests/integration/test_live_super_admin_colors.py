"""Integration tests for super-admin colors (JAW-9997) using mocked services."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.exceptions.http import ConflictException, NotFoundException
from app.schemas.color import ColorMutationData


def test_jaw9997_list_colors_200(
    client_colors: TestClient,
    super_admin_headers: dict,
) -> None:
    """GET /super-admin/colors returns 200 success envelope."""
    response = client_colors.get("/api/v1/super-admin/colors", headers=super_admin_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert "colors" in data
    assert data["page"] == 1
    assert data["limit"] == 20


def test_jaw9997_create_color_201(
    client_colors: TestClient,
    super_admin_headers: dict,
    sample_color_body: dict,
) -> None:
    """POST creates color and returns 201."""
    response = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        json=sample_color_body,
    )
    assert response.status_code == 201
    assert response.json()["success"] is True


def test_jaw9997_duplicate_name_409(
    client_colors: TestClient,
    super_admin_headers: dict,
    sample_color_body: dict,
    mock_color_service,
) -> None:
    """Duplicate color_name yields 409."""
    mock_color_service.create_color.side_effect = ConflictException(
        "A color option with this name already exists",
    )
    response = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        json=sample_color_body,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CONFLICT"


def test_jaw9997_invalid_hex_422(
    client_colors: TestClient,
    super_admin_headers: dict,
) -> None:
    """Invalid color_value returns validation envelope."""
    response = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        json={"color_name": "Bad", "color_value": "not-a-hex"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_jaw9997_unauthorized_401(client: TestClient) -> None:
    """Missing bearer token returns 401."""
    assert client.get("/api/v1/super-admin/colors").status_code == 401


def test_jaw9997_forbidden_coach_403(client_colors: TestClient, coach_headers: dict) -> None:
    """Coach role cannot create colors."""
    response = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=coach_headers,
        json={"color_name": "X", "color_value": "#000000"},
    )
    assert response.status_code == 403


def test_jaw9997_update_delete_roundtrip(
    client_colors: TestClient,
    super_admin_headers: dict,
    sample_color_body: dict,
    mock_color_service,
) -> None:
    """PUT returns 200; DELETE returns 204; missing id returns 404."""
    color_id = uuid4()
    mock_color_service.create_color.return_value = ColorMutationData(
        id=color_id,
        description="Court Blue diagram color",
        link=None,
        status="active",
    )
    mock_color_service.update_color.return_value = ColorMutationData(
        id=color_id,
        description="Updated",
        link=None,
        status="active",
    )
    mock_color_service.delete_color.return_value = None
    created = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        json=sample_color_body,
    )
    assert created.status_code == 201
    updated = client_colors.put(
        f"/api/v1/super-admin/colors/{color_id}",
        headers=super_admin_headers,
        json={"color_name": "Court Blue Updated", "color_value": "#112233"},
    )
    assert updated.status_code == 200
    assert client_colors.delete(
        f"/api/v1/super-admin/colors/{color_id}",
        headers=super_admin_headers,
    ).status_code == 204
    mock_color_service.update_color.side_effect = NotFoundException("Diagram color option not found")
    assert client_colors.put(
        f"/api/v1/super-admin/colors/{uuid4()}",
        headers=super_admin_headers,
        json={"color_name": "Missing", "color_value": "#111111"},
    ).status_code == 404


def test_jaw9997_pagination_limit_max_422(
    client_colors: TestClient,
    super_admin_headers: dict,
) -> None:
    """limit above maximum is rejected with 422."""
    response = client_colors.get(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        params={"limit": 500},
    )
    assert response.status_code == 422


def test_jaw9997_pagination_page_past_end(
    client_colors: TestClient,
    super_admin_headers: dict,
    mock_color_service,
) -> None:
    """Page beyond last page returns empty list and stable total."""
    from app.schemas.color import build_color_list_data

    mock_color_service.list_colors.return_value = build_color_list_data([], 1, 99, 20)
    past = client_colors.get(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        params={"page": 99, "limit": 20},
    )
    assert past.status_code == 200
    body = past.json()["data"]
    assert body["items"] == []
    assert body["total"] == 1