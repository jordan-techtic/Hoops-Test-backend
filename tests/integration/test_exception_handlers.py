"""Integration tests for global exception handling."""

from fastapi import APIRouter, FastAPI, status
from fastapi.testclient import TestClient

from app.exceptions.handlers import register_exception_handlers
from app.exceptions.http import NotFoundException, UnauthorizedException


def _build_test_app() -> FastAPI:
    """Create a minimal app with the same exception handlers as production."""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    router = APIRouter()

    @router.get("/not-found")
    async def _not_found() -> None:
        raise NotFoundException("Item missing")

    @router.get("/unauthorized")
    async def _unauthorized() -> None:
        raise UnauthorizedException()

    test_app.include_router(router)
    return test_app


def test_not_found_returns_detail_envelope() -> None:
    """404 responses use the standard detail envelope."""
    client = TestClient(_build_test_app())
    response = client.get("/not-found")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    detail = response.json()["detail"]
    assert detail["code"] == "NOT_FOUND"
    assert "message" in detail


def test_unauthorized_returns_detail_envelope() -> None:
    """401 responses use the standard detail envelope."""
    client = TestClient(_build_test_app())
    response = client.get("/unauthorized")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    detail = response.json()["detail"]
    assert detail["code"] == "UNAUTHORIZED"