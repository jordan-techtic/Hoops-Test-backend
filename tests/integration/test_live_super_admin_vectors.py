"""Live-database integration tests for super-admin vectors (JAW-9999)."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.asyncio


def test_jaw9999_vectors_crud_happy_path(
    live_client: TestClient,
    admin_headers: dict,
    sample_vector_body: dict,
) -> None:
    """Create, list, update, and delete vector configurations."""
    create = live_client.post(
        "/api/v1/super-admin/vectors",
        headers=admin_headers,
        json=sample_vector_body,
    )
    assert create.status_code == 201
    vector_id = create.json()["data"]["id"]
    listed = live_client.get("/api/v1/super-admin/vectors", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json()["data"]["total"] >= 1
    updated = live_client.put(
        f"/api/v1/super-admin/vectors/{vector_id}",
        headers=admin_headers,
        json={**sample_vector_body, "name": "Updated"},
    )
    assert updated.status_code == 200
    assert live_client.delete(
        f"/api/v1/super-admin/vectors/{vector_id}",
        headers=admin_headers,
    ).status_code == 204


def test_jaw9999_vectors_401_without_token(live_client: TestClient) -> None:
    """Unauthenticated list returns 401."""
    assert live_client.get("/api/v1/super-admin/vectors").status_code == 401


def test_jaw9999_vectors_403_coach(live_client: TestClient, coach_headers: dict) -> None:
    """Coach role cannot access vectors."""
    assert live_client.get("/api/v1/super-admin/vectors", headers=coach_headers).status_code == 403


def test_jaw9999_vectors_422_invalid_payload(
    live_client: TestClient,
    admin_headers: dict,
) -> None:
    """Missing vector_data field returns 422."""
    response = live_client.post(
        "/api/v1/super-admin/vectors",
        headers=admin_headers,
        json={"name": "broken"},
    )
    assert response.status_code == 422


def test_jaw9999_vectors_404_missing_id(live_client: TestClient, admin_headers: dict) -> None:
    """Unknown id returns 404 on delete."""
    response = live_client.delete(
        f"/api/v1/super-admin/vectors/{uuid4()}",
        headers=admin_headers,
    )
    assert response.status_code == 404


def test_jaw9999_vectors_pagination_25_rows(
    live_client: TestClient,
    admin_headers: dict,
    sample_vector_body: dict,
) -> None:
    """Pagination returns stable totals and empty page past the end."""
    for i in range(25):
        body = {**sample_vector_body, "name": f"Vector-{i:02d}"}
        assert live_client.post(
            "/api/v1/super-admin/vectors",
            headers=admin_headers,
            json=body,
        ).status_code == 201
    page1 = live_client.get(
        "/api/v1/super-admin/vectors",
        headers=admin_headers,
        params={"page": 1, "limit": 10, "sort": "name"},
    )
    page3 = live_client.get(
        "/api/v1/super-admin/vectors",
        headers=admin_headers,
        params={"page": 3, "limit": 10, "sort": "name"},
    )
    assert page1.json()["data"]["total"] == 25
    assert len(page1.json()["data"]["items"]) == 10
    assert len(page3.json()["data"]["items"]) == 5
    past = live_client.get(
        "/api/v1/super-admin/vectors",
        headers=admin_headers,
        params={"page": 10, "limit": 10},
    )
    assert past.json()["data"]["items"] == []
