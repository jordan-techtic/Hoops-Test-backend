from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.calendar.models import Activity
from apps.management.models import ActivityType, Category

LIST_URL = "/api/management/activity-types"


def detail_url(activity_type_id: int) -> str:
    return f"/api/management/activity-types/{activity_type_id}"


def status_url(activity_type_id: int) -> str:
    return f"/api/management/activity-types/{activity_type_id}/status"


class ActivityTypeManagementAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "test-password-123"
        self.manager = User.objects.create_user(
            username="manager",
            password=self.password,
            email="manager@example.com",
            is_active=True,
        )
        manager_profile = self.manager.profile
        manager_profile.can_manage_users = True
        manager_profile.save()

        self.member = User.objects.create_user(
            username="member",
            password=self.password,
            email="member@example.com",
            is_active=True,
        )
        self.active_category = Category.objects.create(name="Campaigns", status=True)
        self.inactive_category = Category.objects.create(name="Archived", status=False)

    def _access_token(self, username: str) -> str:
        response = self.client.post(
            "/api/auth/token/",
            {"username": username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.json()["access"]

    def _authenticate(self, user: User | None = None) -> None:
        subject = user or self.manager
        token = self._access_token(subject.username)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def _create_activity_type(self, name: str, **kwargs) -> ActivityType:
        defaults = {"status": True}
        defaults.update(kwargs)
        return ActivityType.objects.create(name=name, **defaults)

    def test_list_requires_authentication(self):
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn("results", response.json())

    def test_list_denied_without_management_permission(self):
        self._authenticate(self.member)
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertNotIn("results", response.json())

    def test_list_denied_for_inactive_manager(self):
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        self.client.force_authenticate(user=self.manager)
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_returns_fields_page_size_and_total(self):
        first = self._create_activity_type(
            "Webinar",
            icon="calendar",
            description="Live session",
            category=self.active_category,
            color="#112233",
        )
        second = self._create_activity_type("Promo", status=False)
        self._authenticate()
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["page"], 1)
        self.assertEqual(body["page_size"], 6)
        self.assertEqual(body["total"], 2)
        by_id = {row["id"]: row for row in body["results"]}
        self.assertEqual(by_id[first.pk]["name"], "Webinar")
        self.assertEqual(by_id[first.pk]["icon"], "calendar")
        self.assertEqual(by_id[first.pk]["description"], "Live session")
        self.assertEqual(
            by_id[first.pk]["category"],
            {"id": self.active_category.pk, "name": "Campaigns"},
        )
        self.assertEqual(by_id[first.pk]["color"], "#112233")
        self.assertTrue(by_id[first.pk]["status"])
        self.assertTrue(by_id[first.pk]["created_date"].endswith("Z"))
        self.assertIsNone(by_id[second.pk]["category"])
        self.assertFalse(by_id[second.pk]["status"])

    def test_list_empty_is_successful_empty_result(self):
        self._authenticate()
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["total"], 0)
        self.assertEqual(body["page"], 1)

    def test_list_search_is_case_insensitive_partial_name(self):
        self._create_activity_type("Webinar Series")
        self._create_activity_type("Email Blast")
        self._create_activity_type("webinar recap")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "WEBINAR"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        names = {row["name"] for row in body["results"]}
        self.assertEqual(names, {"Webinar Series", "webinar recap"})
        self.assertEqual(body["total"], 2)

    def test_list_search_no_matches_returns_empty(self):
        self._create_activity_type("Webinar")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "no-such-type"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["total"], 0)

    def test_list_search_with_nul_byte_returns_400(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "a\x00b"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "invalid")
        self.assertNotIn("results", response.json())

    def test_list_invalid_page_returns_400(self):
        self._authenticate()
        for page in ("0", "abc", "-1", "1.5", " 1", "01", "+1", "\u00b2"):
            response = self.client.get(LIST_URL, {"page": page})
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, repr(page))
            self.assertNotIn("results", response.json())

    def test_list_pagination_six_per_page(self):
        for index in range(14):
            self._create_activity_type(f"Type {index:02d}")
        self._authenticate()
        page_one = self.client.get(LIST_URL)
        body_one = page_one.json()
        self.assertEqual(body_one["page"], 1)
        self.assertEqual(body_one["total"], 14)
        self.assertEqual(len(body_one["results"]), 6)
        page_two = self.client.get(LIST_URL, {"page": "2"})
        self.assertEqual(page_two.json()["page"], 2)
        self.assertEqual(len(page_two.json()["results"]), 6)
        page_three = self.client.get(LIST_URL, {"page": "3"})
        self.assertEqual(len(page_three.json()["results"]), 2)
        self.assertEqual(
            self.client.get(LIST_URL, {"page": "4"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_list_search_paginates_matching_names_only(self):
        for index in range(8):
            self._create_activity_type(f"Match {index}")
        self._create_activity_type("Other")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "match"})
        body = response.json()
        self.assertEqual(body["total"], 8)
        self.assertEqual(len(body["results"]), 6)
        page_two = self.client.get(LIST_URL, {"search": "match", "page": "2"})
        self.assertEqual(len(page_two.json()["results"]), 2)

    def test_list_server_error_has_no_payload(self):
        self._authenticate()
        with patch(
            "apps.management.views.build_filtered_activity_type_queryset",
            side_effect=RuntimeError("boom"),
        ):
            response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.json()["code"], "server_error")
        self.assertNotIn("results", response.json())

    def test_create_starts_active_with_null_optional_metadata(self):
        self._authenticate()
        response = self.client.post(
            LIST_URL,
            {"name": "Launch Event", "icon": "star"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertEqual(body["name"], "Launch Event")
        self.assertEqual(body["icon"], "star")
        self.assertIsNone(body["description"])
        self.assertIsNone(body["category"])
        self.assertIsNone(body["color"])
        self.assertIs(body["status"], True)
        self.assertTrue(body["created_date"].endswith("Z"))
        created = ActivityType.objects.get(pk=body["id"])
        self.assertTrue(created.status)

    def test_create_accepts_duplicate_names(self):
        self._create_activity_type("Shared")
        self._authenticate()
        response = self.client.post(LIST_URL, {"name": "Shared"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ActivityType.objects.filter(name="Shared").count(), 2)

    def test_create_blank_name_returns_field_error_without_write(self):
        self._authenticate()
        for payload in ({}, {"name": ""}, {"name": "   "}):
            response = self.client.post(LIST_URL, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, payload)
            self.assertIn("name", response.json()["errors"])
        self.assertEqual(ActivityType.objects.count(), 0)

    def test_create_persists_all_panel_fields_in_one_request(self):
        self._authenticate()
        response = self.client.post(
            LIST_URL,
            {
                "name": "Launch Event",
                "icon": "star",
                "description": "Kick-off session",
                "category_id": self.active_category.pk,
                "color": "AABBCC",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertEqual(body["name"], "Launch Event")
        self.assertEqual(body["icon"], "star")
        self.assertEqual(body["description"], "Kick-off session")
        self.assertEqual(
            body["category"],
            {"id": self.active_category.pk, "name": "Campaigns"},
        )
        self.assertEqual(body["color"], "#AABBCC")
        self.assertIs(body["status"], True)
        self.assertTrue(body["created_date"].endswith("Z"))
        created = ActivityType.objects.get(pk=body["id"])
        self.assertEqual(created.description, "Kick-off session")
        self.assertEqual(created.category_id, self.active_category.pk)
        self.assertEqual(created.color, "#AABBCC")
        self.assertTrue(created.status)

    def test_create_invalid_color_creates_no_record(self):
        self._authenticate()
        response = self.client.post(
            LIST_URL,
            {
                "name": "Bad color",
                "description": "Should not persist",
                "category_id": self.active_category.pk,
                "color": "red",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("color", response.json()["errors"])
        self.assertEqual(ActivityType.objects.count(), 0)

    def test_create_invalid_or_inactive_category_creates_no_record(self):
        self._authenticate()
        inactive = self.client.post(
            LIST_URL,
            {
                "name": "Inactive category",
                "description": "Should not persist",
                "category_id": self.inactive_category.pk,
                "color": "#112233",
            },
            format="json",
        )
        self.assertEqual(inactive.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category_id", inactive.json()["errors"])

        missing = self.client.post(
            LIST_URL,
            {
                "name": "Missing category",
                "category_id": 999999,
                "color": "#112233",
            },
            format="json",
        )
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category_id", missing.json()["errors"])
        self.assertEqual(ActivityType.objects.count(), 0)

    def test_create_rejects_unknown_fields(self):
        self._authenticate()
        status_rejected = self.client.post(
            LIST_URL,
            {"name": "Blocked status", "status": False},
            format="json",
        )
        self.assertEqual(status_rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", status_rejected.json()["errors"])
        self.assertEqual(ActivityType.objects.count(), 0)

    def test_create_requires_authentication_and_authorisation(self):
        payload = {"name": "Nope"}
        self.assertEqual(
            self.client.post(LIST_URL, payload, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self._authenticate(self.member)
        self.assertEqual(
            self.client.post(LIST_URL, payload, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(ActivityType.objects.count(), 0)

    def test_edit_updates_only_selected_record(self):
        keep = self._create_activity_type("Keep")
        target = self._create_activity_type("Old")
        created = target.created_date
        self._authenticate()
        response = self.client.patch(
            detail_url(target.pk),
            {
                "name": "Updated",
                "icon": "flag",
                "description": "Details",
                "category_id": self.active_category.pk,
                "color": "AABBCC",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["name"], "Updated")
        self.assertEqual(body["icon"], "flag")
        self.assertEqual(body["description"], "Details")
        self.assertEqual(body["category"]["id"], self.active_category.pk)
        self.assertEqual(body["color"], "#AABBCC")
        target.refresh_from_db()
        self.assertEqual(target.created_date, created)
        keep.refresh_from_db()
        self.assertEqual(keep.name, "Keep")
        self.assertIsNone(keep.category_id)

    def test_edit_retains_inactive_category_reference(self):
        activity_type = self._create_activity_type(
            "Legacy",
            category=self.inactive_category,
        )
        self._authenticate()
        renamed = self.client.patch(
            detail_url(activity_type.pk),
            {"name": "Legacy renamed"},
            format="json",
        )
        self.assertEqual(renamed.status_code, status.HTTP_200_OK)
        self.assertEqual(renamed.json()["category"]["id"], self.inactive_category.pk)

        same_ref = self.client.patch(
            detail_url(activity_type.pk),
            {"category_id": self.inactive_category.pk},
            format="json",
        )
        self.assertEqual(same_ref.status_code, status.HTTP_200_OK)
        self.assertEqual(same_ref.json()["category"]["id"], self.inactive_category.pk)

    def test_edit_rejects_new_inactive_or_missing_category(self):
        activity_type = self._create_activity_type("Current", category=self.active_category)
        self._authenticate()
        inactive = self.client.patch(
            detail_url(activity_type.pk),
            {"category_id": self.inactive_category.pk},
            format="json",
        )
        self.assertEqual(inactive.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category_id", inactive.json()["errors"])

        missing = self.client.patch(
            detail_url(activity_type.pk),
            {"category_id": 999999},
            format="json",
        )
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category_id", missing.json()["errors"])
        activity_type.refresh_from_db()
        self.assertEqual(activity_type.category_id, self.active_category.pk)

    def test_edit_invalid_color_does_not_save(self):
        activity_type = self._create_activity_type("Colored", color="#112233")
        self._authenticate()
        response = self.client.patch(
            detail_url(activity_type.pk),
            {"color": "red"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("color", response.json()["errors"])
        activity_type.refresh_from_db()
        self.assertEqual(activity_type.color, "#112233")

    def test_edit_can_clear_nullable_fields(self):
        activity_type = self._create_activity_type(
            "Clearable",
            icon="star",
            description="Text",
            category=self.active_category,
            color="#112233",
        )
        self._authenticate()
        response = self.client.patch(
            detail_url(activity_type.pk),
            {"icon": None, "description": None, "category_id": None, "color": None},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertIsNone(body["icon"])
        self.assertIsNone(body["description"])
        self.assertIsNone(body["category"])
        self.assertIsNone(body["color"])

    def test_edit_blank_name_returns_field_error_without_change(self):
        activity_type = self._create_activity_type("Keep")
        self._authenticate()
        response = self.client.patch(detail_url(activity_type.pk), {"name": "  "}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.json()["errors"])
        activity_type.refresh_from_db()
        self.assertEqual(activity_type.name, "Keep")

    def test_edit_not_found(self):
        self._authenticate()
        response = self.client.patch(detail_url(999999), {"name": "X"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_edit_unauthorised_does_not_change(self):
        activity_type = self._create_activity_type("Keep")
        self._authenticate(self.member)
        response = self.client.patch(
            detail_url(activity_type.pk),
            {"name": "Hacked"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        activity_type.refresh_from_db()
        self.assertEqual(activity_type.name, "Keep")

    def test_edit_failed_save_leaves_record_unchanged(self):
        activity_type = self._create_activity_type("Keep")
        self._authenticate()
        with patch.object(ActivityType, "save", side_effect=RuntimeError("save failed")):
            response = self.client.patch(
                detail_url(activity_type.pk),
                {"name": "Changed"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        activity_type.refresh_from_db()
        self.assertEqual(activity_type.name, "Keep")

    def test_status_change_preserves_references(self):
        activity_type = self._create_activity_type("Named", category=self.active_category)
        scheduled = Activity.objects.create(
            title="Uses type",
            start_date=date(2026, 9, 1),
            activity_type=Activity.ActivityType.CONTENT,
            catalog_activity_type=activity_type,
        )
        self._authenticate()
        response = self.client.patch(
            status_url(activity_type.pk),
            {"status": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"id": activity_type.pk, "status": False})
        activity_type.refresh_from_db()
        scheduled.refresh_from_db()
        self.assertFalse(activity_type.status)
        self.assertEqual(scheduled.catalog_activity_type_id, activity_type.pk)
        self.assertEqual(activity_type.category_id, self.active_category.pk)

    def test_status_invalid_returns_field_error_without_change(self):
        activity_type = self._create_activity_type("Named")
        self._authenticate()
        response = self.client.patch(
            status_url(activity_type.pk),
            {"status": "maybe"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.json()["errors"])
        activity_type.refresh_from_db()
        self.assertTrue(activity_type.status)

    def test_status_unauthorised_does_not_change(self):
        activity_type = self._create_activity_type("Named")
        self._authenticate(self.member)
        response = self.client.patch(
            status_url(activity_type.pk),
            {"status": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        activity_type.refresh_from_db()
        self.assertTrue(activity_type.status)

    def test_status_not_found(self):
        self._authenticate()
        response = self.client.patch(status_url(999999), {"status": False}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_unreferenced_activity_type(self):
        keep = self._create_activity_type("Keep")
        remove = self._create_activity_type("Remove")
        self._authenticate()
        response = self.client.delete(detail_url(remove.pk))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.content, b"")
        self.assertFalse(ActivityType.objects.filter(pk=remove.pk).exists())
        self.assertTrue(ActivityType.objects.filter(pk=keep.pk).exists())

    def test_delete_referenced_returns_conflict_and_leaves_record(self):
        activity_type = self._create_activity_type("Referenced")
        Activity.objects.create(
            title="Uses type",
            start_date=date(2026, 9, 1),
            activity_type=Activity.ActivityType.CONTENT,
            catalog_activity_type=activity_type,
        )
        self._authenticate()
        response = self.client.delete(detail_url(activity_type.pk))
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        body = response.json()
        self.assertEqual(body["code"], "conflict")
        self.assertIn("referenced", body["detail"].lower())
        self.assertTrue(ActivityType.objects.filter(pk=activity_type.pk).exists())

    def test_delete_unauthorised_does_not_remove(self):
        activity_type = self._create_activity_type("Keep")
        self._authenticate(self.member)
        response = self.client.delete(detail_url(activity_type.pk))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(ActivityType.objects.filter(pk=activity_type.pk).exists())

    def test_delete_unauthenticated_does_not_remove(self):
        activity_type = self._create_activity_type("Keep")
        response = self.client.delete(detail_url(activity_type.pk))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(ActivityType.objects.filter(pk=activity_type.pk).exists())

    def test_delete_not_found(self):
        self._authenticate()
        response = self.client.delete(detail_url(999999))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
