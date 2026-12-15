"""Pytest configuration and shared fixtures."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> None:
    """Ensure each test gets a fresh Settings instance when env changes."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def settings_from_env(monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Build Settings from explicit environment variables."""
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-unit-tests-only")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/test",
    )
    return Settings()


@pytest.fixture
def test_app(monkeypatch: pytest.MonkeyPatch):
    """FastAPI app with test-safe environment defaults."""
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-unit-tests-only")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/test",
    )
    get_settings.cache_clear()
    return create_app()


@pytest.fixture
async def async_client(test_app) -> AsyncClient:
    """Async HTTP client against the ASGI application."""
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client