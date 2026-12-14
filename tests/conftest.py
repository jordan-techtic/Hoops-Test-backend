"""Pytest fixtures."""

import os
from collections.abc import AsyncGenerator, Generator
from pathlib import Path as _Path
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


def _normalize_async_url(url: str) -> str:
    """Map generic PostgreSQL URLs to asyncpg for SQLAlchemy asyncio."""
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql+psycopg2://"):
        return "postgresql+asyncpg://" + url[len("postgresql+psycopg2://") :]
    if url.startswith("postgresql+psycopg://"):
        return "postgresql+asyncpg://" + url[len("postgresql+psycopg://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    return url


def _bootstrap_test_environment() -> None:
    """Configure env vars before importing application modules."""
    os.environ.setdefault("JWT_SECRET", "test-jwt-secret-key-minimum-sixteen")
    os.environ.setdefault("USER_ACTIVITY_LOGGING_ENABLED", "false")
    os.environ.setdefault("SUBSCRIPTION_TRIAL_EXPIRE_JOB_ENABLED", "false")
    os.environ.setdefault("LOGGING_ENABLED", "false")
    os.environ.setdefault("SECRETS_HYDRATE_ON_STARTUP", "false")
    os.environ.setdefault("STRIPE_API_KEY", "sk_test_mock")
    os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_test_mock")
    os.environ.setdefault("SENDGRID_API_KEY", "SG.mock")

    _env_test = _Path(__file__).resolve().parent.parent / ".env.test"
    if _env_test.is_file():
        for _line in _env_test.read_text(encoding="utf-8").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _key, _val = _line.split("=", 1)
            os.environ.setdefault(_key.strip(), _val.strip())

    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/project_296d9bda",
    )
    for _key in ("DATABASE_URL", "TEST_DATABASE_URL"):
        if os.environ.get(_key):
            os.environ[_key] = _normalize_async_url(os.environ[_key])


_bootstrap_test_environment()

from app.core.security import create_access_token, create_refresh_token
from app.db.session import get_db
from app.dependencies.colors import get_color_service
from app.dependencies.drills import get_drill_service
from app.dependencies.vectors import get_vector_service
from app.models.user_account import UserAccount

TRUNCATE_TABLES = (
    "subscription_status_logs",
    "subscriptions",
    "audit_logs",
    "user_activity_logs",
    "drills",
    "colors",
    "vectors",
    "user_accounts",
)


from app.main import app
from app.schemas.color import ColorListData, ColorMutationData, build_color_list_data
from app.schemas.drill import DrillMutationData
from app.schemas.pagination import build_paginated_data
from app.schemas.vector import VectorListData, VectorMutationData


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """Integration DB URL from TEST_DATABASE_URL or DATABASE_URL (.env.test)."""
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL or DATABASE_URL must be set for live DB tests")
    return url


@pytest.fixture(scope="session")
def alembic_upgrade_head(test_database_url: str) -> None:
    """Run Alembic migrations once against the test database."""
    os.environ["DATABASE_URL"] = test_database_url
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(_Path(__file__).resolve().parent.parent / "alembic.ini"))
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def test_async_engine(test_database_url: str, alembic_upgrade_head: None):
    """Session-scoped async SQLAlchemy engine."""
    engine = create_async_engine(test_database_url, pool_pre_ping=True)
    yield engine
    engine.sync_engine.dispose()


