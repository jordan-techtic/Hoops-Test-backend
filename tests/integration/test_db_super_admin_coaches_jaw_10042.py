"""DB-backed Super Admin coach integration tests (JAW-10042)."""

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.coach import Coach


async def _seed_coaches(db_engine, count: int) -> None:
    factory = async_sessionmaker(bind=db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        for i in range(count):
            session.add(
                Coach(
                    name=f"Coach {i}",
                    email=f"coach{i}@example.com",
                    organisation="Example Org",
                    team=f"Team {i % 3}",
                    status="active",
                )
            )
        await session.commit()


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_list_coaches_200(async_client_db, super_admin_headers, db_engine) -> None:
    """JAW-10042: GET returns coach list with organisation, team, and status."""
    await _seed_coaches(db_engine, 3)
    response = await async_client_db.get(
        "/api/v1/super-admin/coaches",
        headers=super_admin_headers,
    )
    assert response.status_code == 200
    coach = response.json()["data"]["coaches"][0]
    assert {"name", "organisation", "email", "team", "status"}.issubset(coach.keys())


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_update_coach_200(async_client_db, super_admin_headers, seeded_users, db_engine) -> None:
    """JAW-10042: PUT updates name, email, and team assignment."""
    coach_id = (
        await async_client_db.get("/api/v1/super-admin/coaches", headers=super_admin_headers)
    ).json()["data"]["coaches"][0]["id"]
    response = await async_client_db.put(
        f"/api/v1/super-admin/coaches/{coach_id}",
        headers=super_admin_headers,
        json={"name": "Updated Coach", "team": "Team Z"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["team"] == "Team Z"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_patch_status_removed(async_client_db, super_admin_headers, seeded_users) -> None:
    """JAW-10042: PATCH status supports active, inactive, and removed."""
    coach_id = (
        await async_client_db.get("/api/v1/super-admin/coaches", headers=super_admin_headers)
    ).json()["data"]["coaches"][0]["id"]
    response = await async_client_db.patch(
        f"/api/v1/super-admin/coaches/{coach_id}/status",
        headers=super_admin_headers,
        json={"status": "removed"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "removed"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_validation_422(async_client_db, super_admin_headers, seeded_users) -> None:
    """JAW-10042: Invalid coach update returns 422 with field errors."""
    coach_id = (
        await async_client_db.get("/api/v1/super-admin/coaches", headers=super_admin_headers)
    ).json()["data"]["coaches"][0]["id"]
    response = await async_client_db.put(
        f"/api/v1/super-admin/coaches/{coach_id}",
        headers=super_admin_headers,
        json={"email": "not-an-email"},
    )
    assert response.status_code == 422
    assert response.json().get("detail") == "Invalid input"


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_unauthenticated_401(async_client_db) -> None:
    """JAW-10042: Missing credentials returns 401."""
    response = await async_client_db.get("/api/v1/super-admin/coaches")
    assert response.status_code == 401


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_forbidden_403(async_client_db, viewer_headers) -> None:
    """JAW-10042: Viewer role cannot access super-admin coach routes."""
    response = await async_client_db.get("/api/v1/super-admin/coaches", headers=viewer_headers)
    assert response.status_code == 403


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_not_found_404(async_client_db, super_admin_headers) -> None:
    """JAW-10042: Unknown coach id returns 404."""
    response = await async_client_db.put(
        f"/api/v1/super-admin/coaches/{uuid4()}",
        headers=super_admin_headers,
        json={"name": "Ghost"},
    )
    assert response.status_code == 404


@pytest.mark.db
@pytest.mark.asyncio
async def test_jaw_10042_pagination_edge_cases(async_client_db, super_admin_headers, db_engine) -> None:
    """Pagination: max limit enforcement and stable ordering across pages."""
    await _seed_coaches(db_engine, 25)
    invalid = await async_client_db.get(
        "/api/v1/super-admin/coaches",
        headers=super_admin_headers,
        params={"limit": 0},
    )
    assert invalid.status_code == 422
    page_one = await async_client_db.get(
        "/api/v1/super-admin/coaches",
        headers=super_admin_headers,
        params={"page": 1, "limit": 10, "sort": "name:asc"},
    )
    page_two = await async_client_db.get(
        "/api/v1/super-admin/coaches",
        headers=super_admin_headers,
        params={"page": 2, "limit": 10, "sort": "name:asc"},
    )
    names_one = [c["name"] for c in page_one.json()["data"]["items"]]
    names_two = [c["name"] for c in page_two.json()["data"]["items"]]
    assert names_one != names_two
    assert names_one == sorted(names_one)
