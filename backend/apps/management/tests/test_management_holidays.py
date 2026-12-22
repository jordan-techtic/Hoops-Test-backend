from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.test import TestCase, TransactionTestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.management.models import Holiday

LIST_URL = "/api/management/holidays"
IMPORT_URL = "/api/management/holidays/import"


def detail_url(holiday_id: int) -> str:
    return f"/api/management/holidays/{holiday_id}"


def status_url(holiday_id: int) -> str:
    return f"/api/management/holidays/{holiday_id}/status"


def csv_file(content: str, name: str = "holidays.csv", content_type: str = "text/csv"):
    return SimpleUploadedFile(name, content.encode("utf-8"), content_type=content_type)


class HolidayManagementAPITestCase(TestCase):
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

    def _create_holiday(self, name: str, **kwargs) -> Holiday:
        defaults = {
            "start_date": date(2026, 12, 25),
            "end_date": date(2026, 12, 26),
            "status": True,
        }
        defaults.update(kwargs)
        return Holiday.objects.create(name=name, **defaults)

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
        first = self._create_holiday(
            "Christmas",
            start_date=date(2026, 12, 25),
            end_date=date(2026, 12, 25),
        )
        second = self._create_holiday(
            "New Year",
            start_date=date(2026, 12, 31),
            end_date=date(2027, 1, 1),
            status=False,
        )
        self._authenticate()
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["page"], 1)
        self.assertEqual(body["page_size"], 6)
        self.assertEqual(body["total"], 2)
        by_id = {row["id"]: row for row in body["results"]}
        self.assertEqual(by_id[first.pk]["name"], "Christmas")
        self.assertEqual(by_id[first.pk]["start_date"], "2026-12-25")
        self.assertEqual(by_id[first.pk]["end_date"], "2026-12-25")
        self.assertTrue(by_id[first.pk]["status"])
        self.assertEqual(by_id[second.pk]["name"], "New Year")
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
        self._create_holiday("Christmas Day")
        self._create_holiday("Boxing Day")
        self._create_holiday("christmas eve")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "CHRISTMAS"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        names = {row["name"] for row in body["results"]}
        self.assertEqual(names, {"Christmas Day", "christmas eve"})
        self.assertEqual(body["total"], 2)

    def test_list_search_no_matches_returns_empty(self):
        self._create_holiday("Christmas")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "easter"})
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
        for page in ("0", "abc", "-1", "01"):
            response = self.client.get(LIST_URL, {"page": page})
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, repr(page))
            self.assertNotIn("results", response.json())

    def test_list_out_of_range_page_returns_400(self):
        self._create_holiday("Only")
        self._authenticate()
        response = self.client.get(LIST_URL, {"page": "99"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["detail"], "Page out of range.")
        self.assertNotIn("results", response.json())

    def test_list_pagination_six_per_page(self):
        for index in range(14):
            self._create_holiday(f"Day {index:02d}")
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
            self._create_holiday(f"Match {index}")
        self._create_holiday("Other")
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "match"})
        body = response.json()
        self.assertEqual(body["total"], 8)
        self.assertEqual(len(body["results"]), 6)
        page_two = self.client.get(LIST_URL, {"search": "match", "page": "2"})
        self.assertEqual(len(page_two.json()["results"]), 2)

    def test_list_server_error_has_no_holiday_payload(self):
        self._authenticate()
        with patch(
            "apps.management.views.build_filtered_holiday_queryset",
            side_effect=RuntimeError("boom"),
        ):
            response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.json()["code"], "server_error")
        self.assertNotIn("results", response.json())

    def test_create_starts_active_with_dates(self):
        self._authenticate()
        response = self.client.post(
            LIST_URL,
            {"name": "Independence Day", "start_date": "2026-07-04", "end_date": "2026-07-04"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertEqual(body["name"], "Independence Day")
        self.assertEqual(body["start_date"], "2026-07-04")
        self.assertEqual(body["end_date"], "2026-07-04")
        self.assertIs(body["status"], True)
        holiday = Holiday.objects.get(pk=body["id"])
        self.assertTrue(holiday.status)

    def test_create_accepts_duplicate_names(self):
        self._create_holiday("Holiday", start_date=date(2026, 1, 1), end_date=date(2026, 1, 1))
        self._authenticate()
        response = self.client.post(
            LIST_URL,
            {"name": "Holiday", "start_date": "2026-12-25", "end_date": "2026-12-26"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Holiday.objects.filter(name="Holiday").count(), 2)

    def test_create_blank_name_returns_field_error_without_write(self):
        self._authenticate()
        for payload in (
            {"name": "", "start_date": "2026-12-25", "end_date": "2026-12-25"},
            {"name": "   ", "start_date": "2026-12-25", "end_date": "2026-12-25"},
            {"start_date": "2026-12-25", "end_date": "2026-12-25"},
        ):
            response = self.client.post(LIST_URL, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, payload)
            self.assertIn("name", response.json()["errors"])
        self.assertEqual(Holiday.objects.count(), 0)

    def test_create_invalid_dates_and_end_before_start(self):
        self._authenticate()
        invalid = self.client.post(
            LIST_URL,
            {"name": "Bad", "start_date": "not-a-date", "end_date": "2026-12-25"},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("start_date", invalid.json()["errors"])

        reversed_dates = self.client.post(
            LIST_URL,
            {"name": "Bad", "start_date": "2026-12-26", "end_date": "2026-12-25"},
            format="json",
        )
        self.assertEqual(reversed_dates.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("end_date", reversed_dates.json()["errors"])
        self.assertEqual(Holiday.objects.count(), 0)

    def test_create_requires_authentication_and_authorisation(self):
        payload = {"name": "Nope", "start_date": "2026-12-25", "end_date": "2026-12-25"}
        self.assertEqual(
            self.client.post(LIST_URL, payload, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self._authenticate(self.member)
        self.assertEqual(
            self.client.post(LIST_URL, payload, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(Holiday.objects.count(), 0)

    def test_edit_updates_supplied_fields_and_validates_resulting_dates(self):
        holiday = self._create_holiday(
            "Old",
            start_date=date(2026, 12, 24),
            end_date=date(2026, 12, 26),
        )
        self._authenticate()
        response = self.client.patch(
            detail_url(holiday.pk),
            {"name": "Updated", "start_date": "2026-12-25"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["name"], "Updated")
        self.assertEqual(body["start_date"], "2026-12-25")
        self.assertEqual(body["end_date"], "2026-12-26")
        self.assertIs(body["status"], True)

        invalid = self.client.patch(
            detail_url(holiday.pk),
            {"start_date": "2026-12-27"},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("end_date", invalid.json()["errors"])
        holiday.refresh_from_db()
        self.assertEqual(holiday.start_date, date(2026, 12, 25))

    def test_edit_blank_name_returns_field_error_without_change(self):
        holiday = self._create_holiday("Keep")
        self._authenticate()
        response = self.client.patch(detail_url(holiday.pk), {"name": "  "}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.json()["errors"])
        holiday.refresh_from_db()
        self.assertEqual(holiday.name, "Keep")

    def test_edit_not_found(self):
        self._authenticate()
        response = self.client.patch(
            detail_url(999999),
            {"name": "X"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_edit_unauthorised_does_not_change(self):
        holiday = self._create_holiday("Keep")
        self._authenticate(self.member)
        response = self.client.patch(
            detail_url(holiday.pk),
            {"name": "Hacked"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        holiday.refresh_from_db()
        self.assertEqual(holiday.name, "Keep")

    def test_edit_failed_save_leaves_record_unchanged(self):
        holiday = self._create_holiday("Keep")
        self._authenticate()
        with patch.object(Holiday, "save", side_effect=RuntimeError("save failed")):
            response = self.client.patch(
                detail_url(holiday.pk),
                {"name": "Changed"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        holiday.refresh_from_db()
        self.assertEqual(holiday.name, "Keep")

    def test_status_change_updates_only_status(self):
        holiday = self._create_holiday(
            "Named",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 2),
        )
        self._authenticate()
        response = self.client.patch(status_url(holiday.pk), {"status": False}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"id": holiday.pk, "status": False})
        holiday.refresh_from_db()
        self.assertFalse(holiday.status)
        self.assertEqual(holiday.name, "Named")
        self.assertEqual(holiday.start_date, date(2026, 1, 1))

    def test_status_invalid_returns_field_error_without_change(self):
        holiday = self._create_holiday("Named")
        self._authenticate()
        response = self.client.patch(
            status_url(holiday.pk),
            {"status": "maybe"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.json()["errors"])
        holiday.refresh_from_db()
        self.assertTrue(holiday.status)

    def test_status_unauthorised_does_not_change(self):
        holiday = self._create_holiday("Named")
        self._authenticate(self.member)
        response = self.client.patch(status_url(holiday.pk), {"status": False}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        holiday.refresh_from_db()
        self.assertTrue(holiday.status)

    def test_status_not_found(self):
        self._authenticate()
        response = self.client.patch(status_url(999999), {"status": False}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_selected_holiday_only(self):
        keep = self._create_holiday("Keep")
        remove = self._create_holiday("Remove")
        self._authenticate()
        response = self.client.delete(detail_url(remove.pk))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.content, b"")
        self.assertFalse(Holiday.objects.filter(pk=remove.pk).exists())
        self.assertTrue(Holiday.objects.filter(pk=keep.pk).exists())

    def test_delete_unauthorised_does_not_remove(self):
        holiday = self._create_holiday("Keep")
        self._authenticate(self.member)
        response = self.client.delete(detail_url(holiday.pk))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Holiday.objects.filter(pk=holiday.pk).exists())

    def test_delete_unauthenticated_does_not_remove(self):
        holiday = self._create_holiday("Keep")
        response = self.client.delete(detail_url(holiday.pk))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Holiday.objects.filter(pk=holiday.pk).exists())

    def test_delete_not_found(self):
        self._authenticate()
        response = self.client.delete(detail_url(999999))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_import_valid_csv_preserves_supplied_status(self):
        self._authenticate()
        upload = csv_file(
            "name,start_date,end_date,status\n"
            "Christmas,2026-12-25,2026-12-25,true\n"
            "Office Shutdown,2026-12-24,2026-12-26,false\n"
        )
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json(), {"imported_count": 2})
        christmas = Holiday.objects.get(name="Christmas")
        shutdown = Holiday.objects.get(name="Office Shutdown")
        self.assertTrue(christmas.status)
        self.assertFalse(shutdown.status)
        self.assertEqual(christmas.start_date, date(2026, 12, 25))
        self.assertEqual(shutdown.end_date, date(2026, 12, 26))

    def test_import_same_name_different_dates_is_not_duplicate(self):
        self._create_holiday("Holiday", start_date=date(2026, 1, 1), end_date=date(2026, 1, 1))
        self._authenticate()
        upload = csv_file(
            "name,start_date,end_date,status\nHoliday,2026-12-25,2026-12-25,true\n"
        )
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()["imported_count"], 1)
        self.assertEqual(Holiday.objects.filter(name="Holiday").count(), 2)

    def test_import_duplicate_in_file_imports_nothing(self):
        self._authenticate()
        upload = csv_file(
            "name,start_date,end_date,status\n"
            "Christmas,2026-12-25,2026-12-25,true\n"
            "christmas,2026-12-25,2026-12-25,false\n"
        )
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        body = response.json()
        self.assertIn("row_errors", body)
        rows = {item["row"] for item in body["row_errors"]}
        self.assertIn(3, rows)
        self.assertEqual(Holiday.objects.count(), 0)

    def test_import_duplicate_of_stored_holiday_imports_nothing(self):
        self._create_holiday(
            "Christmas",
            start_date=date(2026, 12, 25),
            end_date=date(2026, 12, 25),
        )
        self._authenticate()
        upload = csv_file(
            "name,start_date,end_date,status\n"
            "Christmas,2026-12-25,2026-12-25,false\n"
            "Boxing Day,2026-12-26,2026-12-26,true\n"
        )
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Holiday.objects.count(), 1)
        self.assertTrue(Holiday.objects.get(name="Christmas").status)

    def test_import_invalid_row_reports_row_number_and_imports_nothing(self):
        self._authenticate()
        upload = csv_file(
            "name,start_date,end_date,status\n"
            "Good,2026-12-25,2026-12-25,true\n"
            ",2026-12-26,2026-12-26,true\n"
            "BadDates,2026-12-26,2026-12-25,true\n"
        )
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        body = response.json()
        rows = {item["row"] for item in body["row_errors"]}
        self.assertEqual(rows, {3, 4})
        self.assertEqual(Holiday.objects.count(), 0)

    def test_import_malformed_headers_returns_row_errors(self):
        self._authenticate()
        upload = csv_file("title,from,to\nChristmas,2026-12-25,2026-12-25\n")
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("row_errors", response.json())
        self.assertEqual(Holiday.objects.count(), 0)

    def test_import_unsupported_file_returns_detail_error(self):
        self._authenticate()
        upload = SimpleUploadedFile(
            "holidays.xlsx",
            b"not-a-csv",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response = self.client.post(IMPORT_URL, {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.json())
        self.assertNotIn("imported_count", response.json())
        self.assertEqual(Holiday.objects.count(), 0)

    def test_import_missing_file_returns_error(self):
        self._authenticate()
        response = self.client.post(IMPORT_URL, {}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.json())

    def test_import_requires_authentication_and_authorisation(self):
        upload = csv_file("name,start_date,end_date,status\nX,2026-01-01,2026-01-01,true\n")
        self.assertEqual(
            self.client.post(IMPORT_URL, {"file": upload}, format="multipart").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self._authenticate(self.member)
        upload = csv_file("name,start_date,end_date,status\nX,2026-01-01,2026-01-01,true\n")
        self.assertEqual(
            self.client.post(IMPORT_URL, {"file": upload}, format="multipart").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(Holiday.objects.count(), 0)


class ConcurrentHolidayImportTests(TransactionTestCase):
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

    def _import(self) -> int:
        try:
            client = APIClient()
            client.force_authenticate(user=self.manager)
            upload = csv_file(
                "name,start_date,end_date,status\nRace Day,2026-07-04,2026-07-04,true\n"
            )
            response = client.post(IMPORT_URL, {"file": upload}, format="multipart")
            return response.status_code
        finally:
            connections.close_all()

    def test_concurrent_imports_of_same_row_do_not_both_succeed(self):
        codes = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(self._import), executor.submit(self._import)]
            for future in as_completed(futures):
                codes.append(future.result())

        self.assertIn(status.HTTP_201_CREATED, codes)
        self.assertIn(status.HTTP_400_BAD_REQUEST, codes)
        self.assertEqual(Holiday.objects.filter(name="Race Day").count(), 1)
