"""Integration tests for the health endpoint."""

from fastapi.testclient import TestClient


def test_get_health_returns_200(client_with_db: TestClient) -> None:
    """GET /api/v1/health returns operational status."""
    response = client_with_db.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert "message" in body


def test_openapi_documents_health_path(client: TestClient) -> None:
    """OpenAPI schema includes the health route."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/health" in paths