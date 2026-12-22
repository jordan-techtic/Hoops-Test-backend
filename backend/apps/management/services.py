from __future__ import annotations

import csv
import io
import math
import re
from datetime import date
from typing import Any

from django.db import connection, transaction
from django.db.models import ProtectedError, QuerySet

from apps.management.models import ActivityType, Category, Holiday
from apps.management.serializers import (
    END_BEFORE_START_MESSAGE,
    INACTIVE_CATEGORY_MESSAGE,
    INVALID_CATEGORY_MESSAGE,
)

CATEGORIES_PAGE_SIZE = 6
HOLIDAYS_PAGE_SIZE = 6
ACTIVITY_TYPES_PAGE_SIZE = 6
PAGE_PATTERN = re.compile(r"[1-9][0-9]*")
PAGE_MAX_DIGITS = 9
INVALID_PAGE_MESSAGE = "Invalid page: must be a positive whole number (1, 2, 3, ...)."
INVALID_FILTER_MESSAGE = "Invalid filter."
CATEGORY_REFERENCED_MESSAGE = (
    "This category is referenced by an activity type and cannot be deleted."
)
ACTIVITY_TYPE_REFERENCED_MESSAGE = (
    "This activity type is referenced by a scheduled activity and cannot be deleted."
)
HOLIDAY_IMPORT_LOCK_KEY = 872_451_003
CSV_HEADERS = ("name", "start_date", "end_date", "status")
SUPPORTED_CSV_CONTENT_TYPES = frozenset({"text/csv", "application/csv"})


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


def parse_page(
    page_raw: str | None,
    filtered_total: int,
    page_size: int = CATEGORIES_PAGE_SIZE,
) -> int:
    if page_raw is None or page_raw == "":
        page = 1
    else:
        if not PAGE_PATTERN.fullmatch(page_raw):
            raise CategoryListValidationError(INVALID_PAGE_MESSAGE)
        if len(page_raw) > PAGE_MAX_DIGITS:
            raise CategoryListValidationError("Page out of range.")
        page = int(page_raw)

    max_page = max(1, math.ceil(filtered_total / page_size))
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


class HolidayNotFoundError(Exception):
    pass


class HolidaySaveError(Exception):
    pass


class HolidayValidationError(Exception):
    def __init__(self, errors: dict[str, list[str]]) -> None:
        self.errors = errors
        super().__init__(errors)


class HolidayImportError(Exception):
    def __init__(self, row_errors: list[dict[str, Any]]) -> None:
        self.row_errors = row_errors
        super().__init__(row_errors)


def serialize_holiday(holiday: Holiday) -> dict[str, Any]:
    return {
        "id": holiday.pk,
        "name": holiday.name,
        "start_date": holiday.start_date.isoformat(),
        "end_date": holiday.end_date.isoformat(),
        "status": holiday.status,
    }


def build_filtered_holiday_queryset(*, search: str | None) -> QuerySet[Holiday]:
    _validate_optional_query_text(search, "search")
    queryset = Holiday.objects.all()
    if search:
        queryset = queryset.filter(name__icontains=search)
    return queryset.order_by("id")


def paginate_holidays(queryset: QuerySet[Holiday], page: int) -> list[Holiday]:
    start = (page - 1) * HOLIDAYS_PAGE_SIZE
    end = start + HOLIDAYS_PAGE_SIZE
    return list(queryset[start:end])


def _reject_end_before_start(start_date: date, end_date: date) -> None:
    if end_date < start_date:
        raise HolidayValidationError({"end_date": [END_BEFORE_START_MESSAGE]})


@transaction.atomic
def create_holiday(*, name: str, start_date: date, end_date: date) -> Holiday:
    _reject_end_before_start(start_date, end_date)
    try:
        return Holiday.objects.create(
            name=name,
            start_date=start_date,
            end_date=end_date,
            status=True,
        )
    except Exception as exc:
        raise HolidaySaveError() from exc


@transaction.atomic
def update_holiday(holiday_id: int, *, fields: dict[str, Any]) -> Holiday:
    try:
        holiday = Holiday.objects.select_for_update().get(pk=holiday_id)
    except Holiday.DoesNotExist as exc:
        raise HolidayNotFoundError() from exc

    if not fields:
        return holiday

    start_date = fields.get("start_date", holiday.start_date)
    end_date = fields.get("end_date", holiday.end_date)
    _reject_end_before_start(start_date, end_date)

    for field, value in fields.items():
        setattr(holiday, field, value)
    try:
        holiday.save(update_fields=list(fields.keys()))
    except Exception as exc:
        raise HolidaySaveError() from exc
    return holiday


@transaction.atomic
def update_holiday_status(holiday_id: int, *, status_value: bool) -> Holiday:
    try:
        holiday = Holiday.objects.select_for_update().get(pk=holiday_id)
    except Holiday.DoesNotExist as exc:
        raise HolidayNotFoundError() from exc

    if holiday.status == status_value:
        return holiday

    holiday.status = status_value
    try:
        holiday.save(update_fields=["status"])
    except Exception as exc:
        raise HolidaySaveError() from exc
    return holiday