@pytest.fixture
async def db_session(test_async_engine) -> AsyncGenerator[AsyncSession, None]:
    """Async session truncated before each test."""
    factory = async_sessionmaker(
        bind=test_async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        for table in TRUNCATE_TABLES:
            await session.execute(text(f'TRUNCATE TABLE "{table}" RESTART IDENTITY CASCADE'))
        await session.commit()
        yield session
        await session.rollback()


@pytest.fixture
def live_client(db_session: AsyncSession) -> Generator[TestClient, None, None]:
    """TestClient using a real database session (no service mocks)."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_users() -> dict[str, dict[str, object]]:
    """Five personas used across auth and data-integrity tests."""
    from uuid import uuid4

    return {
        "admin": {"email": "admin@test.com", "role": "super_admin", "subject": str(uuid4()), "password": "TestAdmin123!", "is_active": True},
        "regular": {"email": "user@test.com", "role": "organisation_admin", "subject": str(uuid4()), "password": "TestUser123!", "is_active": True},
        "viewer": {"email": "viewer@test.com", "role": "player", "subject": str(uuid4()), "password": "TestViewer123!", "is_active": True},
        "inactive": {"email": "inactive@test.com", "role": "coach", "subject": str(uuid4()), "password": "TestUser123!", "is_active": False},
        "new": {"email": "newuser@test.com", "role": "coach", "subject": None, "password": "NewUser123!", "is_active": True},
    }


@pytest.fixture
async def seeded_user_accounts(db_session: AsyncSession, test_users: dict) -> dict[str, UUID]:
    """Persist four billing user accounts; ``new`` remains unregistered."""
    ids: dict[str, UUID] = {}
    for key in ("admin", "regular", "viewer", "inactive"):
        persona = test_users[key]
        row = UserAccount(
            stripe_customer_id=f"cus_test_{key}",
            email=str(persona["email"]),
            account_status="suspended" if not persona["is_active"] else "active",
        )
        db_session.add(row)
        await db_session.flush()
        ids[key] = row.id
    await db_session.commit()
    return ids


@pytest.fixture
def admin_headers(test_users: dict) -> dict[str, str]:
    """Super Admin Authorization header."""
    u = test_users["admin"]
    token = create_access_token(subject=str(u["subject"]), role=str(u["role"]))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def regular_user_headers(test_users: dict) -> dict[str, str]:
    """Organisation admin Authorization header."""
    u = test_users["regular"]
    token = create_access_token(subject=str(u["subject"]), role=str(u["role"]))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def viewer_headers(test_users: dict) -> dict[str, str]:
    """Player (read-only persona) Authorization header."""
    u = test_users["viewer"]
    token = create_access_token(subject=str(u["subject"]), role=str(u["role"]))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def inactive_user_headers(test_users: dict) -> dict[str, str]:
    """Inactive-account persona Authorization header."""
    u = test_users["inactive"]
    token = create_access_token(subject=str(u["subject"]), role=str(u["role"]))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def refresh_token_for_admin(test_users: dict) -> str:
    """Refresh JWT for Super Admin session renew tests."""
    u = test_users["admin"]
    return create_refresh_token(subject=str(u["subject"]), role=str(u["role"]))


@pytest.fixture
def expired_token_headers(test_users: dict) -> dict[str, str]:
    """Expired access token for negative auth tests."""
    from datetime import timedelta

    u = test_users["regular"]
    token = create_access_token(
        subject=str(u["subject"]),
        role=str(u["role"]),
        expires_delta=timedelta(seconds=-30),
    )
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def client() -> TestClient:
    """HTTP client for integration tests."""
    return TestClient(app)


@pytest.fixture
def mock_db_session() -> AsyncMock:
    """Mock async session that succeeds on execute."""
    session = AsyncMock(spec=AsyncSession)
    session.execute = AsyncMock(return_value=None)
    session.close = AsyncMock()
    return session


@pytest.fixture
def client_with_db(mock_db_session: AsyncMock) -> TestClient:
    """Test client with get_db overridden to use a mock session."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield mock_db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def super_admin_headers() -> dict[str, str]:
    """Authorization headers for a super admin JWT."""
    token = create_access_token(subject="admin-1", role="super_admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def coach_headers() -> dict[str, str]:
    """Authorization headers for a non-admin JWT."""
    token = create_access_token(subject="coach-1", role="coach")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_vector_body() -> dict:
    """Valid vector create payload."""
    return {
        "vector_data": {
            "lines": [{"start": [0, 0], "end": [10, 10]}],
            "baskets": [{"position": [5, 5], "radius": 2}],
        },
        "description": "Baseline",
        "name": "Baseline v1",
        "link": "https://example.com/docs",
    }


@pytest.fixture
def mock_vector_service():
    """Mock VectorService for route integration tests."""
    from unittest.mock import AsyncMock
    from uuid import uuid4

    service = AsyncMock()
    vid = uuid4()
    service.list_vectors.return_value = VectorListData(
        **build_paginated_data([], 0, 1, 20).model_dump(),
    )
    service.create_vector.return_value = VectorMutationData(
        id=vid,
        status="active",
        description="Baseline",
        link="https://example.com/docs",
    )
    service.update_vector.return_value = VectorMutationData(
        id=vid,
        status="active",
        description="Updated",
        link=None,
    )
    service.delete_vector.return_value = None
    return service


@pytest.fixture
def sample_color_body() -> dict:
    """Valid color create payload."""
    return {"color_name": "Court Blue", "color_value": "#1E90FF"}


@pytest.fixture
def mock_color_service():
    """Mock ColorService for route integration tests."""
    from unittest.mock import AsyncMock
    from uuid import uuid4

    service = AsyncMock()
    cid = uuid4()
    service.list_colors.return_value = ColorListData(
        **build_color_list_data([], 0, 1, 20).model_dump(),
    )
    service.create_color.return_value = ColorMutationData(
        id=cid,
        description="Court Blue diagram color",
        link=None,
        status="active",
    )
    service.update_color.return_value = ColorMutationData(
        id=cid,
        description="Updated diagram color",
        link=None,
        status="active",
    )
    service.delete_color.return_value = None
    return service


@pytest.fixture
def sample_drill_body() -> dict:
    """Valid drill create payload."""
    from uuid import uuid4

    return {
        "name": "Fast Break Drill",
        "description": "A drill focusing on fast break scenarios.",
        "court_settings": {"court_type": "hardwood", "dimensions": "half"},
        "player_positions": [{"player_id": str(uuid4()), "position": "guard"}],
    }


@pytest.fixture
def mock_drill_service():
    """Mock DrillService for route integration tests."""
    from unittest.mock import AsyncMock
    from uuid import uuid4

    service = AsyncMock()
    did = uuid4()
    from app.schemas.drill import DrillItemResponse, build_drill_list_data

    service.create_drill.return_value = DrillMutationData(
        id=did,
        description="Fast Break drill configuration",
        message="Drill created for Diagram op-1",
        link="/super-admin/diagram-op-1",
        status="active",
    )
    service.update_drill.return_value = DrillMutationData(
        id=did,
        description="Updated drill configuration",
        message="Drill updated on Diagram op-1",
        link="/super-admin/diagram-op-1",
        status="active",
    )
    service.list_drills.return_value = build_drill_list_data(
        [
            DrillItemResponse(
                id=did,
                name="Fast Break Drill",
                description="A drill focusing on fast break scenarios.",
                message="Diagram op-1 drill ready to edit",
                link="/super-admin/diagram-op-1",
                status="active",
            ),
        ],
        1,
        1,
        20,
    )
    service.delete_drill.return_value = None
    return service


@pytest.fixture
def client_drills(mock_drill_service) -> TestClient:
    """Client with mocked drill service."""
    app.dependency_overrides[get_drill_service] = lambda: mock_drill_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def client_colors(mock_color_service) -> TestClient:
    """Client with mocked color service."""
    app.dependency_overrides[get_color_service] = lambda: mock_color_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def client_vectors(mock_vector_service) -> TestClient:
    """Client with mocked vector service."""
    app.dependency_overrides[get_vector_service] = lambda: mock_vector_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()