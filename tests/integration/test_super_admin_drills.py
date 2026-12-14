"""Integration tests for super-admin drill endpoints."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.exceptions.http import NotFoundException
from app.schemas.drill import DrillMutationData


def test_list_drills_requires_auth(client: TestClient) -> None:
    """Missing token returns 401 on list."""
    response = client.get("/api/v1/super-admin/drills")
    assert response.status_code == 401


def test_list_drills_200(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """GET returns paginated drills."""
    response = client_drills.get(
        "/api/v1/super-admin/drills",
        headers=super_admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["total"] == 1
    assert len(body["data"]["drills"]) == 1
    assert body["data"]["drills"][0]["name"] == "Fast Break Drill"


def test_list_drills_forbidden(
    client_drills: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Non super-admin receives 403 on list."""
    response = client_drills.get(
        "/api/v1/super-admin/drills",
        headers=coach_headers,
    )
    assert response.status_code == 403


def test_list_drills_invalid_sort_422(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid sort returns 422."""
    response = client_drills.get(
        "/api/v1/super-admin/drills",
        headers=super_admin_headers,
        params={"sort": "not_allowed"},
    )
    assert response.status_code == 422


def test_create_drill_requires_auth(client: TestClient) -> None:
    """Missing token returns 401."""
    response = client.post(
        "/api/v1/super-admin/drills",
        json=_sample_drill_body(),
    )
    assert response.status_code == 401


def test_create_drill_forbidden(
    client_drills: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Non super-admin receives 403."""
    response = client_drills.post(
        "/api/v1/super-admin/drills",
        headers=coach_headers,
        json=_sample_drill_body(),
    )
    assert response.status_code == 403


def test_create_drill_201(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
    sample_drill_body: dict,
) -> None:
    """POST creates drill."""
    response = client_drills.post(
        "/api/v1/super-admin/drills",
        headers=super_admin_headers,
        json=sample_drill_body,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "id" in body["data"]
    assert body["data"]["status"] == "active"
    assert body["data"]["link"] == "/super-admin/diagram-op-1"


def test_create_drill_422_invalid_court(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
    sample_drill_body: dict,
) -> None:
    """Invalid court settings return 422."""
    payload = dict(sample_drill_body)
    payload["court_settings"] = {"court_type": "invalid", "dimensions": "full"}
    response = client_drills.post(
        "/api/v1/super-admin/drills",
        headers=super_admin_headers,
        json=payload,
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_update_drill_200(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """PUT updates drill."""
    response = client_drills.put(
        f"/api/v1/super-admin/drills/{uuid4()}",
        headers=super_admin_headers,
        json={"name": "Updated Drill", "description": "Updated"},
    )
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_update_drill_404(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
    mock_drill_service,
) -> None:
    """Unknown id returns 404."""
    mock_drill_service.update_drill.side_effect = NotFoundException("Drill not found")
    response = client_drills.put(
        f"/api/v1/super-admin/drills/{uuid4()}",
        headers=super_admin_headers,
        json={"name": "Missing"},
    )
    assert response.status_code == 404


def test_delete_drill_204(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    response = client_drills.delete(
        f"/api/v1/super-admin/drills/{uuid4()}",
        headers=super_admin_headers,
    )
    assert response.status_code == 204


def test_delete_drill_404(
    client_drills: TestClient,
    super_admin_headers: dict[str, str],
    mock_drill_service,
) -> None:
    """DELETE unknown id returns 404."""
    mock_drill_service.delete_drill.side_effect = NotFoundException("Drill not found")
    response = client_drills.delete(
        f"/api/v1/super-admin/drills/{uuid4()}",
        headers=super_admin_headers,
    )
    assert response.status_code == 404


def _sample_drill_body() -> dict:
    return {
        "name": "Fast Break Drill",
        "description": "A drill focusing on fast break scenarios.",
    }