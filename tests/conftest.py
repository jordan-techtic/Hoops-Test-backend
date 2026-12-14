"""Pytest fixtures."""

import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

os.environ.setdefault(
    "JWT_SECRET",
    "test-jwt-secret-key-minimum-sixteen",
)
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/hoops_test",
)
os.environ.setdefault("USER_ACTIVITY_LOGGING_ENABLED", "false")
os.environ.setdefault("SUBSCRIPTION_TRIAL_EXPIRE_JOB_ENABLED", "false")

from app.core.security import create_access_token
from app.db.session import get_db
from app.dependencies.colors import get_color_service
from app.dependencies.drills import get_drill_service
from app.dependencies.vectors import get_vector_service
from app.main import app
from app.schemas.pagination import PaginationParams, build_paginated_data
from app.schemas.color import ColorListData, ColorMutationData, build_color_list_data
from app.schemas.drill import DrillMutationData
from app.schemas.vector import VectorListData, VectorMutationData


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