from __future__ import annotations

from datetime import date
from typing import Any

from django.db.models import F, QuerySet
from django.db.models.functions import Coalesce

from apps.calendar.models import Activity, CalendarOverlay, Observance

MAX_RANGE_DAYS = 366
FILTERABLE_ACTIVITY_TYPES = frozenset({Activity.ActivityType.CONTENT})


class CalendarQueryValidationError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


def parse_iso_date(value: str | None, field_name: str) -> date:
    if value is None or value == "":
        raise CalendarQueryValidationError(f"{field_name} is required.")
    if not isinstance(value, str):
        raise CalendarQueryValidationError(f"Invalid {field_name}.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise CalendarQueryValidationError(f"Invalid {field_name}.") from exc


def parse_calendar_list_params(
    query_params: dict[str, Any],
) -> tuple[date, date, str | None]:
    start = parse_iso_date(query_params.get("start"), "start")
    end = parse_iso_date(query_params.get("end"), "end")
    if start > end:
        raise CalendarQueryValidationError("start must not be after end.")
    inclusive_days = (end - start).days + 1
    if inclusive_days > MAX_RANGE_DAYS:
        raise CalendarQueryValidationError(
            "Date range must not exceed 366 inclusive days."
        )
    activity_type = query_params.get("activity_type")
    if activity_type is None or activity_type == "":
        activity_type = None
    elif activity_type not in FILTERABLE_ACTIVITY_TYPES:
        raise CalendarQueryValidationError("Unsupported activity_type.")
    return start, end, activity_type


def scheduled_activities_overlapping(
    start: date,
    end: date,
    activity_type: str | None = None,
) -> QuerySet[Activity]:
    effective_end = Coalesce(F("end_date"), F("start_date"))
    queryset = (
        Activity.objects.filter(status=Activity.Status.SCHEDULED)
        .annotate(_effective_end=effective_end)
        .filter(start_date__lte=end, _effective_end__gte=start)
        .order_by("start_date", "id")
    )
    if activity_type is not None:
        queryset = queryset.filter(activity_type=activity_type)
    return queryset


def get_scheduled_activity(activity_id) -> Activity | None:
    return Activity.objects.filter(
        pk=activity_id,
        status=Activity.Status.SCHEDULED,
    ).first()


def parse_annotation_range_params(
    query_params: dict[str, Any],
) -> tuple[date, date]:
    start_date = parse_iso_date(query_params.get("start_date"), "start_date")
    end_date = parse_iso_date(query_params.get("end_date"), "end_date")
    if start_date > end_date:
        raise CalendarQueryValidationError("start_date must not be after end_date.")
    return start_date, end_date


def observances_in_range(start_date: date, end_date: date) -> QuerySet[Observance]:
    return Observance.objects.filter(
        date__gte=start_date,
        date__lte=end_date,
    ).order_by("date", "id")


def overlays_overlapping_range(
    start_date: date,
    end_date: date,
) -> QuerySet[CalendarOverlay]:
    return CalendarOverlay.objects.filter(
        start_date__lte=end_date,
        end_date__gte=start_date,
    ).order_by("start_date", "id")