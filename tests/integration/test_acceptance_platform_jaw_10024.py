"""Integration tests for JAW-10024 platform acceptance criteria."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from app.core.config import Settings
from app.core.logging import setup_logging
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.db.session import get_async_database_url, get_sync_database_url
from app.main import create_app


def test_jaw_10024_project_structure_exists() -> None:
    """JAW-10024: Required application directories are present."""
    root = Path(__file__).resolve().parents[2]
    for relative in (
        "app/main.py",
        "app/api/v1/router.py",
        "app/core/config.py",
        "app/db/session.py",
        "app/db/migrations",
        "app/services",
        "app/repositories",
        "tests/unit",
        "tests/integration",
    ):
        assert (root / relative).exists(), relative


def test_jaw_10024_sqlalchemy_asyncpg_alembic_configured(database_url) -> None:
    """JAW-10024: Database drivers and Alembic config resolve from environment."""
    settings = Settings(database_url=database_url, jwt_secret='test', environment='test')
    async_url = get_async_database_url(settings)
    sync_url = get_sync_database_url(settings)
    assert async_url.startswith("postgresql+asyncpg://")
    assert sync_url.startswith("postgresql+psycopg2://")
    assert Path("alembic.ini").is_file()
    engine = create_engine(sync_url, pool_pre_ping=True)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar() == 1
    engine.dispose()


def test_jaw_10024_jwt_utilities_issue_and_validate_tokens(settings_from_env) -> None:
    """JAW-10024: JWT access and refresh tokens encode expected claims."""
    access = create_access_token("user-1", role="user", settings=settings_from_env)
    refresh = create_refresh_token("user-1", settings=settings_from_env)
    access_payload = decode_token(access, settings=settings_from_env)
    refresh_payload = decode_token(refresh, settings=settings_from_env)
    assert access_payload["type"] == "access"
    assert refresh_payload["type"] == "refresh"
    assert access_payload["sub"] == "user-1"


@pytest.mark.asyncio
async def test_jaw_10024_global_error_handlers_validation_detail(async_client) -> None:
    """JAW-10024: Validation errors expose detail and field errors envelope."""
    response = await async_client.post(
        "/api/v1/system/sendgrid/webhook",
        json={"event": "delivered", "email": "not-an-email", "status": "delivered"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body.get("detail") == "Invalid input"
    assert isinstance(body.get("errors"), list)


def test_jaw_10024_loguru_logging_configures() -> None:
    """JAW-10024: Logging bootstrap runs without error."""
    setup_logging()


@pytest.mark.asyncio
async def test_jaw_10024_openapi_and_health(async_client) -> None:
    """JAW-10024: Swagger schema and versioned health endpoint are enabled."""
    health = await async_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["data"]["status"] == "ok"
    openapi = await async_client.get("/api/v1/openapi.json")
    assert openapi.status_code == 200
    assert "/api/v1/super-admin/organisations" in openapi.json()["paths"]


def test_jaw_10024_env_example_documents_required_variables() -> None:
    """JAW-10024: .env.example lists DATABASE_URL, PORT, CORS, and JWT settings."""
    content = Path(".env.example").read_text(encoding="utf-8")
    for key in (
        "DATABASE_URL",
        "PORT",
        "CORS_ORIGINS",
        "JWT_SECRET",
        "JWT_ALGORITHM",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "REFRESH_TOKEN_EXPIRE_DAYS",
        "AUTH_STRATEGY",
    ):
        assert key in content


def test_jaw_10024_lint_and_format_config_present() -> None:
    """JAW-10024: flake8 and black configuration files exist."""
    assert Path(".flake8").is_file()
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    assert "[tool.black]" in pyproject
    assert Path("tests/conftest.py").is_file()


def test_jaw_10024_rate_limit_middleware_registered(database_url_env) -> None:
    """JAW-10024: SlowAPI rate limiting middleware is attached to the app."""
    app = create_app()
    middleware_classes = [mw.cls.__name__ for mw in app.user_middleware]
    assert "SlowAPIMiddleware" in middleware_classes


def test_jaw_10024_cors_middleware_registered(database_url_env) -> None:
    """JAW-10024: CORS middleware is configured on the application."""
    app = create_app()
    # Starlette stores CORSMiddleware in user_middleware when configured
    assert any("CORS" in mw.cls.__name__ for mw in app.user_middleware)
