from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connections
from django.test import TestCase, TransactionTestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.management.models import ActivityType, Category

LIST_URL = "/api/management/categories"


def detail_url(category_id: int) -> str:
    return f"/api/management/categories/{category_id}"


def status_url(category_id: int) -> str:
    return f"/api/management/categories/{category_id}/status"


class CategoryManagementAPITestCase(TestCase):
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

    def _create_category(self, name: str, **kwargs) -> Category:
        defaults = {"description": "", "status": True}
        defaults.update(kwargs)
        return Category.objects.create(name=name, **defaults)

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
        first = self._create_category("Alpha", description="First")
        second = self._create_category("Beta", description="Second", status=False)
        self._authenticate()
        response = self.client.get(LIST_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["page"], 1)
        self.assertEqual(body["page_size"], 6)
        self.assertEqual(body["total"], 2)
        self.assertEqual(len(body["results"]), 2)
        by_id = {row["id"]: row for row in body["results"]}
        self.assertEqual(by_id[first.pk]["name"], "Alpha")
        self.assertEqual(by_id[first.pk]["description"], "First")
        self.assertTrue(by_id[first.pk]["status"])
        self.assertEqual(by_id[second.pk]["name"], "Beta")
        self.assertFalse(by_id[second.pk]["status"])
        self.assertTrue(by_id[first.pk]["created_date"].endswith("Z"))

    def test_list_empty_is_successful_empty_result(self):
        self._authenticate()
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["total"], 0)
        self.assertEqual(body["page"], 1)
        self.assertEqual(body["page_size"], 6)

    def test_list_search_is_case_insensitive_partial_name(self):
        self._create_category("Campaign Launch")
        self._create_category("Holiday Promo")
        self._create_category("campaign follow-up")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "CAMPAIGN"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        names = {row["name"] for row in body["results"]}
        self.assertEqual(names, {"Campaign Launch", "campaign follow-up"})
        self.assertEqual(body["total"], 2)

    def test_list_search_no_matches_returns_empty(self):
        self._create_category("Campaign Launch")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "no-such-category"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["total"], 0)
        self.assertEqual(body["page"], 1)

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
            body = response.json()
            self.assertEqual(body["code"], "invalid")
            self.assertNotIn("results", body)

    def test_list_out_of_range_page_returns_400(self):
        self._create_category("Only")
        self._authenticate()
        response = self.client.get(LIST_URL, {"page": "99"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["detail"], "Page out of range.")
        self.assertNotIn("results", response.json())

    def test_list_pagination_six_per_page(self):
        for index in range(14):
            self._create_category(f"Cat {index:02d}")
        self._authenticate()

        page_one = self.client.get(LIST_URL)
        self.assertEqual(page_one.status_code, status.HTTP_200_OK)
        body_one = page_one.json()
        self.assertEqual(body_one["page"], 1)
        self.assertEqual(body_one["total"], 14)
        self.assertEqual(body_one["page_size"], 6)
        self.assertEqual(len(body_one["results"]), 6)

        page_two = self.client.get(LIST_URL, {"page": "2"})
        self.assertEqual(page_two.status_code, status.HTTP_200_OK)
        body_two = page_two.json()
        self.assertEqual(body_two["page"], 2)
        self.assertEqual(len(body_two["results"]), 6)
        self.assertEqual(
            {row["id"] for row in body_one["results"]}
            & {row["id"] for row in body_two["results"]},
            set(),
        )

        page_three = self.client.get(LIST_URL, {"page": "3"})
        self.assertEqual(page_three.status_code, status.HTTP_200_OK)
        self.assertEqual(len(page_three.json()["results"]), 2)
        self.assertEqual(
            self.client.get(LIST_URL, {"page": "4"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_list_search_paginates_matching_names_only(self):
        for index in range(8):
            self._create_category(f"Match {index}")
        self._create_category("Other")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "match"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["total"], 8)
        self.assertEqual(len(body["results"]), 6)
        self.assertTrue(all("Match" in row["name"] for row in body["results"]))

        page_two = self.client.get(LIST_URL, {"search": "match", "page": "2"})
        self.assertEqual(page_two.status_code, status.HTTP_200_OK)
        self.assertEqual(len(page_two.json()["results"]), 2)

    def test_list_active_only_filters_before_pagination(self):
        for index in range(8):
            self._create_category(f"Active {index}", status=True)
        for index in range(5):
            self._create_category(f"Inactive {index}", status=False)
        self._authenticate()

        response = self.client.get(LIST_URL, {"active_only": "true"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["total"], 8)
        self.assertEqual(len(body["results"]), 6)
        self.assertTrue(all(row["status"] is True for row in body["results"]))
        for row in body["results"]:
            self.assertIn("id", row)
            self.assertIn("name", row)
            self.assertIn("status", row)

        page_two = self.client.get(LIST_URL, {"active_only": "true", "page": "2"})
        self.assertEqual(page_two.status_code, status.HTTP_200_OK)
        body_two = page_two.json()
        self.assertEqual(body_two["page"], 2)
        self.assertEqual(body_two["total"], 8)
        self.assertEqual(len(body_two["results"]), 2)
        self.assertTrue(all(row["status"] is True for row in body_two["results"]))

        collected = body["results"] + body_two["results"]
        self.assertEqual(len({row["id"] for row in collected}), 8)

    def test_list_invalid_active_only_returns_400(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"active_only": "yes"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "invalid")
        self.assertNotIn("results", response.json())

    def test_list_server_error_has_no_category_payload(self):
        self._authenticate()
        with patch(
            "apps.management.views.build_filtered_category_queryset",
            side_effect=RuntimeError("boom"),
        ):
            response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        body = response.json()
        self.assertEqual(body["code"], "server_error")
        self.assertNotIn("results", body)

    def test_create_starts_active_with_created_date(self):
        self._authenticate()
        response = self.client.post(
            LIST_URL,
            {"name": "New Category", "description": "A description"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertEqual(body["name"], "New Category")
        self.assertEqual(body["description"], "A description")
        self.assertIs(body["status"], True)
        self.assertTrue(body["created_date"].endswith("Z"))
        category = Category.objects.get(pk=body["id"])
        self.assertTrue(category.status)
        self.assertIsNotNone(category.created_date)

    def test_create_accepts_duplicate_names(self):
        self._create_category("Shared")
        self._authenticate()
        response = self.client.post(LIST_URL, {"name": "Shared"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Category.objects.filter(name="Shared").count(), 2)

    def test_create_blank_name_returns_field_error_without_write(self):
        self._authenticate()
        for payload in ({}, {"name": ""}, {"name": "   "}):
            response = self.client.post(LIST_URL, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, payload)
            body = response.json()
            self.assertIn("errors", body)
            self.assertIn("name", body["errors"])
            self.assertTrue(body["errors"]["name"])
        self.assertEqual(Category.objects.count(), 0)

    def test_create_requires_authentication_and_authorisation(self):
        response = self.client.post(LIST_URL, {"name": "Nope"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Category.objects.count(), 0)

        self._authenticate(self.member)
        response = self.client.post(LIST_URL, {"name": "Nope"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Category.objects.count(), 0)

    def test_create_failed_save_does_not_write(self):
        self._authenticate()
        with patch(
            "apps.management.services.Category.objects.create",
            side_effect=RuntimeError("write failed"),
        ):
            response = self.client.post(LIST_URL, {"name": "Will Fail"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(Category.objects.count(), 0)

    def test_edit_updates_supplied_fields_and_preserves_created_date(self):
        category = self._create_category("Old", description="Desc", status=True)
        created = category.created_date
        self._authenticate()
        response = self.client.patch(
            detail_url(category.pk),
            {"name": "Updated", "description": "Changed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["name"], "Updated")
        self.assertEqual(body["description"], "Changed")
        self.assertIs(body["status"], True)
        category.refresh_from_db()
        self.assertEqual(category.name, "Updated")
        self.assertEqual(category.created_date, created)

    def test_edit_blank_name_returns_field_error_without_change(self):
        category = self._create_category("Keep")
        self._authenticate()
        response = self.client.patch(
            detail_url(category.pk),
            {"name": "  "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.json()["errors"])
        category.refresh_from_db()
        self.assertEqual(category.name, "Keep")

    def test_edit_not_found(self):
        self._authenticate()
        response = self.client.patch(detail_url(999999), {"name": "X"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_edit_unauthorised_does_not_change(self):
        category = self._create_category("Keep")
        self._authenticate(self.member)
        response = self.client.patch(
            detail_url(category.pk),
            {"name": "Hacked"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        category.refresh_from_db()
        self.assertEqual(category.name, "Keep")

    def test_edit_failed_save_leaves_record_unchanged(self):
        category = self._create_category("Keep")
        self._authenticate()
        with patch.object(Category, "save", side_effect=RuntimeError("save failed")):
            response = self.client.patch(
                detail_url(category.pk),
                {"name": "Changed"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        category.refresh_from_db()
        self.assertEqual(category.name, "Keep")

    def test_status_change_updates_switch_only(self):
        category = self._create_category("Named", description="Stay", status=True)
        created = category.created_date
        self._authenticate()
        response = self.client.patch(
            status_url(category.pk),
            {"status": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"id": category.pk, "status": False})
        category.refresh_from_db()
        self.assertFalse(category.status)
        self.assertEqual(category.name, "Named")
        self.assertEqual(category.description, "Stay")
        self.assertEqual(category.created_date, created)

    def test_status_invalid_returns_field_error_without_change(self):
        category = self._create_category("Named")
        self._authenticate()
        response = self.client.patch(
            status_url(category.pk),
            {"status": "maybe"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.json()["errors"])
        category.refresh_from_db()
        self.assertTrue(category.status)

    def test_status_unauthorised_does_not_change(self):
        category = self._create_category("Named")
        self._authenticate(self.member)
        response = self.client.patch(
            status_url(category.pk),
            {"status": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        category.refresh_from_db()
        self.assertTrue(category.status)

    def test_status_not_found(self):
        self._authenticate()
        response = self.client.patch(
            status_url(999999),
            {"status": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_status_disable_referenced_category_preserves_references(self):
        category = self._create_category("In Use")
        activity_type = ActivityType.objects.create(title="Launch", category=category)
        self._authenticate()
        response = self.client.patch(
            status_url(category.pk),
            {"status": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        activity_type.refresh_from_db()
        self.assertEqual(activity_type.category_id, category.pk)
        category.refresh_from_db()
        self.assertFalse(category.status)

    def test_delete_unreferenced_category(self):
        keep = self._create_category("Keep")
        remove = self._create_category("Remove")
        self._authenticate()
        response = self.client.delete(detail_url(remove.pk))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.content, b"")
        self.assertFalse(Category.objects.filter(pk=remove.pk).exists())
        self.assertTrue(Category.objects.filter(pk=keep.pk).exists())

    def test_delete_referenced_returns_conflict_and_leaves_category(self):
        category = self._create_category("Referenced")
        ActivityType.objects.create(title="Uses it", category=category)
        self._authenticate()
        response = self.client.delete(detail_url(category.pk))
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        body = response.json()
        self.assertEqual(body["code"], "conflict")
        self.assertIn("referenced", body["detail"].lower())
        self.assertTrue(Category.objects.filter(pk=category.pk).exists())

    def test_delete_unauthorised_does_not_remove(self):
        category = self._create_category("Keep")
        self._authenticate(self.member)
        response = self.client.delete(detail_url(category.pk))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Category.objects.filter(pk=category.pk).exists())

    def test_delete_unauthenticated_does_not_remove(self):
        category = self._create_category("Keep")
        response = self.client.delete(detail_url(category.pk))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Category.objects.filter(pk=category.pk).exists())

    def test_delete_not_found(self):
        self._authenticate()
        response = self.client.delete(detail_url(999999))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_mutations_require_authentication(self):
        category = self._create_category("Keep")
        self.assertEqual(
            self.client.patch(
                detail_url(category.pk), {"name": "X"}, format="json"
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(
                status_url(category.pk), {"status": False}, format="json"
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        category.refresh_from_db()
        self.assertEqual(category.name, "Keep")
        self.assertTrue(category.status)


class ConcurrentCategoryDeleteTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.password = "test-password-123"
        self.manager = User.objects.create_user(
            username="mgr",
            password=self.password,
            email="mgr@example.com",
            is_active=True,
        )
        profile = self.manager.profile
        profile.can_manage_users = True
        profile.save()
        self.category = Category.objects.create(name="Race")

    def _delete(self) -> int:
        try:
            client = APIClient()
            client.force_authenticate(user=self.manager)
            response = client.delete(detail_url(self.category.pk))
            return response.status_code
        finally:
            connections.close_all()

    def test_concurrent_delete_of_unreferenced_allows_only_one(self):
        codes = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(self._delete), executor.submit(self._delete)]
            for future in as_completed(futures):
                codes.append(future.result())

        self.assertIn(status.HTTP_204_NO_CONTENT, codes)
        self.assertIn(status.HTTP_404_NOT_FOUND, codes)
        self.assertFalse(Category.objects.filter(pk=self.category.pk).exists())

    def test_referenced_category_cannot_be_deleted(self):
        ActivityType.objects.create(title="Existing", category=self.category)
        codes = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(self._delete), executor.submit(self._delete)]
            for future in as_completed(futures):
                codes.append(future.result())

        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertEqual(codes, [status.HTTP_409_CONFLICT, status.HTTP_409_CONFLICT])
