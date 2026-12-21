from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.calendar.models import Activity, CalendarOverlay, Observance
from apps.calendar.permissions import MARKETING_TEAM_MEMBER_ROLE

ANNOTATIONS_URL = "/api/calendar/annotations/"
ACTIVITIES_URL = "/api/calendar/activities/"


class CalendarAnnotationsAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "test-password-123"
        self.marketer = User.objects.create_user(
            username="marketer",
            password=self.password,
            email="marketer@example.com",
            is_active=True,
        )
        marketer_profile = self.marketer.profile
        marketer_profile.role = MARKETING_TEAM_MEMBER_ROLE
        marketer_profile.save()

        self.other = User.objects.create_user(
            username="analyst",
            password=self.password,
            email="analyst@example.com",
            is_active=True,
        )
        other_profile = self.other.profile
        other_profile.role = "Analyst"
        other_profile.save()

    def _access_token(self, username: str) -> str:
        response = self.client.post(
            "/api/auth/token/",
            {"username": username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.json()["access"]

    def _authenticate(self, user: User | None = None) -> None:
        subject = user or self.marketer
        token = self._access_token(subject.username)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_requires_authentication(self):
        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-09-01", "end_date": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_denied_without_marketing_role(self):
        self._authenticate(self.other)
        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-09-01", "end_date": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_missing_dates_returns_400(self):
        self._authenticate()
        response = self.client.get(ANNOTATIONS_URL)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "invalid")

    def test_malformed_dates_returns_400(self):
        self._authenticate()
        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "bad", "end_date": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reversed_dates_returns_400(self):
        self._authenticate()
        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-09-30", "end_date": "2026-09-01"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_empty_range_returns_empty_arrays(self):
        self._authenticate()
        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-01-01", "end_date": "2026-01-31"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["observances"], [])
        self.assertEqual(body["overlays"], [])

    def test_observances_within_range_and_boundaries(self):
        self._authenticate()
        patriot = Observance.objects.create(name="Patriot Day", date=date(2026, 9, 11))
        Observance.objects.create(name="Outside before", date=date(2026, 8, 31))
        Observance.objects.create(name="On range end", date=date(2026, 9, 30))
        Observance.objects.create(name="Outside after", date=date(2026, 10, 1))

        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-09-01", "end_date": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        observances = response.json()["observances"]
        self.assertEqual(len(observances), 2)
        self.assertEqual(observances[0]["id"], str(patriot.id))
        self.assertEqual(observances[0]["name"], "Patriot Day")
        self.assertEqual(observances[0]["date"], "2026-09-11")

    def test_overlay_overlap_preserves_original_dates(self):
        self._authenticate()
        overlay = CalendarOverlay.objects.create(
            label="Campaign window",
            color="#336699",
            start_date=date(2026, 8, 15),
            end_date=date(2026, 9, 15),
        )
        CalendarOverlay.objects.create(
            label="Later",
            color="#AABBCC",
            start_date=date(2026, 10, 1),
            end_date=date(2026, 10, 31),
        )

        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-09-01", "end_date": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        overlays = response.json()["overlays"]
        self.assertEqual(len(overlays), 1)
        self.assertEqual(overlays[0]["id"], str(overlay.id))
        self.assertEqual(overlays[0]["label"], "Campaign window")
        self.assertEqual(overlays[0]["color"], "#336699")
        self.assertEqual(overlays[0]["start_date"], "2026-08-15")
        self.assertEqual(overlays[0]["end_date"], "2026-09-15")

    @patch("apps.calendar.views.overlays_overlapping_range")
    def test_retrieval_failure_returns_500(self, mock_overlays):
        mock_overlays.side_effect = RuntimeError("database down")
        self._authenticate()
        response = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-09-01", "end_date": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.json()["code"], "server_error")

    def test_annotations_do_not_change_activity_count(self):
        self._authenticate()
        Observance.objects.create(name="Christmas", date=date(2026, 12, 25))
        CalendarOverlay.objects.create(
            label="Overlay",
            color="#112233",
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 31),
        )
        Activity.objects.create(
            title="Only activity",
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 12),
            campaign_code="C12",
            activity_type=Activity.ActivityType.CONTENT,
            status=Activity.Status.SCHEDULED,
        )

        annotations = self.client.get(
            ANNOTATIONS_URL,
            {"start_date": "2026-12-01", "end_date": "2026-12-31"},
        )
        activities = self.client.get(
            ACTIVITIES_URL,
            {"start": "2026-12-01", "end": "2026-12-31"},
        )
        self.assertEqual(annotations.status_code, status.HTTP_200_OK)
        self.assertEqual(activities.status_code, status.HTTP_200_OK)
        self.assertEqual(len(annotations.json()["observances"]), 1)
        self.assertEqual(len(annotations.json()["overlays"]), 1)
        self.assertEqual(activities.json()["count"], 1)
        self.assertEqual(len(activities.json()["results"]), 1)


class CalendarOverlayModelTestCase(TestCase):
    def test_rejects_end_date_before_start_date(self):
        overlay = CalendarOverlay(
            label="Invalid",
            color="#FFFFFF",
            start_date=date(2026, 9, 10),
            end_date=date(2026, 9, 1),
        )
        with self.assertRaises(ValidationError):
            overlay.save()