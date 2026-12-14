"""Integration tests for super-admin vector endpoints."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.exceptions.http import NotFoundException
from app.schemas.pagination import build_paginated_data
from app.schemas.vector import VectorDataSchema, VectorItemResponse, VectorListData


def test_list_vectors_requires_auth(client: TestClient) -> None:
    """Missing token returns 401."""
    response = client.get("/api/v1/super-admin/vectors")
    assert response.status_code == 401


def test_list_vectors_forbidden_for_non_admin(
    client_vectors: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Non super-admin receives 403."""
    response = client_vectors.get("/api/v1/super-admin/vectors", headers=coach_headers)
    assert response.status_code == 403


def test_list_vectors_success(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
    mock_vector_service,
) -> None:
    """GET returns paginated success envelope."""
    now = datetime.now(timezone.utc)
    item = VectorItemResponse(
        id=uuid4(),
        vector_data=VectorDataSchema(lines=[], baskets=[]),
        description="d",
        link=None,
        name="n",
        status="active",
        created_at=now,
        updated_at=now,
    )
    mock_vector_service.list_vectors.return_value = VectorListData(
        **build_paginated_data([item], 1, 1, 20).model_dump(),
    )
    response = client_vectors.get("/api/v1/super-admin/vectors", headers=super_admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["total"] == 1
    assert len(body["data"]["items"]) == 1


def test_create_vector_201(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
    sample_vector_body: dict,
) -> None:
    """POST creates vector configuration."""
    response = client_vectors.post(
        "/api/v1/super-admin/vectors",
        headers=super_admin_headers,
        json=sample_vector_body,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "id" in body["data"]


def test_create_vector_422_invalid_radius(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid vector_data returns 422."""
    response = client_vectors.post(
        "/api/v1/super-admin/vectors",
        headers=super_admin_headers,
        json={
            "vector_data": {
                "lines": [],
                "baskets": [{"position": [1, 1], "radius": -1}],
            },
        },
    )
    assert response.status_code == 422


def test_update_vector_200(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
    sample_vector_body: dict,
) -> None:
    """PUT updates configuration."""
    vid = uuid4()
    response = client_vectors.put(
        f"/api/v1/super-admin/vectors/{vid}",
        headers=super_admin_headers,
        json=sample_vector_body,
    )
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_delete_vector_204(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    response = client_vectors.delete(
        f"/api/v1/super-admin/vectors/{uuid4()}",
        headers=super_admin_headers,
    )
    assert response.status_code == 204


def test_list_invalid_sort_422(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid sort query param returns 422."""
    response = client_vectors.get(
        "/api/v1/super-admin/vectors?sort=invalid_field",
        headers=super_admin_headers,
    )
    assert response.status_code == 422


def test_update_vector_404(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
    sample_vector_body: dict,
    mock_vector_service,
) -> None:
    """Missing vector returns 404."""
    mock_vector_service.update_vector.side_effect = NotFoundException(
        "Vector configuration not found",
    )
    response = client_vectors.put(
        f"/api/v1/super-admin/vectors/{uuid4()}",
        headers=super_admin_headers,
        json=sample_vector_body,
    )
    assert response.status_code == 404


def test_list_invalid_limit_422(
    client_vectors: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """limit above 100 returns 422."""
    response = client_vectors.get(
        "/api/v1/super-admin/vectors?limit=101",
        headers=super_admin_headers,
    )
    assert response.status_code == 422