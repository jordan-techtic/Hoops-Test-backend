"""Integration tests for Super Admin session middleware and endpoints."""

from fastapi.testclient import TestClient

from app.core.security import create_access_token, create_refresh_token


def test_get_session_requires_auth(client: TestClient) -> None:
    """Missing bearer token returns 401 from middleware."""
    response = client.get("/api/v1/super-admin/session")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "UNAUTHORIZED"


def test_get_session_success(client: TestClient, super_admin_headers: dict[str, str]) -> None:
    """Valid Super Admin access token returns session metadata."""
    response = client.get("/api/v1/super-admin/session", headers=super_admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert "token" in body["data"]
    assert body["data"]["expires_in"] >= 0
    assert body["data"]["status"] == "active"


def test_get_session_forbidden_for_coach(
    client: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Non–Super Admin bearer receives 403 at middleware."""
    response = client.get("/api/v1/super-admin/session", headers=coach_headers)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


def test_renew_session_success(client: TestClient) -> None:
    """Refresh token mints new access token."""
    refresh = create_refresh_token(subject="admin-1", role="super_admin")
    response = client.post(
        "/api/v1/super-admin/session/renew",
        json={"token": refresh},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["token"]
    assert body["data"]["expires_in"] > 0


def test_renew_session_forbidden_wrong_role(client: TestClient) -> None:
    """Non–Super Admin refresh token returns 403."""
    refresh = create_refresh_token(subject="coach-1", role="coach")
    response = client.post(
        "/api/v1/super-admin/session/renew",
        json={"token": refresh},
    )
    assert response.status_code == 403


def test_renew_session_422_missing_token(client: TestClient) -> None:
    """Empty renew body returns 422 with field errors."""
    response = client.post("/api/v1/super-admin/session/renew", json={})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_middleware_blocks_super_admin_route_without_token(client: TestClient) -> None:
    """Other super-admin routes are rejected without JWT."""
    response = client.get("/api/v1/super-admin/colors")
    assert response.status_code == 401


def test_health_not_blocked_by_super_admin_middleware(client: TestClient) -> None:
    """Non super-admin public routes remain accessible."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200