@transaction.atomic
def delete_holiday(holiday_id: int) -> None:
    try:
        holiday = Holiday.objects.select_for_update().get(pk=holiday_id)
    except Holiday.DoesNotExist as exc:
        raise HolidayNotFoundError() from exc

    try:
        holiday.delete()
    except Exception as exc:
        raise HolidaySaveError() from exc


def is_supported_csv_upload(upload) -> bool:
    name = (getattr(upload, "name", "") or "").lower()
    content_type = (getattr(upload, "content_type", "") or "").split(";")[0].strip().lower()
    if name.endswith(".csv"):
        return True
    return content_type in SUPPORTED_CSV_CONTENT_TYPES


def _duplicate_key(name: str, start_date: date, end_date: date) -> tuple[str, date, date]:
    return (name.casefold(), start_date, end_date)


def _parse_csv_date(raw: str, *, field: str, row: int) -> date | dict[str, Any]:
    value = raw.strip()
    if not value:
        return {"row": row, "field": field, "message": "This field may not be blank."}
    try:
        return date.fromisoformat(value)
    except ValueError:
        return {"row": row, "field": field, "message": "Enter a valid ISO date (YYYY-MM-DD)."}


def _parse_csv_status(raw: str, *, row: int) -> bool | dict[str, Any]:
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    if not value:
        return {"row": row, "field": "status", "message": "This field may not be blank."}
    return {"row": row, "field": "status", "message": "Status must be true or false."}


def _parse_csv_name(raw: str, *, row: int) -> str | dict[str, Any]:
    name = raw.strip()
    if not name:
        return {"row": row, "field": "name", "message": "This field may not be blank."}
    return name


def _read_upload_text(upload) -> str:
    upload.seek(0)
    raw = upload.read()
    if isinstance(raw, str):
        return raw
    if not isinstance(raw, bytes | bytearray):
        raw = bytes(raw)
    return bytes(raw).decode("utf-8-sig")


def _lock_holiday_imports() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [HOLIDAY_IMPORT_LOCK_KEY])


def _row_is_empty(row: dict[str, str | None]) -> bool:
    return all(not (value or "").strip() for value in row.values())


@transaction.atomic
def import_holidays_csv(upload) -> int:
    try:
        text = _read_upload_text(upload)
    except UnicodeDecodeError as exc:
        raise HolidayImportError(
            [{"row": 1, "field": "file", "message": "File is not valid UTF-8 CSV."}]
        ) from exc

    if text.strip() == "":
        raise HolidayImportError(
            [{"row": 1, "field": "file", "message": "CSV file is empty."}]
        )

    try:
        reader = csv.DictReader(io.StringIO(text))
    except csv.Error as exc:
        raise HolidayImportError(
            [{"row": 1, "field": "file", "message": "CSV file is malformed."}]
        ) from exc

    headers = [header.strip().lower() if header else "" for header in (reader.fieldnames or [])]
    if set(headers) != set(CSV_HEADERS) or len(headers) != len(CSV_HEADERS):
        raise HolidayImportError(
            [
                {
                    "row": 1,
                    "field": "header",
                    "message": "CSV must include columns name, start_date, end_date, status.",
                }
            ]
        )

    _lock_holiday_imports()
    existing_keys = {
        _duplicate_key(holiday.name, holiday.start_date, holiday.end_date)
        for holiday in Holiday.objects.select_for_update().all()
    }

    row_errors: list[dict[str, Any]] = []
    pending: list[Holiday] = []
    seen_in_file: set[tuple[str, date, date]] = set()

    try:
        rows = list(reader)
    except csv.Error as exc:
        raise HolidayImportError(
            [{"row": 1, "field": "file", "message": "CSV file is malformed."}]
        ) from exc

    for index, raw_row in enumerate(rows, start=2):
        row = {
            (key.strip().lower() if key else ""): (value if value is not None else "")
            for key, value in raw_row.items()
        }
        if _row_is_empty(row):
            continue

        name_result = _parse_csv_name(row.get("name", ""), row=index)
        start_result = _parse_csv_date(row.get("start_date", ""), field="start_date", row=index)
        end_result = _parse_csv_date(row.get("end_date", ""), field="end_date", row=index)
        status_result = _parse_csv_status(row.get("status", ""), row=index)

        row_invalid = False
        for result in (name_result, start_result, end_result, status_result):
            if isinstance(result, dict):
                row_errors.append(result)
                row_invalid = True

        if row_invalid:
            continue
        if not (
            isinstance(name_result, str)
            and isinstance(start_result, date)
            and isinstance(end_result, date)
            and isinstance(status_result, bool)
        ):
            continue

        name = name_result
        start_date = start_result
        end_date = end_result
        status_value = status_result
        if end_date < start_date:
            row_errors.append(
                {"row": index, "field": "end_date", "message": END_BEFORE_START_MESSAGE}
            )
            continue

        key = _duplicate_key(name, start_date, end_date)
        if key in existing_keys or key in seen_in_file:
            row_errors.append(
                {
                    "row": index,
                    "field": "name",
                    "message": "Duplicate holiday with the same name and dates.",
                }
            )
            continue

        seen_in_file.add(key)
        pending.append(
            Holiday(
                name=name,
                start_date=start_date,
                end_date=end_date,
                status=status_value,
            )
        )

    if row_errors:
        raise HolidayImportError(row_errors)

    try:
        Holiday.objects.bulk_create(pending)
    except Exception as exc:
        raise HolidaySaveError() from exc

    return len(pending)


