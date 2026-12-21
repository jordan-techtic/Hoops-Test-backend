from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from profiles import services as profile_services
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

    def test_patch_profile_rejects_role_self_assignment(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.role = "Analyst"
        profile.can_manage_users = False
        profile.save(update_fields=["role", "can_manage_users"])
        self._authenticate()

        response = self.client.patch(
            "/api/me/profile/",
            {"role": "Marketing Team Member"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        profile.refresh_from_db()
        self.assertEqual(profile.role, "Analyst")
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
        body = response.json()
        self.assertEqual(set(body), {"detail", "access", "refresh"})
        self.assertEqual(body["detail"], "Password changed.")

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
        changed = self.client.post(
            "/api/me/password/",
            {
                "current_password": self.password,
                "new_password": "new-secure-pass-456",
                "confirm_password": "new-secure-pass-456",
            },
            format="json",
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {changed.json()['access']}")

        response = self.client.get("/api/me/password/last-updated/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.json()["last_changed_at"])

    def test_password_change_rejects_password_failing_validators(self):
        self._authenticate()
        response = self.client.post(
            "/api/me/password/",
            {
                "current_password": self.password,
                "new_password": "a",
                "confirm_password": "a",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["code"], "invalid")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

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

    def _change_password(self, new_password: str = "new-secure-pass-456"):
        return self.client.post(
            "/api/me/password/",
            {
                "current_password": self.password,
                "new_password": new_password,
                "confirm_password": new_password,
            },
            format="json",
        )

    def test_patch_profile_saves_only_submitted_columns(self):
        self._authenticate()
        stamp = timezone.now() - timedelta(days=3)
        real_get_or_create = profile_services.get_or_create_profile

        def stale_profile(user):
            # Load the profile, then change the account behind the request's back, as a
            # manager disabling the user mid-request would.
            profile = real_get_or_create(user)
            User.objects.filter(pk=user.pk).update(is_active=False, password="concurrent")
            UserProfile.objects.filter(pk=profile.pk).update(
                can_manage_users=True,
                last_active_at=stamp,
                password_changed_at=stamp,
            )
            return profile

        with patch("profiles.views.get_or_create_profile", side_effect=stale_profile):
            response = self.client.patch(
                "/api/me/profile/",
                {"first_name": "Jordan", "phone": "+1-555-0001"},
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user = User.objects.get(pk=self.user.pk)
        self.assertEqual(user.first_name, "Jordan")
        self.assertFalse(user.is_active)
        self.assertEqual(user.password, "concurrent")
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.phone, "+1-555-0001")
        self.assertTrue(profile.can_manage_users)
        self.assertEqual(profile.last_active_at, stamp)
        self.assertEqual(profile.password_changed_at, stamp)
        self.assertIsNotNone(profile.updated_at)

    def test_password_change_revokes_old_tokens_and_returns_new_pair(self):
        tokens = self.client.post(
            "/api/auth/token/",
            {"username": self.user.username, "password": self.password},
            format="json",
        ).json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        response = self._change_password()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()

        old_access = self.client.get("/api/me/profile/")
        self.assertEqual(old_access.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(old_access.json()["code"], "password_changed")

        self.client.credentials()
        old_refresh = self.client.post(
            "/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(old_refresh.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(old_refresh.json()["code"], "password_changed")

        new_refresh = self.client.post(
            "/api/auth/token/refresh/", {"refresh": body["refresh"]}, format="json"
        )
        self.assertEqual(new_refresh.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
        self.assertEqual(self.client.get("/api/me/profile/").status_code, status.HTTP_200_OK)

    def test_inactive_user_with_valid_token_gets_401_user_inactive(self):
        self._authenticate()
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.get("/api/me/profile/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            response.json(), {"detail": "User is inactive", "code": "user_inactive"}
        )

    def test_user_email_is_unique_case_insensitively_in_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="dupe", email="PROFILE@example.com")
        # Blank emails stay allowed for any number of accounts.
        User.objects.create_user(username="blank1", email="")
        User.objects.create_user(username="blank2", email="")

    def test_patch_profile_email_race_returns_409(self):
        self._authenticate()
        with patch("profiles.views.email_in_use", return_value=False):
            response = self.client.patch(
                "/api/me/profile/",
                {"first_name": "Racer", "email": "OTHER@example.com"},
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.json()["code"], "conflict")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "profile@example.com")
        self.assertEqual(self.user.first_name, "Pat")

    def test_private_avatar_serves_real_content_type(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.avatar = self._make_test_image()
        profile.save()
        self._authenticate()

        url = reverse("profiles-private-avatar", kwargs={"user_id": self.user.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG"))

    def test_private_avatar_missing_file_returns_404(self):
        profile = UserProfile.objects.get(user=self.user)
        profile.avatar = self._make_test_image()
        profile.save()
        profile.avatar.storage.delete(profile.avatar.name)
        self._authenticate()

        url = reverse("profiles-private-avatar", kwargs={"user_id": self.user.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.json(), {"detail": "Not found.", "code": "not_found"})

    def test_private_avatar_without_avatar_returns_structured_404(self):
        self._authenticate()
        url = reverse("profiles-private-avatar", kwargs={"user_id": self.user.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.json(), {"detail": "Not found.", "code": "not_found"})

    def test_avatar_uploads_go_to_temporary_media_root(self):
        from django.conf import settings

        profile = UserProfile.objects.get(user=self.user)
        profile.avatar = self._make_test_image()
        profile.save()
        path = profile.avatar.path
        self.assertFalse(path.startswith(str(settings.BASE_DIR)))
        self.assertTrue(path.startswith(str(settings.MEDIA_ROOT)))


class LastActiveTrackingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "test-password-123"
        self.user = User.objects.create_user(username="active", password=self.password)

    def _last_active(self):
        return UserProfile.objects.get(user=self.user).last_active_at

    def _set_last_active(self, value):
        UserProfile.objects.filter(user=self.user).update(last_active_at=value)

    def _tokens(self):
        response = self.client.post(
            "/api/auth/token/",
            {"username": "active", "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.json()

    def test_token_obtain_records_activity(self):
        self.assertIsNone(self._last_active())
        self._tokens()
        self.assertIsNotNone(self._last_active())

    def test_token_refresh_records_activity(self):
        tokens = self._tokens()
        old = timezone.now() - timedelta(hours=1)
        self._set_last_active(old)

        response = self.client.post(
            "/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(self._last_active(), old)

    def test_authenticated_request_records_activity_throttled(self):
        tokens = self._tokens()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        recent = timezone.now() - timedelta(minutes=1)
        self._set_last_active(recent)
        self.assertEqual(self.client.get("/api/auth/status/").status_code, 200)
        self.assertEqual(self._last_active(), recent)

        stale = timezone.now() - timedelta(minutes=10)
        self._set_last_active(stale)
        self.assertEqual(self.client.get("/api/auth/status/").status_code, 200)
        self.assertGreater(self._last_active(), stale)

    @override_settings(
        CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    )
    def test_cache_skips_database_within_interval(self):
        from django.core.cache import cache

        cache.clear()
        tokens = self._tokens()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        stale = timezone.now() - timedelta(minutes=10)
        self._set_last_active(stale)

        # The token obtain above already used this interval's slot, so no write happens.
        with self.assertNumQueries(1):  # only the user lookup for authentication
            self.client.get("/api/auth/status/")
        self.assertEqual(self._last_active(), stale)
        cache.clear()
