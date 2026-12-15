"""Pytest configuration and shared fixtures for DB-backed integration tests."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncGenerator, Generator
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _bootstrap_dependencies() -> None:
    """Install requirements.txt when the active venv was not provisioned with app deps."""
    try:
        import slowapi  # noqa: F401
    except ModuleNotFoundError:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            cwd=_PROJECT_ROOT,
        )


_bootstrap_dependencies()

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import dispose_db_engine, get_async_database_url
from app.main import create_app
from app.models.coach import Coach


def _load_dotenv_test() -> None:
    """Load .env.test into os.environ when keys are unset."""
    env_path = _PROJECT_ROOT / ".env.test"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


def resolve_test_database_url() -> str:
    """Resolve PostgreSQL URL for integration tests (TEST_DATABASE_URL preferred)."""
    _load_dotenv_test()
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "Set TEST_DATABASE_URL or DATABASE_URL to a PostgreSQL database for integration tests."
        )
    return url


def _test_settings(database_url: str) -> Settings:
    """Build Settings for tests without reading production .env secrets."""
    return Settings(
        database_url=database_url,
        jwt_secret=os.environ.get("JWT_SECRET", "test-jwt-secret-for-unit-tests-only"),
        environment="test",
    )


@pytest.fixture(scope="session")
def database_url() -> str:
    """Session-scoped database URL."""
    return resolve_test_database_url()


@pytest_asyncio.fixture(scope="session")
async def db_engine(database_url: str) -> AsyncGenerator[AsyncEngine, None]:
    """Create schema once per test session."""
    settings = _test_settings(database_url)
    engine = create_async_engine(
        get_async_database_url(settings),
        pool_pre_ping=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session for direct assertions."""
    factory = async_sessionmaker(bind=db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest.fixture(autouse=True)
async def truncate_tables(db_engine: AsyncEngine, request: pytest.FixtureRequest) -> AsyncGenerator[None, None]:
    """Truncate application tables before each DB-marked test."""
    if request.node.get_closest_marker("db") is None:
        yield
        return
    async with db_engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE email_status_updates, coaches, organisations "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Generator[None, None, None]:
    """Ensure each test gets a fresh Settings instance when env changes."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def database_url_env(monkeypatch: pytest.MonkeyPatch, database_url: str) -> str:
    """Pin database URL and auth secrets for application factories."""
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-unit-tests-only")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("AUTH_STRATEGY", "jwt")
    get_settings.cache_clear()
    return database_url


@pytest.fixture
async def test_app_db(database_url_env: str):
    """FastAPI app wired to the test database."""
    from app.db import session as db_session_module

    db_session_module._engine = None
    db_session_module._session_factory = None
    get_settings.cache_clear()
    application = create_app()
    yield application
    application.dependency_overrides.clear()
    get_settings.cache_clear()
    await dispose_db_engine()
    db_session_module._engine = None
    db_session_module._session_factory = None


@pytest.fixture
async def async_client_db(test_app_db) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client against the DB-backed application."""
    transport = ASGITransport(app=test_app_db)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def test_app(monkeypatch: pytest.MonkeyPatch):
    """FastAPI app for lightweight HTTP tests."""
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-unit-tests-only")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", resolve_test_database_url())
    get_settings.cache_clear()
    return create_app()


@pytest.fixture
async def async_client(test_app) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client against the ASGI application."""
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def settings_from_env(monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Build Settings from explicit environment variables."""
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-unit-tests-only")
    monkeypatch.setenv("DATABASE_URL", resolve_test_database_url())
    return Settings()


SAMPLE_USERS = [
    {"email": "admin@test.com", "role": "super-admin", "password": "TestAdmin123!", "coach_status": "active"},
    {"email": "user@test.com", "role": "user", "password": "TestUser123!", "coach_status": "active"},
    {"email": "viewer@test.com", "role": "viewer", "password": "TestViewer123!", "coach_status": "active"},
    {"email": "inactive@test.com", "role": "user", "password": "Inactive123!", "coach_status": "inactive"},
]


@pytest.fixture
async def seeded_users(db_engine: AsyncEngine) -> list[dict]:
    """Insert four coach rows representing persisted principals (new user is not inserted)."""
    factory = async_sessionmaker(bind=db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        for entry in SAMPLE_USERS:
            session.add(
                Coach(
                    name=entry["email"].split("@")[0].title(),
                    email=entry["email"],
                    organisation="Test Org",
                    team="Team A",
                    status=entry["coach_status"],
                )
            )
        await session.commit()
    return SAMPLE_USERS


@pytest.fixture
def auth_tokens(settings_from_env) -> dict[str, str]:
    """JWT access tokens for each test principal."""
    tokens = {}
    for entry in SAMPLE_USERS:
        tokens[entry["email"]] = create_access_token(
            entry["email"],
            role=entry["role"],
            settings=settings_from_env,
        )
    tokens["newuser@test.com"] = create_access_token(
        "newuser@test.com",
        role="user",
        settings=settings_from_env,
    )
    return tokens


@pytest.fixture
def super_admin_headers(auth_tokens) -> dict[str, str]:
    """Authorization header for Super Admin."""
    return {"Authorization": f"Bearer {auth_tokens['admin@test.com']}"}


@pytest.fixture
def regular_user_headers(auth_tokens) -> dict[str, str]:
    """Authorization header for a standard user."""
    return {"Authorization": f"Bearer {auth_tokens['user@test.com']}"}


@pytest.fixture
def viewer_headers(auth_tokens) -> dict[str, str]:
    """Authorization header for viewer role."""
    return {"Authorization": f"Bearer {auth_tokens['viewer@test.com']}"}


ORG_CREATE_JSON = {
    "name": "Example Organisation",
    "contact_name": "John Doe",
    "email": "contact@example.com",
    "phone_number": "123-456-7890",
    "address": "123 Example Street",
    "subscription_type": "premium",
}


def pytest_configure(config: pytest.Config) -> None:
    """Register custom markers."""
    config.addinivalue_line("markers", "db: marks tests that require PostgreSQL fixtures")
