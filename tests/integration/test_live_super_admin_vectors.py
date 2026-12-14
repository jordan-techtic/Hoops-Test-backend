"""Integration tests for super-admin vectors (JAW-9999) using mocked services."""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.exceptions.http import NotFoundException
from app.schemas.pagination import build_paginated_data
from app.schemas.vector import (
    VectorDataSchema,
    VectorItemResponse,
    VectorListData,
    VectorMutationData,
)


def test_jaw9999_vectors_crud_happy_path(
    client_vectors: TestClient,
    super_admin_headers: dict,
    sample_vector_body: dict,
    mock_vector_service,
) -> None:
    """Create, list, update, and delete vector configurations."""
    vector_id = uuid4()
    mock_vector_service.create_vector.return_value = VectorMutationData(
        id=vector_id,
        status="active",
        description="Baseline",
        link=None,
    )
    now = datetime.now(UTC)
    item = VectorItemResponse(
        id=vector_id,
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
    create = client_vectors.post(
        "/api/v1/super-admin/vectors",
        headers=super_admin_headers,
        json=sample_vector_body,
    )
    assert create.status_code == 201
    assert client_vectors.get("/api/v1/super-admin/vectors", headers=super_admin_headers).status_code == 200
    assert client_vectors.put(
        f"/api/v1/super-admin/vectors/{vector_id}",
        headers=super_admin_headers,
        json={**sample_vector_body, "name": "Updated"},
    ).status_code == 200
    assert client_vectors.delete(
        f"/api/v1/super-admin/vectors/{vector_id}",
        headers=super_admin_headers,
    ).status_code == 204


def test_jaw9999_vectors_401_without_token(client: TestClient) -> None:
    """Unauthenticated list returns 401."""
    assert client.get("/api/v1/super-admin/vectors").status_code == 401


def test_jaw9999_vectors_403_coach(client_vectors: TestClient, coach_headers: dict) -> None:
    """Coach cannot list vectors."""
    assert client_vectors.get("/api/v1/super-admin/vectors", headers=coach_headers).status_code == 403


def test_jaw9999_vectors_422_invalid_payload(
    client_vectors: TestClient,
    super_admin_headers: dict,
) -> None:
    """Missing vector_data field returns 422."""
    response = client_vectors.post(
        "/api/v1/super-admin/vectors",
        headers=super_admin_headers,
        json={"name": "broken"},
    )
    assert response.status_code == 422


def test_jaw9999_vectors_404_missing_id(
    client_vectors: TestClient,
    super_admin_headers: dict,
    mock_vector_service,
) -> None:
    """Unknown id returns 404 on delete."""
    mock_vector_service.delete_vector.side_effect = NotFoundException("Vector configuration not found")
    response = client_vectors.delete(
        f"/api/v1/super-admin/vectors/{uuid4()}",
        headers=super_admin_headers,
    )
    assert response.status_code == 404


def test_jaw9999_vectors_pagination_25_rows(
    client_vectors: TestClient,
    super_admin_headers: dict,
    mock_vector_service,
) -> None:
    """Pagination returns stable totals and empty page past the end."""
    mock_vector_service.list_vectors.return_value = VectorListData(
        **build_paginated_data([], 25, 10, 10).model_dump(),
    )
    past = client_vectors.get(
        "/api/v1/super-admin/vectors",
        headers=super_admin_headers,
        params={"page": 10, "limit": 10},
    )
    assert past.status_code == 200
    assert past.json()["data"]["total"] == 25
    assert past.json()["data"]["items"] == []