"""Organisation business logic for Super Admin."""

from __future__ import annotations

import uuid

from sqlalchemy.exc import IntegrityError

from app.exceptions.http import ConflictError, NotFoundError
from app.models.organisation import Organisation
from app.repositories.organisation_repository import OrganisationRepository
from app.schemas.organisation import (
    OrganisationCreateRequest,
    OrganisationListData,
    OrganisationResponse,
    OrganisationStatusPatchRequest,
    OrganisationUpdateRequest,
)
from app.schemas.pagination import PaginationMeta


class OrganisationService:
    """Super Admin organisation management use cases."""

    def __init__(self, repository: OrganisationRepository) -> None:
        """Inject organisation repository."""
        self._repository = repository

    @staticmethod
    def _to_response(organisation: Organisation) -> OrganisationResponse:
        """Map ORM model to API response."""
        status = "active" if organisation.active else "inactive"
        description = f"{organisation.contact_name} — {organisation.address}"
        return OrganisationResponse(
            id=organisation.id,
            name=organisation.name,
            contact_name=organisation.contact_name,
            email=organisation.email,
            phone_number=organisation.phone_number,
            phone=organisation.phone_number,
            address=organisation.address,
            subscription_type=organisation.subscription_type,
            active=organisation.active,
            status=status,
            description=description,
        )

    async def list_organisations(
        self,
        *,
        page: int,
        limit: int,
        search: str | None,
    ) -> OrganisationListData:
        """Return a paginated organisation collection."""
        total = await self._repository.count(search=search)
        rows = await self._repository.list_page(page=page, limit=limit, search=search)
        organisations = [self._to_response(row) for row in rows]
        meta = PaginationMeta.from_totals(total=total, page=page, limit=limit)
        return OrganisationListData(
            organisations=organisations,
            items=organisations,
            total=meta.total,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )

    async def create_organisation(
        self,
        payload: OrganisationCreateRequest,
    ) -> OrganisationResponse:
        """Create a new organisation."""
        organisation = Organisation(
            name=payload.name.strip(),
            contact_name=payload.contact_name.strip(),
            email=str(payload.email).lower(),
            phone_number=payload.phone_number,
            address=payload.address.strip(),
            subscription_type=payload.subscription_type.value,
            active=True,
        )
        try:
            saved = await self._repository.create(organisation)
        except IntegrityError as exc:
            raise ConflictError(
                message="An organisation with this name already exists.",
                details={"field": "name"},
            ) from exc
        return self._to_response(saved)

    async def update_organisation(
        self,
        organisation_id: uuid.UUID,
        payload: OrganisationUpdateRequest,
    ) -> OrganisationResponse:
        """Update organisation details."""
        organisation = await self._get_or_404(organisation_id)
        updates = payload.model_dump(exclude_unset=True)
        if "email" in updates and updates["email"] is not None:
            updates["email"] = str(updates["email"]).lower()
        if "subscription_type" in updates and updates["subscription_type"] is not None:
            updates["subscription_type"] = updates["subscription_type"].value
        for field, value in updates.items():
            if field == "name" and isinstance(value, str):
                value = value.strip()
            if field == "contact_name" and isinstance(value, str):
                value = value.strip()
            if field == "address" and isinstance(value, str):
                value = value.strip()
            setattr(organisation, field, value)
        try:
            saved = await self._repository.save(organisation)
        except IntegrityError as exc:
            raise ConflictError(
                message="An organisation with this name already exists.",
                details={"field": "name"},
            ) from exc
        return self._to_response(saved)

    async def set_status(
        self,
        organisation_id: uuid.UUID,
        payload: OrganisationStatusPatchRequest,
    ) -> OrganisationResponse:
        """Activate or deactivate an organisation."""
        organisation = await self._get_or_404(organisation_id)
        organisation.active = payload.active
        saved = await self._repository.save(organisation)
        return self._to_response(saved)

    async def delete_organisation(self, organisation_id: uuid.UUID) -> None:
        """Permanently delete an organisation."""
        organisation = await self._get_or_404(organisation_id)
        await self._repository.delete(organisation)

    async def _get_or_404(self, organisation_id: uuid.UUID) -> Organisation:
        """Load organisation or raise NotFoundError."""
        organisation = await self._repository.get_by_id(organisation_id)
        if organisation is None:
            raise NotFoundError("Organisation not found.")
        return organisation