class ActivityTypeNotFoundError(Exception):
    pass


class ActivityTypeSaveError(Exception):
    pass


class ActivityTypeReferencedError(Exception):
    def __init__(self, detail: str = ACTIVITY_TYPE_REFERENCED_MESSAGE) -> None:
        self.detail = detail
        super().__init__(detail)


class ActivityTypeValidationError(Exception):
    def __init__(self, errors: dict[str, list[str]]) -> None:
        self.errors = errors
        super().__init__(errors)


def serialize_activity_type(activity_type: ActivityType) -> dict[str, Any]:
    category = activity_type.category
    return {
        "id": activity_type.pk,
        "name": activity_type.name,
        "icon": activity_type.icon,
        "description": activity_type.description,
        "category": None if category is None else {"id": category.pk, "name": category.name},
        "color": activity_type.color,
        "status": activity_type.status,
        "created_date": format_created_date(activity_type.created_date),
    }


def build_filtered_activity_type_queryset(*, search: str | None) -> QuerySet[ActivityType]:
    _validate_optional_query_text(search, "search")
    queryset = ActivityType.objects.select_related("category").all()
    if search:
        queryset = queryset.filter(name__icontains=search)
    return queryset.order_by("id")


def paginate_activity_types(queryset: QuerySet[ActivityType], page: int) -> list[ActivityType]:
    start = (page - 1) * ACTIVITY_TYPES_PAGE_SIZE
    end = start + ACTIVITY_TYPES_PAGE_SIZE
    return list(queryset[start:end])


def _resolve_category(
    category_id: int | None, *, current_category_id: int | None
) -> Category | None:
    if category_id is None:
        return None
    try:
        category = Category.objects.get(pk=category_id)
    except Category.DoesNotExist as exc:
        raise ActivityTypeValidationError({"category_id": [INVALID_CATEGORY_MESSAGE]}) from exc
    if not category.status and category.pk != current_category_id:
        raise ActivityTypeValidationError({"category_id": [INACTIVE_CATEGORY_MESSAGE]})
    return category


@transaction.atomic
def create_activity_type(
    *,
    name: str,
    icon: str | None = None,
    description: str | None = None,
    category_id: int | None = None,
    color: str | None = None,
) -> ActivityType:
    category = _resolve_category(category_id, current_category_id=None)
    try:
        return ActivityType.objects.create(
            name=name,
            icon=icon,
            description=description,
            category=category,
            color=color,
            status=True,
        )
    except Exception as exc:
        raise ActivityTypeSaveError() from exc


@transaction.atomic
def update_activity_type(activity_type_id: int, *, fields: dict[str, Any]) -> ActivityType:
    try:
        activity_type = (
            ActivityType.objects.select_related("category")
            .select_for_update(of=("self",))
            .get(pk=activity_type_id)
        )
    except ActivityType.DoesNotExist as exc:
        raise ActivityTypeNotFoundError() from exc

    if not fields:
        return activity_type

    update_fields: list[str] = []
    if "category_id" in fields:
        current_category_id = activity_type.category_id
        activity_type.category = _resolve_category(
            fields["category_id"],
            current_category_id=current_category_id,
        )
        update_fields.append("category")

    for field in ("name", "icon", "description", "color", "status"):
        if field in fields:
            setattr(activity_type, field, fields[field])
            update_fields.append(field)

    if not update_fields:
        return activity_type

    try:
        activity_type.save(update_fields=update_fields)
    except Exception as exc:
        raise ActivityTypeSaveError() from exc
    return activity_type


@transaction.atomic
def update_activity_type_status(activity_type_id: int, *, status_value: bool) -> ActivityType:
    try:
        activity_type = ActivityType.objects.select_for_update().get(pk=activity_type_id)
    except ActivityType.DoesNotExist as exc:
        raise ActivityTypeNotFoundError() from exc

    if activity_type.status == status_value:
        return activity_type

    activity_type.status = status_value
    try:
        activity_type.save(update_fields=["status"])
    except Exception as exc:
        raise ActivityTypeSaveError() from exc
    return activity_type


@transaction.atomic
def delete_activity_type(activity_type_id: int) -> None:
    try:
        activity_type = ActivityType.objects.select_for_update().get(pk=activity_type_id)
    except ActivityType.DoesNotExist as exc:
        raise ActivityTypeNotFoundError() from exc

    try:
        activity_type.delete()
    except ProtectedError as exc:
        raise ActivityTypeReferencedError() from exc
    except Exception as exc:
        raise ActivityTypeSaveError() from exc
