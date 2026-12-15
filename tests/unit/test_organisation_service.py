"""Unit tests for organisation service."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.exceptions.http import ConflictError, NotFoundError
from app.models.organisation import Organisation
from app.schemas.organisation import (
    OrganisationCreateRequest,
    SubscriptionType,
)
from app.services.organisation_service import OrganisationService


@pytest.mark.asyncio
async def test_create_maps_conflict_from_integrity_error() -> None:
    """Duplicate organisation name raises ConflictError."""
    repo = MagicMock()
    repo.create = AsyncMock(side_effect=IntegrityError("insert", {}, Exception()))
    service = OrganisationService(repo)
    payload = OrganisationCreateRequest(
        name="Dup Org",
        contact_name="Jane",
        email="jane@example.com",
        phone_number="123-456-7890",
        address="1 Main St",
        subscription_type=SubscriptionType.PREMIUM,
    )
    with pytest.raises(ConflictError) as exc_info:
        await service.create_organisation(payload)
    assert exc_info.value.code == "CONFLICT"


@pytest.mark.asyncio
async def test_get_or_404_raises_not_found() -> None:
    """Missing organisation returns NotFoundError."""
    repo = MagicMock()
    repo.get_by_id = AsyncMock(return_value=None)
    service = OrganisationService(repo)
    with pytest.raises(NotFoundError):
        await service.delete_organisation(uuid4())


@pytest.mark.asyncio
async def test_to_response_includes_status_field() -> None:
    """Response includes active flag and status string."""
    org = Organisation(
        id=uuid4(),
        name="Acme",
        contact_name="Bob",
        email="bob@acme.com",
        phone_number="123-456-7890",
        address="Addr",
        subscription_type="premium",
        active=False,
    )
    response = OrganisationService._to_response(org)
    assert response.status == "inactive"
    assert response.phone == response.phone_number
    assert response.description == "Bob — Addr"