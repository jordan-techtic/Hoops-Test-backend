from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from profiles.models import UserProfile
from users.delivery import InvitationDeliveryError
from users.models import UserInvitation

LIST_URL = "/api/manage-users/users/"
INVITE_URL = "/api/manage-users/invitations/"


def status_url(user_id: int) -> str:
    return f"/api/manage-users/users/{user_id}/status/"


class ManageUsersAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "test-password-123"
        self.manager = User.objects.create_user(
            username="manager",
            password=self.password,
            email="manager@example.com",
            first_name="Morgan",
            last_name="Manager",
            is_active=True,
        )
        manager_profile = self.manager.profile
        manager_profile.can_manage_users = True
        manager_profile.role = "Director"
        manager_profile.save()

        self.member = User.objects.create_user(
            username="member",
            password=self.password,
            email="member@example.com",
            first_name="Taylor",
            last_name="Member",
            is_active=True,
        )
        member_profile = self.member.profile
        member_profile.role = "Analyst"
        member_profile.last_active_at = timezone.now()
        member_profile.save()

        self.inactive = User.objects.create_user(
            username="inactive",
            password=self.password,
            email="inactive@example.com",
            is_active=False,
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

    def test_list_requires_authentication(self):
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_denied_without_management_permission(self):
        self._authenticate(self.member)
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_denied_for_inactive_manager(self):
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        self.client.force_authenticate(user=self.manager)

        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_returns_users_with_filter_options(self):
        self._authenticate()
        response = self.client.get(LIST_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["page"], 1)
        self.assertEqual(body["page_size"], 20)
        self.assertGreaterEqual(body["total"], 3)
        self.assertEqual(body["filter_options"]["statuses"], ["active", "inactive"])
        self.assertIn("Director", body["filter_options"]["roles"])
        self.assertIn("Analyst", body["filter_options"]["roles"])

        by_email = {row["email"]: row for row in body["results"]}
        member_row = by_email["member@example.com"]
        self.assertEqual(member_row["role"], "Analyst")
        self.assertEqual(member_row["status"], "active")
        self.assertIsNotNone(member_row["last_active_at"])
        self.assertEqual(by_email["inactive@example.com"]["status"], "inactive")
        self.assertIsNone(by_email["manager@example.com"]["last_active_at"])

    def test_list_search_by_name_and_email(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "Taylor"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        emails = {row["email"] for row in response.json()["results"]}
        self.assertEqual(emails, {"member@example.com"})

        response = self.client.get(LIST_URL, {"search": "MANAGER@EXAMPLE"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        emails = {row["email"] for row in response.json()["results"]}
        self.assertEqual(emails, {"manager@example.com"})

    def test_list_search_no_matches_returns_empty_page_one(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"search": "no-such-person"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["total"], 0)
        self.assertEqual(body["page"], 1)

    def test_list_filter_by_role_and_status_combined(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"role": "Analyst", "status": "active"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["results"][0]["email"], "member@example.com")

    def test_list_invalid_status_returns_400(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"status": "blocked"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_invalid_page_returns_400(self):
        self._authenticate()
        self.assertEqual(
            self.client.get(LIST_URL, {"page": "0"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(LIST_URL, {"page": "abc"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_list_out_of_range_page_returns_400(self):
        self._authenticate()
        response = self.client.get(LIST_URL, {"page": "99"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_pagination(self):
        bulk_users = []
        for index in range(25):
            user = User.objects.create_user(
                username=f"bulk{index}",
                password=self.password,
                email=f"bulk{index}@example.com",
                first_name="Bulk",
                last_name=str(index),
            )
            profile = user.profile
            profile.role = "Bulk"
            profile.save()
            bulk_users.append(user)

        self._authenticate()
        page_one = self.client.get(LIST_URL, {"role": "Bulk"})
        self.assertEqual(page_one.status_code, status.HTTP_200_OK)
        body_one = page_one.json()
        self.assertEqual(body_one["page"], 1)
        self.assertEqual(body_one["total"], 25)
        self.assertEqual(len(body_one["results"]), 20)

        page_two = self.client.get(LIST_URL, {"role": "Bulk", "page": "2"})
        self.assertEqual(page_two.status_code, status.HTTP_200_OK)
        body_two = page_two.json()
        self.assertEqual(body_two["page"], 2)
        self.assertEqual(len(body_two["results"]), 5)

    def test_list_server_error_has_no_user_payload(self):
        self._authenticate()
        with patch("users.views.build_filtered_user_queryset", side_effect=RuntimeError("boom")):
            response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        body = response.json()
        self.assertEqual(body["code"], "server_error")
        self.assertNotIn("results", body)

    def test_invitation_success(self):
        self._authenticate()
        response = self.client.post(
            INVITE_URL,
            {"email": "new.person@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertEqual(body["email"], "new.person@example.com")
        self.assertEqual(body["access"], "team_member")
        self.assertEqual(body["status"], "submitted")
        self.assertTrue(UserInvitation.objects.filter(email="new.person@example.com").exists())

    def test_invitation_requires_management_permission(self):
        self._authenticate(self.member)
        response = self.client.post(
            INVITE_URL,
            {"email": "new.person@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(UserInvitation.objects.count(), 0)

    def test_invitation_rejects_missing_and_invalid_email(self):
        self._authenticate()
        self.assertEqual(
            self.client.post(INVITE_URL, {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(INVITE_URL, {"email": ""}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(INVITE_URL, {"email": "not-email"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invitation_rejects_existing_account_email_case_insensitive(self):
        self._authenticate()
        response = self.client.post(
            INVITE_URL,
            {"email": "MEMBER@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(UserInvitation.objects.count(), 0)

    def test_invitation_delivery_failure_returns_500_and_rolls_back(self):
        self._authenticate()
        with patch(
            "users.views.submit_invitation_delivery",
            side_effect=InvitationDeliveryError("delivery failed"),
        ):
            response = self.client.post(
                INVITE_URL,
                {"email": "delivery.fail@example.com"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(UserInvitation.objects.filter(email="delivery.fail@example.com").exists())

    def test_status_update_enable_and_disable(self):
        self.member.is_active = False
        self.member.save(update_fields=["is_active"])
        self._authenticate()

        response = self.client.patch(
            status_url(self.member.pk),
            {"status": "active"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"id": self.member.pk, "status": "active"})
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

        response = self.client.patch(
            status_url(self.member.pk),
            {"status": "inactive"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)

    def test_status_update_denied_without_permission(self):
        self._authenticate(self.member)
        response = self.client.patch(
            status_url(self.manager.pk),
            {"status": "inactive"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.manager.refresh_from_db()
        self.assertTrue(self.manager.is_active)

    def test_status_update_invalid_status(self):
        self._authenticate()
        response = self.client.patch(
            status_url(self.member.pk),
            {"status": "paused"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_status_update_not_found(self):
        self._authenticate()
        response = self.client.patch(
            status_url(999999),
            {"status": "inactive"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_status_update_cannot_disable_self(self):
        self._authenticate()
        response = self.client.patch(
            status_url(self.manager.pk),
            {"status": "inactive"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("own account", response.json()["detail"].lower())
        self.manager.refresh_from_db()
        self.assertTrue(self.manager.is_active)

    def test_status_update_cannot_disable_last_manager(self):
        from users.services import StatusSafeguardError, update_account_status

        backup_manager = User.objects.create_user(
            username="backup",
            password=self.password,
            email="backup@example.com",
            is_active=True,
        )
        backup_profile = backup_manager.profile
        backup_profile.can_manage_users = True
        backup_profile.save()

        self._authenticate()
        response = self.client.patch(
            status_url(backup_manager.pk),
            {"status": "inactive"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        with self.assertRaises(StatusSafeguardError) as ctx:
            update_account_status(
                actor=self.manager,
                target_user_id=self.manager.pk,
                status="inactive",
            )
        self.assertIn("own account", str(ctx.exception).lower())

    def test_status_save_failure_leaves_prior_status(self):
        self._authenticate()
        with patch.object(User, "save", side_effect=RuntimeError("save failed")):
            response = self.client.patch(
                status_url(self.member.pk),
                {"status": "inactive"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)


class ConcurrentStatusSafeguardTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.password = "test-password-123"
        self.manager_one = User.objects.create_user(
            username="mgr1",
            password=self.password,
            email="mgr1@example.com",
            is_active=True,
        )
        profile_one = self.manager_one.profile
        profile_one.can_manage_users = True
        profile_one.save()

        self.manager_two = User.objects.create_user(
            username="mgr2",
            password=self.password,
            email="mgr2@example.com",
            is_active=True,
        )
        profile_two = self.manager_two.profile
        profile_two.can_manage_users = True
        profile_two.save()

    def _disable(self, actor: User, target_id: int) -> int:
        try:
            client = APIClient()
            client.force_authenticate(user=actor)
            response = client.patch(
                status_url(target_id),
                {"status": "inactive"},
                format="json",
            )
            return response.status_code
        finally:
            connections.close_all()

    def test_concurrent_disable_of_last_two_managers_allows_only_one(self):
        codes = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self._disable, self.manager_one, self.manager_two.pk),
                executor.submit(self._disable, self.manager_two, self.manager_one.pk),
            ]
            for future in as_completed(futures):
                codes.append(future.result())

        self.assertIn(status.HTTP_200_OK, codes)
        self.assertIn(status.HTTP_409_CONFLICT, codes)

        active_managers = UserProfile.objects.filter(
            can_manage_users=True,
            user__is_active=True,
        ).count()
        self.assertEqual(active_managers, 1)