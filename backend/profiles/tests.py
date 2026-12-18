from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from profiles.models import Organization, OrganizationMembership, UserProfile


class ProfileAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "test-password-123"
        self.user = User.objects.create_user(
            username="profileuser",
            password=self.password,
            email="profile@example.com",
            first_name="Pat",
            last_name="Lee",
        )
        profile = self.user.profile
        profile.phone = "+1-555-0100"
        profile.role = "Analyst"
        profile.bio = "Hoops fan."
        profile.save()
        self.other_user = User.objects.create_user(
            username="otheruser",
            password=self.password,
            email="other@example.com",
        )
        org = Organization.objects.create(name="Hoops HQ")
        OrganizationMembership.objects.create(user=self.user, organization=org)

    def _access_token(self, username: str) -> str:
        response = self.client.post(
            "/api/auth/token/",
            {"username": username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.json()["access"]

    def _authenticate(self, user: User | None = None) -> None:
        subject = user or self.user
        token = self._access_token(subject.username)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    @staticmethod
    def _make_test_image() -> SimpleUploadedFile:
        buffer = BytesIO()
        Image.new("RGB", (8, 8), color="red").save(buffer, format="PNG")
        buffer.seek(0)
        return SimpleUploadedFile("avatar.png", buffer.read(), content_type="image/png")

    def test_get_profile_requires_authentication(self):
        response = self.client.get("/api/me/profile/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        body = response.json()
        self.assertEqual(body["code"], "not_authenticated")
        self.assertIn("detail", body)

    def test_get_profile_returns_own_data(self):
        self._authenticate()
        response = self.client.get("/api/me/profile/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["first_name"], "Pat")
        self.assertEqual(body["last_name"], "Lee")
        self.assertEqual(body["email"], "profile@example.com")
        self.assertEqual(body["phone"], "+1-555-0100")
        self.assertEqual(body["role"], "Analyst")
        self.assertEqual(body["bio"], "Hoops fan.")
        self.assertEqual(body["organization_access"], [{"name": "Hoops HQ"}])
        self.assertIsNone(body["avatar_url"])
        self.assertIsNone(body["updated_at"])

    def test_get_profile_inactive_user_forbidden(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.client.force_authenticate(user=self.user)

        response = self.client.get("/api/me/profile/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("detail", response.json())

    def test_get_profile_server_error_returns_generic_payload(self):
        self._authenticate()
        with patch("profiles.views.serialize_profile", side_effect=RuntimeError("boom")):
            response = self.client.get("/api/me/profile/")

        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        body = response.json()
        self.assertEqual(body["code"], "server_error")
        self.assertNotIn("email", body)

    def test_patch_profile_updates_fields(self):
        self._authenticate()
        response = self.client.patch(
            "/api/me/profile/",
            {
                "first_name": "Jordan",
                "last_name": "Kim",
                "email": "jordan@example.com",
                "phone": "+1-555-0199",
                "role": "Coach",
                "bio": "Updated bio.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["first_name"], "Jordan")
        self.assertEqual(body["email"], "jordan@example.com")
        self.assertIsNotNone(body["updated_at"])

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Jordan")
        self.assertEqual(self.user.email, "jordan@example.com")

    def test_patch_profile_rejects_blank_email_without_saving(self):
        self._authenticate()
        response = self.client.patch(
            "/api/me/profile/",
            {"first_name": "ShouldNotSave", "email": ""},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Pat")

    def test_patch_profile_rejects_invalid_email_without_saving(self):
        self._authenticate()
        response = self.client.patch(
            "/api/me/profile/",
            {"first_name": "ShouldNotSave", "email": "not-an-email"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Pat")

    def test_patch_profile_rejects_unknown_fields(self):
        self._authenticate()
        response = self.client.patch(
            "/api/me/profile/",
            {"can_manage_users": True, "user_id": self.user.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        profile = UserProfile.objects.get(user=self.user)
        self.assertFalse(profile.can_manage_users)

    def test_patch_profile_role_does_not_grant_user_management(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.can_manage_users = False
        profile.save(update_fields=["can_manage_users"])
        self._authenticate()

        response = self.client.patch("/api/me/profile/", {"role": "Admin"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.role, "Admin")
        self.assertFalse(profile.can_manage_users)

    def test_patch_profile_email_conflict_returns_409(self):
        self._authenticate()
        response = self.client.patch(
            "/api/me/profile/",
            {"email": self.other_user.email},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "profile@example.com")

    def test_password_change_success_updates_password_and_timestamp(self):
        self._authenticate()
        response = self.client.post(
            "/api/me/password/",
            {
                "current_password": self.password,
                "new_password": "new-secure-pass-456",
                "confirm_password": "new-secure-pass-456",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"detail": "Password changed."})

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("new-secure-pass-456"))
        profile = UserProfile.objects.get(user=self.user)
        self.assertIsNotNone(profile.password_changed_at)

    def test_password_change_wrong_current_password(self):
        self._authenticate()
        profile = UserProfile.objects.get(user=self.user)
        previous_changed = profile.password_changed_at

        response = self.client.post(
            "/api/me/password/",
            {
                "current_password": "wrong-password",
                "new_password": "new-secure-pass-456",
                "confirm_password": "new-secure-pass-456",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))
        profile.refresh_from_db()
        self.assertEqual(profile.password_changed_at, previous_changed)

    def test_password_change_mismatched_confirmation(self):
        self._authenticate()
        response = self.client.post(
            "/api/me/password/",
            {
                "current_password": self.password,
                "new_password": "new-secure-pass-456",
                "confirm_password": "different-pass-456",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_password_last_updated_authenticated(self):
        self._authenticate()
        response = self.client.get("/api/me/password/last-updated/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"last_changed_at": None})

    def test_password_last_updated_after_change(self):
        self._authenticate()
        self.client.post(
            "/api/me/password/",
            {
                "current_password": self.password,
                "new_password": "new-secure-pass-456",
                "confirm_password": "new-secure-pass-456",
            },
            format="json",
        )

        response = self.client.get("/api/me/password/last-updated/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.json()["last_changed_at"])

    def test_password_last_updated_requires_authentication(self):
        response = self.client.get("/api/me/password/last-updated/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_private_avatar_only_accessible_by_owner(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.avatar = self._make_test_image()
        profile.save()
        self._authenticate(self.other_user)

        url = reverse("profiles-private-avatar", kwargs={"user_id": self.user.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_private_avatar_accessible_by_owner(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.avatar = self._make_test_image()
        profile.save()
        self._authenticate()

        url = reverse("profiles-private-avatar", kwargs={"user_id": self.user.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response["Content-Type"].startswith("image/"))

    def test_profile_avatar_url_points_to_private_endpoint(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.avatar = self._make_test_image()
        profile.save()
        self._authenticate()

        response = self.client.get("/api/me/profile/")
        avatar_url = response.json()["avatar_url"]

        self.assertIsNotNone(avatar_url)
        self.assertIn(f"/api/media/private/avatars/{self.user.pk}/", avatar_url)

    def test_unauthenticated_profile_patch_denied(self):
        response = self.client.patch(
            "/api/me/profile/",
            {"first_name": "Hacker"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)