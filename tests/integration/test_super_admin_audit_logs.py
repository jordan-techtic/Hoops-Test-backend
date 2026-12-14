"""Integration tests for super-admin audit log endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.dependencies.super_admin_audit import get_super_admin_audit_log_service
from app.main import app
from app.schemas.audit_log import AuditLogItemResponse, build_audit_log_list_data


def test_list_audit_logs_requires_auth(client: TestClient) -> None:
    """Missing token returns 401."""
    response = client.get("/api/v1/super-admin/audit-logs")
    assert response.status_code == 401


def test_list_audit_logs_forbidden_for_non_admin(
    client: TestClient,
    coach_headers: dict[str, str],
) -> None:
    """Non super-admin receives 403."""
    response = client.get(
        "/api/v1/super-admin/audit-logs",
        headers=coach_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


def test_list_audit_logs_success(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """GET returns paginated audit logs."""
    log_id = uuid4()
    user_id = uuid4()
    ts = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
    item = AuditLogItemResponse(
        log_id=log_id,
        action="Changed plan from Basic to Premium",
        user_id=user_id,
        timestamp=ts,
    )
    mock_service = AsyncMock()
    mock_service.list_audit_logs.return_value = build_audit_log_list_data([item], 1, 1, 20)
    app.dependency_overrides[get_super_admin_audit_log_service] = lambda: mock_service
    try:
        with TestClient(app) as test_client:
            response = test_client.get(
                "/api/v1/super-admin/audit-logs",
                headers=super_admin_headers,
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["total"] == 1
    assert body["data"]["audit_logs"][0]["log_id"] == str(log_id)
    assert body["data"]["audit_logs"][0]["action"] == "Changed plan from Basic to Premium"


def test_list_audit_logs_invalid_sort_422(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Invalid sort field returns 422."""
    response = client.get(
        "/api/v1/super-admin/audit-logs",
        headers=super_admin_headers,
        params={"sort": "invalid_field"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_list_audit_logs_invalid_limit_422(
    client: TestClient,
    super_admin_headers: dict[str, str],
) -> None:
    """Limit above max returns 422."""
    response = client.get(
        "/api/v1/super-admin/audit-logs",
        headers=super_admin_headers,
        params={"limit": 101},
    )
    assert response.status_code == 422