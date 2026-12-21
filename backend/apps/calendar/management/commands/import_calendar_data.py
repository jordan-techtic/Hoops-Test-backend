import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.calendar.models import Activity, CalendarOverlay, Observance

REQUIRED_ACTIVITY_KEYS = {
    "title",
    "start_date",
    "activity_type",
    "status",
}


class Command(BaseCommand):
    help = (
        "Import scheduled activities, observances, and calendar overlays from a JSON file. "
        "Use for initial data loads or sync jobs; does not update existing rows by id."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            type=str,
            help="Path to JSON file with optional activities, observances, and overlays arrays.",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.is_file():
            raise CommandError(f'File not found: "{path}".')

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f"Could not read calendar data: {exc}") from exc

        if not isinstance(payload, dict):
            raise CommandError("Root JSON value must be an object.")

        created = {"activities": 0, "observances": 0, "overlays": 0}
        with transaction.atomic():
            created["activities"] = self._import_activities(payload.get("activities", []))
            created["observances"] = self._import_observances(payload.get("observances", []))
            created["overlays"] = self._import_overlays(payload.get("overlays", []))

        self.stdout.write(
            self.style.SUCCESS(
                "Imported "
                f'{created["activities"]} activities, '
                f'{created["observances"]} observances, '
                f'{created["overlays"]} overlays.'
            )
        )

    def _import_activities(self, rows: object) -> int:
        if not isinstance(rows, list):
            raise CommandError('"activities" must be an array.')
        count = 0
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise CommandError(f"Activity at index {index} must be an object.")
            missing = REQUIRED_ACTIVITY_KEYS - row.keys()
            if missing:
                raise CommandError(
                    f"Activity at index {index} is missing fields: {', '.join(sorted(missing))}."
                )
            Activity.objects.create(
                title=row["title"],
                status=row["status"],
                activity_type=row["activity_type"],
                start_date=self._parse_date(row["start_date"], f"activities[{index}].start_date"),
                end_date=self._optional_date(row.get("end_date"), f"activities[{index}].end_date"),
                campaign_code=row.get("campaign_code", ""),
                event=row.get("event"),
                event_cover_url=row.get("event_cover_url"),
                description=row.get("description"),
                ab_testing=row.get("ab_testing"),
                disabled=row.get("disabled"),
                active_subscribers=row.get("active_subscribers"),
                estimated_recipients=row.get("estimated_recipients"),
                estimated_revenue_amount=self._optional_decimal(
                    row.get("estimated_revenue_amount")
                ),
                estimated_revenue_currency=row.get("estimated_revenue_currency"),
                conversion_value=self._optional_decimal(row.get("conversion_value")),
            )
            count += 1
        return count

    def _import_observances(self, rows: object) -> int:
        if not isinstance(rows, list):
            raise CommandError('"observances" must be an array.')
        count = 0
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise CommandError(f"Observance at index {index} must be an object.")
            if "name" not in row or "date" not in row:
                raise CommandError(f"Observance at index {index} requires name and date.")
            Observance.objects.create(
                name=row["name"],
                date=self._parse_date(row["date"], f"observances[{index}].date"),
            )
            count += 1
        return count

    def _import_overlays(self, rows: object) -> int:
        if not isinstance(rows, list):
            raise CommandError('"overlays" must be an array.')
        count = 0
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise CommandError(f"Overlay at index {index} must be an object.")
            for key in ("label", "color", "start_date", "end_date"):
                if key not in row:
                    raise CommandError(f"Overlay at index {index} is missing {key}.")
            CalendarOverlay.objects.create(
                label=row["label"],
                color=row["color"],
                start_date=self._parse_date(row["start_date"], f"overlays[{index}].start_date"),
                end_date=self._parse_date(row["end_date"], f"overlays[{index}].end_date"),
            )
            count += 1
        return count

    def _parse_date(self, value: object, field_label: str) -> date:
        if not isinstance(value, str):
            raise CommandError(f"Invalid date for {field_label}.")
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise CommandError(f"Invalid date for {field_label}.") from exc

    def _optional_date(self, value: object, field_label: str) -> date | None:
        if value is None:
            return None
        return self._parse_date(value, field_label)

    def _optional_decimal(self, value: object) -> Decimal | None:
        if value is None:
            return None
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise CommandError("Invalid decimal value in import file.") from exc