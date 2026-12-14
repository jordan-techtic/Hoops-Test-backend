"""Integration tests for super-admin diagram color endpoints."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.exceptions.http import ConflictException, NotFoundException
from app.schemas.color import (
    ColorItemResponse,
    ColorListData,
    ColorMutationData,
    build_color_list_data,
)


def test_list_colors_requires_auth(client: TestClient) -> None:
    """Missing token returns 401."""
    response = client.get("/api/v1/super-admin/colors")
    assert response.status_code == 401


def test_list_colors_forbidden_for_non_admin(
    client_colors: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Non super-admin receives 403."""
    response = client_colors.get("/api/v1/super-admin/colors", headers=coach_headers)
    assert response.status_code == 403


def test_list_colors_success(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
    mock_color_service,
) -> None:
    """GET returns paginated success envelope with colors array."""
    cid = uuid4()
    item = ColorItemResponse(
        id=cid,
        color_name="Court Blue",
        color_value="#1E90FF",
        description="Court Blue diagram color",
        link=None,
        status="active",
    )
    mock_color_service.list_colors.return_value = build_color_list_data([item], 1, 1, 20)
    response = client_colors.get("/api/v1/super-admin/colors", headers=super_admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["total"] == 1
    assert len(body["data"]["colors"]) == 1
    assert body["data"]["colors"][0]["id"] == str(cid)


def test_create_color_201(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
    sample_color_body: dict,
) -> None:
    """POST creates color option."""
    response = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        json=sample_color_body,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "id" in body["data"]


def test_create_color_422_invalid_hex(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid color_value returns 422 with field errors."""
    response = client_colors.post(
        "/api/v1/super-admin/colors",
        headers=super_admin_headers,
        json={"color_name": "Bad", "color_value": "not-hex"},
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "VALIDATION_ERROR"
    assert any(err["field"] == "color_value" for err in detail["errors"])


def test_create_color_409_conflict(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
    sample_color_body: dict,
    mock_color_service,
) -> None:
    """Duplicate name returns 409."""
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


def test_update_color_200(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """PUT updates color option."""
    cid = uuid4()
    response = client_colors.put(
        f"/api/v1/super-admin/colors/{cid}",
        headers=super_admin_headers,
        json={"color_value": "#FF0000"},
    )
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_update_color_404(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
    mock_color_service,
) -> None:
    """Unknown id returns 404."""
    mock_color_service.update_color.side_effect = NotFoundException(
        "Diagram color option not found",
    )
    response = client_colors.put(
        f"/api/v1/super-admin/colors/{uuid4()}",
        headers=super_admin_headers,
        json={"color_name": "New Name"},
    )
    assert response.status_code == 404


def test_delete_color_204(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    response = client_colors.delete(
        f"/api/v1/super-admin/colors/{uuid4()}",
        headers=super_admin_headers,
    )
    assert response.status_code == 204


def test_delete_color_404(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
    mock_color_service,
) -> None:
    """DELETE unknown id returns 404."""
    mock_color_service.delete_color.side_effect = NotFoundException(
        "Diagram color option not found",
    )
    response = client_colors.delete(
        f"/api/v1/super-admin/colors/{uuid4()}",
        headers=super_admin_headers,
    )
    assert response.status_code == 404


def test_list_invalid_sort_422(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid sort query returns 422."""
    response = client_colors.get(
        "/api/v1/super-admin/colors?sort=invalid",
        headers=super_admin_headers,
    )
    assert response.status_code == 422


def test_list_pagination_defaults(
    client_colors: TestClient,
    super_admin_headers: dict[str, str],
    mock_color_service,
) -> None:
    """Default pagination metadata is present."""
    mock_color_service.list_colors.return_value = build_color_list_data([], 0, 1, 20)
    response = client_colors.get("/api/v1/super-admin/colors", headers=super_admin_headers)
    data = response.json()["data"]
    assert data["page"] == 1
    assert data["limit"] == 20
    assert data["has_next"] is False
    assert data["has_previous"] is False