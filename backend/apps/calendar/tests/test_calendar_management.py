import json
import os

from django.contrib import admin
from django.core.management import call_command
from django.test import TestCase

from apps.calendar.models import Activity, CalendarOverlay, Observance


class ImportCalendarDataCommandTestCase(TestCase):
    def test_import_creates_rows_from_json_file(self):
        payload = {
            "activities": [
                {
                    "title": "Imported",
                    "status": "scheduled",
                    "activity_type": "content",
                    "start_date": "2026-09-01",
                    "end_date": "2026-09-07",
                    "campaign_code": "IMP-01",
                }
            ],
            "observances": [{"name": "Imported Day", "date": "2026-09-11"}],
            "overlays": [
                {
                    "label": "Imported overlay",
                    "color": "#AABBCC",
                    "start_date": "2026-09-01",
                    "end_date": "2026-09-30",
                }
            ],
        }
        path = self._write_temp_json(payload)
        try:
            call_command("import_calendar_data", str(path))
        finally:
            os.unlink(path)
        self.assertEqual(Activity.objects.count(), 1)
        self.assertEqual(Observance.objects.count(), 1)
        self.assertEqual(CalendarOverlay.objects.count(), 1)

    def _write_temp_json(self, payload: dict):
        import tempfile

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as handle:
            json.dump(payload, handle)
            return handle.name


class CalendarAdminRegistrationTestCase(TestCase):
    def test_calendar_models_are_registered_in_admin(self):
        self.assertIn(Activity, admin.site._registry)
        self.assertIn(Observance, admin.site._registry)
        self.assertIn(CalendarOverlay, admin.site._registry)

