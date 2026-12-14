"""Unit tests for SuperAdminSessionMiddleware."""

from unittest.mock import AsyncMock

import pytest
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import create_access_token
from app.middleware.super_admin_session import SuperAdminSessionMiddleware


@pytest.mark.asyncio
async def test_middleware_allows_health_path() -> None:
    """Non super-admin paths pass through without Authorization."""
    middleware = SuperAdminSessionMiddleware(app=AsyncMock())
    request = Request({"type": "http", "path": "/api/v1/health", "headers": []})
    call_next = AsyncMock(return_value=Response(status_code=200))
    response = await middleware.dispatch(request, call_next)
    assert response.status_code == 200
    call_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_middleware_rejects_missing_token() -> None:
    """Super Admin routes without bearer return 401."""
    middleware = SuperAdminSessionMiddleware(app=AsyncMock())
    request = Request(
        {
            "type": "http",
            "path": "/api/v1/super-admin/colors",
            "headers": [(b"host", b"test")],
        },
    )
    call_next = AsyncMock()
    response = await middleware.dispatch(request, call_next)
    assert response.status_code == 401
    call_next.assert_not_awaited()


@pytest.mark.asyncio
async def test_middleware_accepts_valid_super_admin_token() -> None:
    """Valid Super Admin access token reaches the route."""
    token = create_access_token(subject="admin-1", role="super_admin")
    middleware = SuperAdminSessionMiddleware(app=AsyncMock())
    request = Request(
        {
            "type": "http",
            "path": "/api/v1/super-admin/colors",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
        },
    )
    call_next = AsyncMock(return_value=Response(status_code=200))
    response = await middleware.dispatch(request, call_next)
    assert response.status_code == 200
    call_next.assert_awaited_once()