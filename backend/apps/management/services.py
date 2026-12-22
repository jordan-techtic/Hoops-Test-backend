from __future__ import annotations

import math
import re
from typing import Any

from django.db import transaction
from django.db.models import ProtectedError, QuerySet

from apps.management.models import Category

CATEGORIES_PAGE_SIZE = 6
PAGE_PATTERN = re.compile(r"[1-9][0-9]*")
PAGE_MAX_DIGITS = 9
INVALID_PAGE_MESSAGE = "Invalid page: must be a positive whole number (1, 2, 3, ...)."
INVALID_FILTER_MESSAGE = "Invalid filter."
CATEGORY_REFERENCED_MESSAGE = (
    "This category is referenced by an activity type and cannot be deleted."
)


class CategoryListValidationError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class CategoryNotFoundError(Exception):
    pass


class CategoryReferencedError(Exception):
    def __init__(self, detail: str = CATEGORY_REFERENCED_MESSAGE) -> None:
        self.detail = detail
        super().__init__(detail)


class CategorySaveError(Exception):
    pass


def format_created_date(value) -> str:
    return value.isoformat().replace("+00:00", "Z")


def serialize_category(category: Category) -> dict[str, Any]:
    return {
        "id": category.pk,
        "name": category.name,
        "description": category.description or "",
        "status": category.status,
        "created_date": format_created_date(category.created_date),
    }


def _validate_optional_query_text(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    if "\x00" in value:
        raise CategoryListValidationError(f"Invalid {label}.")
    return value


def parse_active_only(raw: str | None) -> bool | None:
    if raw is None or raw == "":
        return None
    if raw == "true":
        return True
    if raw == "false":
        return False
    raise CategoryListValidationError(INVALID_FILTER_MESSAGE)


def parse_page(page_raw: str | None, filtered_total: int) -> int:
    if page_raw is None or page_raw == "":
        page = 1
    else:
        if not PAGE_PATTERN.fullmatch(page_raw):
            raise CategoryListValidationError(INVALID_PAGE_MESSAGE)
        if len(page_raw) > PAGE_MAX_DIGITS:
            raise CategoryListValidationError("Page out of range.")
        page = int(page_raw)

    max_page = max(1, math.ceil(filtered_total / CATEGORIES_PAGE_SIZE))
    if filtered_total > 0 and page > max_page:
        raise CategoryListValidationError("Page out of range.")
    if filtered_total == 0 and page > 1:
        raise CategoryListValidationError("Page out of range.")
    return page


def build_filtered_category_queryset(
    *,
    search: str | None,
    active_only: bool | None,
) -> QuerySet[Category]:
    _validate_optional_query_text(search, "search")
    queryset = Category.objects.all()
    if search:
        queryset = queryset.filter(name__icontains=search)
    if active_only is True:
        queryset = queryset.filter(status=True)
    elif active_only is False:
        queryset = queryset.filter(status=False)
    return queryset.order_by("id")


def paginate_categories(queryset: QuerySet[Category], page: int) -> list[Category]:
    start = (page - 1) * CATEGORIES_PAGE_SIZE
    end = start + CATEGORIES_PAGE_SIZE
    return list(queryset[start:end])


@transaction.atomic
def create_category(*, name: str, description: str) -> Category:
    try:
        return Category.objects.create(name=name, description=description, status=True)
    except Exception as exc:
        raise CategorySaveError() from exc


@transaction.atomic
def update_category(category_id: int, *, fields: dict[str, Any]) -> Category:
    try:
        category = Category.objects.select_for_update().get(pk=category_id)
    except Category.DoesNotExist as exc:
        raise CategoryNotFoundError() from exc

    if not fields:
        return category

    for field, value in fields.items():
        setattr(category, field, value)
    try:
        category.save(update_fields=list(fields.keys()))
    except Exception as exc:
        raise CategorySaveError() from exc
    return category


@transaction.atomic
def update_category_status(category_id: int, *, status_value: bool) -> Category:
    try:
        category = Category.objects.select_for_update().get(pk=category_id)
    except Category.DoesNotExist as exc:
        raise CategoryNotFoundError() from exc

    if category.status == status_value:
        return category

    category.status = status_value
    try:
        category.save(update_fields=["status"])
    except Exception as exc:
        raise CategorySaveError() from exc
    return category


@transaction.atomic
def delete_category(category_id: int) -> None:
    try:
        category = Category.objects.select_for_update().get(pk=category_id)
    except Category.DoesNotExist as exc:
        raise CategoryNotFoundError() from exc

    try:
        category.delete()
    except ProtectedError as exc:
        raise CategoryReferencedError() from exc
    except Exception as exc:
        raise CategorySaveError() from exc
