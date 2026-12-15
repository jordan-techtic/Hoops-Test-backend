"""Health endpoint integration tests."""

import pytest


@pytest.mark.asyncio
async def test_api_v1_health_returns_ok(async_client) -> None:
    """GET /api/v1/health returns success envelope."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["environment"] == "test"
    for field in ("id", "name", "email", "address", "phone_number", "phone"):
        assert field in body["data"]


@pytest.mark.asyncio
async def test_root_health_returns_ok(async_client) -> None:
    """GET /health remains available for legacy probes."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    assert response.json()["success"] is True


@pytest.mark.asyncio
async def test_openapi_document_available(async_client) -> None:
    """OpenAPI schema is exposed under /api/v1/openapi.json."""
    response = await async_client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "Hoops Test Backend"
    assert "/api/v1/health" in schema["paths"]