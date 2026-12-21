from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.calendar.models import Activity
from apps.calendar.permissions import MARKETING_TEAM_MEMBER_ROLE

LIST_URL = "/api/calendar/activities/"


def detail_url(activity_id) -> str:
    return f"/api/calendar/activities/{activity_id}/"


class CalendarAPITestCase(TestCase):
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

    def _create_activity(self, **kwargs) -> Activity:
        defaults = {
            "title": "Sample activity",
            "start_date": date(2026, 9, 1),
            "end_date": date(2026, 9, 13),
            "campaign_code": "C3-M9-Y26",
            "activity_type": Activity.ActivityType.CONTENT,
            "status": Activity.Status.SCHEDULED,
        }
        defaults.update(kwargs)
        return Activity.objects.create(**defaults)

    def test_list_requires_authentication(self):
        response = self.client.get(
            LIST_URL,
            {"start": "2026-09-01", "end": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_denied_without_marketing_role(self):
        self._authenticate(self.other)
        response = self.client.get(
            LIST_URL,
            {"start": "2026-09-01", "end": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_missing_dates_returns_400(self):
        self._authenticate()
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "invalid")

    def test_list_malformed_dates_returns_400(self):
        self._authenticate()
        response = self.client.get(
            LIST_URL,
            {"start": "not-a-date", "end": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_reversed_range_returns_400(self):
        self._authenticate()
        response = self.client.get(
            LIST_URL,
            {"start": "2026-09-30", "end": "2026-09-01"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("start", response.json()["detail"])

    def test_list_oversized_range_returns_400(self):
        self._authenticate()
        start = date(2026, 1, 1)
        end = start + timedelta(days=366)
        response = self.client.get(
            LIST_URL,
            {"start": start.isoformat(), "end": end.isoformat()},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_unsupported_activity_type_returns_400(self):
        self._authenticate()
        response = self.client.get(
            LIST_URL,
            {"start": "2026-09-01", "end": "2026-09-30", "activity_type": "promotion"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_overlap_includes_multi_day_and_boundary(self):
        self._authenticate()
        inside = self._create_activity(
            title="Inside",
            start_date=date(2026, 9, 5),
            end_date=date(2026, 9, 10),
        )
        spanning = self._create_activity(
            title="Spanning",
            start_date=date(2026, 8, 20),
            end_date=date(2026, 9, 15),
        )
        ends_on_start = self._create_activity(
            title="Ends on range start",
            start_date=date(2026, 8, 25),
            end_date=date(2026, 9, 1),
        )
        starts_on_end = self._create_activity(
            title="Starts on range end",
            start_date=date(2026, 9, 30),
            end_date=date(2026, 10, 5),
        )
        self._create_activity(
            title="Outside",
            start_date=date(2026, 10, 1),
            end_date=date(2026, 10, 7),
            activity_type=Activity.ActivityType.PROMOTION,
        )
        self._create_activity(
            title="Draft only",
            status=Activity.Status.DRAFT,
            start_date=date(2026, 9, 3),
            end_date=date(2026, 9, 4),
        )
        single_day_no_end = self._create_activity(
            title="Single day",
            start_date=date(2026, 9, 12),
            end_date=None,
        )

        response = self.client.get(
            LIST_URL,
            {"start": "2026-09-01", "end": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        ids = [item["id"] for item in body["results"]]
        self.assertEqual(body["count"], len(ids))
        self.assertEqual(body["count"], 5)
        expected = [
            spanning,
            ends_on_start,
            inside,
            single_day_no_end,
            starts_on_end,
        ]
        self.assertEqual(ids, [str(activity.id) for activity in expected])

    def test_list_content_filter_updates_count(self):
        self._authenticate()
        self._create_activity(activity_type=Activity.ActivityType.CONTENT)
        self._create_activity(
            title="Promo",
            activity_type=Activity.ActivityType.PROMOTION,
            start_date=date(2026, 9, 2),
        )
        response = self.client.get(
            LIST_URL,
            {
                "start": "2026-09-01",
                "end": "2026-09-30",
                "activity_type": "content",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["results"][0]["activity_type"], "content")

    def test_list_empty_returns_zero_count(self):
        self._authenticate()
        response = self.client.get(
            LIST_URL,
            {"start": "2026-01-01", "end": "2026-01-31"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["count"], 0)
        self.assertEqual(body["results"], [])

    @patch("apps.calendar.views.scheduled_activities_overlapping")
    def test_list_retrieval_failure_returns_500(self, mock_query):
        mock_query.side_effect = RuntimeError("database down")
        self._authenticate()
        response = self.client.get(
            LIST_URL,
            {"start": "2026-09-01", "end": "2026-09-30"},
        )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.json()["code"], "server_error")

    def test_detail_requires_authentication(self):
        activity = self._create_activity()
        response = self.client.get(detail_url(activity.id))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_detail_denied_without_marketing_role(self):
        activity = self._create_activity()
        self._authenticate(self.other)
        response = self.client.get(detail_url(activity.id))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_detail_missing_activity_returns_404(self):
        self._authenticate()
        response = self.client.get(
            detail_url("00000000-0000-0000-0000-000000000099")
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_non_scheduled_returns_404(self):
        self._authenticate()
        draft = self._create_activity(status=Activity.Status.DRAFT)
        response = self.client.get(detail_url(draft.id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_null_fields_without_borrowing(self):
        self._authenticate()
        sparse = self._create_activity(
            title="Sparse",
            event=None,
            description=None,
            ab_testing=None,
            estimated_revenue_amount=None,
            conversion_value=None,
        )
        rich = self._create_activity(
            title="Rich",
            start_date=date(2026, 10, 1),
            event="Launch",
            event_cover_url="https://cdn.example/cover.png",
            description="Details",
            ab_testing="Enabled",
            disabled=False,
            active_subscribers=100,
            estimated_recipients=5000,
            estimated_revenue_amount=Decimal("12345.67"),
            estimated_revenue_currency="USD",
            conversion_value=Decimal("42.5"),
        )

        sparse_response = self.client.get(detail_url(sparse.id))
        self.assertEqual(sparse_response.status_code, status.HTTP_200_OK)
        detail = sparse_response.json()["detail"]
        self.assertIsNone(detail["event"])
        self.assertIsNone(detail["description"])
        self.assertIsNone(detail["estimated_revenue"])
        self.assertIsNone(detail["conversion_metric"])

        rich_response = self.client.get(detail_url(rich.id))
        self.assertEqual(rich_response.status_code, status.HTTP_200_OK)
        rich_detail = rich_response.json()["detail"]
        self.assertEqual(rich_detail["event"], "Launch")
        self.assertEqual(
            rich_detail["estimated_revenue"],
            {"amount": "12345.67", "currency": "USD"},
        )
        self.assertEqual(
            rich_detail["conversion_metric"],
            {"value": "42.5", "unit": "percent"},
        )

        self.assertNotEqual(rich_detail["description"], detail["description"])
        self.assertNotEqual(rich_detail["event"], detail["event"])

    def test_detail_revenue_without_currency_is_null(self):
        self._authenticate()
        activity = self._create_activity(
            estimated_revenue_amount=Decimal("10.00"),
            estimated_revenue_currency=None,
        )
        response = self.client.get(detail_url(activity.id))
        self.assertIsNone(response.json()["detail"]["estimated_revenue"])

    @patch("apps.calendar.views.get_scheduled_activity")
    def test_detail_retrieval_failure_returns_500(self, mock_get):
        activity = self._create_activity()
        mock_get.side_effect = RuntimeError("database down")
        self._authenticate()
        response = self.client.get(detail_url(activity.id))
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)