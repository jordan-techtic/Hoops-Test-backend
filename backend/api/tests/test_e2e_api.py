"""End-to-end API flow exercising every HTTP endpoint against the test database."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from apps.calendar.models import Activity, CalendarOverlay, Observance
from apps.calendar.permissions import MARKETING_TEAM_MEMBER_ROLE
from apps.management.models import ActivityType, Category, Holiday

PASSWORD = "e2e-password-abc123"


def _make_png() -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="blue").save(buffer, format="PNG")
    buffer.seek(0)
    return SimpleUploadedFile("avatar.png", buffer.read(), content_type="image/png")


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.fixture
def manager(db) -> User:
    user = User.objects.create_user(
        username="e2e_manager",
        password=PASSWORD,
        email="e2e.manager@example.com",
        first_name="E2E",
        last_name="Manager",
        is_active=True,
    )
    profile = user.profile
    profile.can_manage_users = True
    profile.role = "Director"
    profile.save()
    return user


@pytest.fixture
def member(db) -> User:
    user = User.objects.create_user(
        username="e2e_member",
        password=PASSWORD,
        email="e2e.member@example.com",
        first_name="E2E",
        last_name="Member",
        is_active=True,
    )
    user.profile.role = "Analyst"
    user.profile.save()
    return user


@pytest.fixture
def marketer(db) -> User:
    user = User.objects.create_user(
        username="e2e_marketer",
        password=PASSWORD,
        email="e2e.marketer@example.com",
        first_name="E2E",
        last_name="Marketer",
        is_active=True,
    )
    user.profile.role = MARKETING_TEAM_MEMBER_ROLE
    user.profile.save()
    return user


def _obtain_tokens(
    api: APIClient, username: str, *, password: str = PASSWORD
) -> dict[str, str]:
    response = api.post(
        "/api/auth/token/",
        {"username": username, "password": password},
        format="json",
    )
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert "access" in body and "refresh" in body
    return body


def _auth(api: APIClient, access: str) -> None:
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")


@pytest.mark.django_db
def test_full_api_end_to_end(
    client: APIClient,
    manager: User,
    member: User,
    marketer: User,
):
    health = client.get("/api/health/")
    assert health.status_code == status.HTTP_200_OK
    assert health.json() == {"status": "healthy", "database": "ok"}

    bad_login = client.post(
        "/api/auth/token/",
        {"username": "e2e_manager", "password": "wrong"},
        format="json",
    )
    assert bad_login.status_code == status.HTTP_401_UNAUTHORIZED
    assert bad_login.json()["code"] == "no_active_account"

    tokens = _obtain_tokens(client, "e2e_manager")
    access, refresh = tokens["access"], tokens["refresh"]

    bad_refresh = client.post(
        "/api/auth/token/refresh/",
        {"refresh": "not-a-valid-refresh-token"},
        format="json",
    )
    assert bad_refresh.status_code == status.HTTP_401_UNAUTHORIZED
    assert "detail" in bad_refresh.json()

    refreshed = client.post(
        "/api/auth/token/refresh/",
        {"refresh": refresh},
        format="json",
    )
    assert refreshed.status_code == status.HTTP_200_OK
    assert "access" in refreshed.json()

    unauth_status = client.get("/api/auth/status/")
    assert unauth_status.status_code == status.HTTP_401_UNAUTHORIZED
    assert unauth_status.json()["code"] == "not_authenticated"

    _auth(client, access)
    status_ok = client.get("/api/auth/status/")
    assert status_ok.status_code == status.HTTP_200_OK
    assert status_ok.json() == {
        "authenticated": True,
        "user_id": manager.pk,
        "username": "e2e_manager",
    }

    client.credentials()
    assert client.get("/api/me/profile/").status_code == status.HTTP_401_UNAUTHORIZED

    _auth(client, access)
    profile = client.get("/api/me/profile/")
    assert profile.status_code == status.HTTP_200_OK
    profile_body = profile.json()
    for key in (
        "first_name",
        "last_name",
        "email",
        "phone",
        "role",
        "bio",
        "organization_access",
        "avatar_url",
        "updated_at",
    ):
        assert key in profile_body

    bad_patch = client.patch("/api/me/profile/", {"email": "not-email"}, format="json")
    assert bad_patch.status_code == status.HTTP_400_BAD_REQUEST

    patched = client.patch(
        "/api/me/profile/",
        {
            "first_name": "Updated",
            "phone": "+1-555-9999",
            "bio": "E2E bio.",
        },
        format="json",
    )
    assert patched.status_code == status.HTTP_200_OK
    assert patched.json()["first_name"] == "Updated"
    assert patched.json()["phone"] == "+1-555-9999"

    last_pw = client.get("/api/me/password/last-updated/")
    assert last_pw.status_code == status.HTTP_200_OK
    assert "last_changed_at" in last_pw.json()

    bad_pw = client.post(
        "/api/me/password/",
        {
            "current_password": "wrong",
            "new_password": "new-e2e-pass-xyz",
            "confirm_password": "new-e2e-pass-xyz",
        },
        format="json",
    )
    assert bad_pw.status_code == status.HTTP_400_BAD_REQUEST

    new_password = "new-e2e-pass-xyz"
    changed_pw = client.post(
        "/api/me/password/",
        {
            "current_password": PASSWORD,
            "new_password": new_password,
            "confirm_password": new_password,
        },
        format="json",
    )
    assert changed_pw.status_code == status.HTTP_200_OK
    changed_body = changed_pw.json()
    assert changed_body["detail"] == "Password changed."
    assert changed_body["access"] and changed_body["refresh"]

    # The old access token is revoked by the password change; the returned one works.
    revoked = client.get("/api/me/password/last-updated/")
    assert revoked.status_code == status.HTTP_401_UNAUTHORIZED
    assert revoked.json()["code"] == "password_changed"
    _auth(client, changed_body["access"])
    assert client.get("/api/me/profile/").status_code == status.HTTP_200_OK

    tokens = _obtain_tokens(client, "e2e_manager", password=new_password)
    _auth(client, tokens["access"])

    after_pw = client.get("/api/me/password/last-updated/")
    assert after_pw.status_code == status.HTTP_200_OK
    assert after_pw.json()["last_changed_at"] is not None

    manager.profile.avatar = _make_png()
    manager.profile.save()
    avatar_path = f"/api/media/private/avatars/{manager.pk}/"

    client.credentials()
    assert client.get(avatar_path).status_code == status.HTTP_401_UNAUTHORIZED

    _auth(client, _obtain_tokens(client, "e2e_member")["access"])
    assert client.get(avatar_path).status_code == status.HTTP_403_FORBIDDEN

    _auth(client, _obtain_tokens(client, "e2e_manager", password=new_password)["access"])
    avatar = client.get(avatar_path)
    assert avatar.status_code == status.HTTP_200_OK
    assert avatar["Content-Type"].startswith("image/")

    client.credentials()
    assert client.get("/api/manage-users/users/").status_code == status.HTTP_401_UNAUTHORIZED

    member_tokens = _obtain_tokens(client, "e2e_member")
    _auth(client, member_tokens["access"])
    assert client.get("/api/manage-users/users/").status_code == status.HTTP_403_FORBIDDEN

    mgr_tokens = _obtain_tokens(client, "e2e_manager", password=new_password)
    _auth(client, mgr_tokens["access"])

    users_list = client.get("/api/manage-users/users/")
    assert users_list.status_code == status.HTTP_200_OK
    list_body = users_list.json()
    for key in ("page", "page_size", "total", "results", "filter_options"):
        assert key in list_body
    assert list_body["filter_options"]["statuses"] == ["active", "inactive"]

    assert client.get("/api/manage-users/users/", {"status": "bogus"}).status_code == (
        status.HTTP_400_BAD_REQUEST
    )

    invite_missing = client.post("/api/manage-users/invitations/", {}, format="json")
    assert invite_missing.status_code == status.HTTP_400_BAD_REQUEST

    invite_dup = client.post(
        "/api/manage-users/invitations/",
        {"email": "e2e.member@example.com"},
        format="json",
    )
    assert invite_dup.status_code == status.HTTP_409_CONFLICT

    invite_ok = client.post(
        "/api/manage-users/invitations/",
        {"email": "invite.e2e@example.com"},
        format="json",
    )
    assert invite_ok.status_code == status.HTTP_201_CREATED
    invite_body = invite_ok.json()
    assert invite_body["email"] == "invite.e2e@example.com"
    assert invite_body["access"] == "team_member"
    assert invite_body["status"] == "submitted"

    status_bad = client.patch(
        f"/api/manage-users/users/{member.pk}/status/",
        {"status": "paused"},
        format="json",
    )
    assert status_bad.status_code == status.HTTP_400_BAD_REQUEST

    status_missing = client.patch(
        "/api/manage-users/users/999999/status/",
        {"status": "inactive"},
        format="json",
    )
    assert status_missing.status_code == status.HTTP_404_NOT_FOUND

    disable = client.patch(
        f"/api/manage-users/users/{member.pk}/status/",
        {"status": "inactive"},
        format="json",
    )
    assert disable.status_code == status.HTTP_200_OK
    assert disable.json() == {"id": member.pk, "status": "inactive"}

    enable = client.patch(
        f"/api/manage-users/users/{member.pk}/status/",
        {"status": "active"},
        format="json",
    )
    assert enable.status_code == status.HTTP_200_OK
    assert enable.json()["status"] == "active"

    self_disable = client.patch(
        f"/api/manage-users/users/{manager.pk}/status/",
        {"status": "inactive"},
        format="json",
    )
    assert self_disable.status_code == status.HTTP_409_CONFLICT

    categories_url = "/api/management/categories"
    client.credentials()
    assert client.get(categories_url).status_code == status.HTTP_401_UNAUTHORIZED

    _auth(client, member_tokens["access"])
    assert client.get(categories_url).status_code == status.HTTP_403_FORBIDDEN
    assert client.post(categories_url, {"name": "Blocked"}, format="json").status_code == (
        status.HTTP_403_FORBIDDEN
    )
    assert Category.objects.count() == 0

    _auth(client, mgr_tokens["access"])
    assert client.get(categories_url, {"page": "abc"}).status_code == status.HTTP_400_BAD_REQUEST

    blank_category = client.post(categories_url, {"name": "  "}, format="json")
    assert blank_category.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in blank_category.json()["errors"]
    assert Category.objects.count() == 0

    created_category = client.post(
        categories_url,
        {"name": "E2E Category", "description": "From e2e"},
        format="json",
    )
    assert created_category.status_code == status.HTTP_201_CREATED
    created_body = created_category.json()
    assert created_body["name"] == "E2E Category"
    assert created_body["description"] == "From e2e"
    assert created_body["status"] is True
    category_id = created_body["id"]

    duplicate = client.post(categories_url, {"name": "E2E Category"}, format="json")
    assert duplicate.status_code == status.HTTP_201_CREATED

    listed = client.get(categories_url, {"search": "e2e category"})
    assert listed.status_code == status.HTTP_200_OK
    list_body = listed.json()
    assert list_body["page_size"] == 6
    assert list_body["total"] == 2
    assert {row["id"] for row in list_body["results"]} == {
        category_id,
        duplicate.json()["id"],
    }

    patched_category = client.patch(
        f"{categories_url}/{category_id}",
        {"description": "Updated e2e"},
        format="json",
    )
    assert patched_category.status_code == status.HTTP_200_OK
    assert patched_category.json()["description"] == "Updated e2e"
    assert patched_category.json()["created_date"] == created_body["created_date"]

    disabled = client.patch(
        f"{categories_url}/{category_id}/status",
        {"status": False},
        format="json",
    )
    assert disabled.status_code == status.HTTP_200_OK
    assert disabled.json() == {"id": category_id, "status": False}

    active_only = client.get(categories_url, {"active_only": "true"})
    assert active_only.status_code == status.HTTP_200_OK
    assert all(row["status"] is True for row in active_only.json()["results"])
    assert category_id not in {row["id"] for row in active_only.json()["results"]}

    ActivityType.objects.create(name="Uses e2e category", category_id=category_id)
    referenced_delete = client.delete(f"{categories_url}/{category_id}")
    assert referenced_delete.status_code == status.HTTP_409_CONFLICT
    assert Category.objects.filter(pk=category_id).exists()

    other_id = duplicate.json()["id"]
    deleted = client.delete(f"{categories_url}/{other_id}")
    assert deleted.status_code == status.HTTP_204_NO_CONTENT
    assert not Category.objects.filter(pk=other_id).exists()

    holidays_url = "/api/management/holidays"
    client.credentials()
    assert client.get(holidays_url).status_code == status.HTTP_401_UNAUTHORIZED

    _auth(client, member_tokens["access"])
    assert client.get(holidays_url).status_code == status.HTTP_403_FORBIDDEN
    assert client.post(
        holidays_url,
        {"name": "Blocked", "start_date": "2026-12-25", "end_date": "2026-12-25"},
        format="json",
    ).status_code == status.HTTP_403_FORBIDDEN
    assert Holiday.objects.count() == 0

    _auth(client, mgr_tokens["access"])
    assert client.get(holidays_url, {"page": "abc"}).status_code == status.HTTP_400_BAD_REQUEST

    blank_holiday = client.post(
        holidays_url,
        {"name": "  ", "start_date": "2026-12-25", "end_date": "2026-12-25"},
        format="json",
    )
    assert blank_holiday.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in blank_holiday.json()["errors"]

    reversed_holiday = client.post(
        holidays_url,
        {"name": "Bad range", "start_date": "2026-12-26", "end_date": "2026-12-25"},
        format="json",
    )
    assert reversed_holiday.status_code == status.HTTP_400_BAD_REQUEST
    assert "end_date" in reversed_holiday.json()["errors"]
    assert Holiday.objects.count() == 0

    created_holiday = client.post(
        holidays_url,
        {"name": "E2E Holiday", "start_date": "2026-12-24", "end_date": "2026-12-26"},
        format="json",
    )
    assert created_holiday.status_code == status.HTTP_201_CREATED
    created_holiday_body = created_holiday.json()
    assert created_holiday_body["name"] == "E2E Holiday"
    assert created_holiday_body["start_date"] == "2026-12-24"
    assert created_holiday_body["end_date"] == "2026-12-26"
    assert created_holiday_body["status"] is True
    holiday_id = created_holiday_body["id"]

    duplicate_holiday = client.post(
        holidays_url,
        {"name": "E2E Holiday", "start_date": "2027-01-01", "end_date": "2027-01-01"},
        format="json",
    )
    assert duplicate_holiday.status_code == status.HTTP_201_CREATED

    listed_holidays = client.get(holidays_url, {"search": "e2e holiday"})
    assert listed_holidays.status_code == status.HTTP_200_OK
    holiday_list = listed_holidays.json()
    assert holiday_list["page_size"] == 6
    assert holiday_list["total"] == 2

    patched_holiday = client.patch(
        f"{holidays_url}/{holiday_id}",
        {"end_date": "2026-12-25"},
        format="json",
    )
    assert patched_holiday.status_code == status.HTTP_200_OK
    assert patched_holiday.json()["end_date"] == "2026-12-25"

    disabled_holiday = client.patch(
        f"{holidays_url}/{holiday_id}/status",
        {"status": False},
        format="json",
    )
    assert disabled_holiday.status_code == status.HTTP_200_OK
    assert disabled_holiday.json() == {"id": holiday_id, "status": False}

    import_csv = SimpleUploadedFile(
        "holidays.csv",
        b"name,start_date,end_date,status\nImported Day,2026-11-11,2026-11-11,false\n",
        content_type="text/csv",
    )
    imported = client.post(f"{holidays_url}/import", {"file": import_csv}, format="multipart")
    assert imported.status_code == status.HTTP_201_CREATED
    assert imported.json() == {"imported_count": 1}
    imported_row = Holiday.objects.get(name="Imported Day")
    assert imported_row.status is False

    bad_import = SimpleUploadedFile(
        "holidays.csv",
        b"name,start_date,end_date,status\nImported Day,2026-11-11,2026-11-11,true\n",
        content_type="text/csv",
    )
    duplicate_import = client.post(
        f"{holidays_url}/import",
        {"file": bad_import},
        format="multipart",
    )
    assert duplicate_import.status_code == status.HTTP_400_BAD_REQUEST
    assert "row_errors" in duplicate_import.json()
    assert Holiday.objects.filter(name="Imported Day").count() == 1

    extra_holiday_id = duplicate_holiday.json()["id"]
    deleted_holiday = client.delete(f"{holidays_url}/{extra_holiday_id}")
    assert deleted_holiday.status_code == status.HTTP_204_NO_CONTENT
    assert not Holiday.objects.filter(pk=extra_holiday_id).exists()
    assert Holiday.objects.filter(pk=holiday_id).exists()

    activity_types_url = "/api/management/activity-types"
    client.credentials()
    assert client.get(activity_types_url).status_code == status.HTTP_401_UNAUTHORIZED

    _auth(client, member_tokens["access"])
    assert client.get(activity_types_url).status_code == status.HTTP_403_FORBIDDEN
    assert client.post(activity_types_url, {"name": "Blocked"}, format="json").status_code == (
        status.HTTP_403_FORBIDDEN
    )

    _auth(client, mgr_tokens["access"])
    blank_type = client.post(activity_types_url, {"name": "  "}, format="json")
    assert blank_type.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in blank_type.json()["errors"]

    unsupported_create = client.post(
        activity_types_url,
        {"name": "With color", "color": "#112233"},
        format="json",
    )
    assert unsupported_create.status_code == status.HTTP_400_BAD_REQUEST
    assert "color" in unsupported_create.json()["errors"]

    created_type = client.post(
        activity_types_url,
        {"name": "E2E Activity Type", "icon": "star"},
        format="json",
    )
    assert created_type.status_code == status.HTTP_201_CREATED
    created_type_body = created_type.json()
    assert created_type_body["name"] == "E2E Activity Type"
    assert created_type_body["icon"] == "star"
    assert created_type_body["description"] is None
    assert created_type_body["category"] is None
    assert created_type_body["color"] is None
    assert created_type_body["status"] is True
    activity_type_id = created_type_body["id"]

    duplicate_type = client.post(activity_types_url, {"name": "E2E Activity Type"}, format="json")
    assert duplicate_type.status_code == status.HTTP_201_CREATED

    listed_types = client.get(activity_types_url, {"search": "e2e activity type"})
    assert listed_types.status_code == status.HTTP_200_OK
    assert listed_types.json()["page_size"] == 6
    assert listed_types.json()["total"] == 2

    type_category = client.post(
        categories_url,
        {"name": "E2E Type Category"},
        format="json",
    )
    assert type_category.status_code == status.HTTP_201_CREATED
    type_category_id = type_category.json()["id"]

    patched_type = client.patch(
        f"{activity_types_url}/{activity_type_id}",
        {
            "description": "From e2e",
            "category_id": type_category_id,
            "color": "A1B2C3",
        },
        format="json",
    )
    assert patched_type.status_code == status.HTTP_200_OK
    assert patched_type.json()["description"] == "From e2e"
    assert patched_type.json()["category"]["id"] == type_category_id
    assert patched_type.json()["color"] == "#A1B2C3"
    assert patched_type.json()["created_date"] == created_type_body["created_date"]

    disabled_type = client.patch(
        f"{activity_types_url}/{activity_type_id}/status",
        {"status": False},
        format="json",
    )
    assert disabled_type.status_code == status.HTTP_200_OK
    assert disabled_type.json() == {"id": activity_type_id, "status": False}

    extra_type_id = duplicate_type.json()["id"]
    deleted_type = client.delete(f"{activity_types_url}/{extra_type_id}")
    assert deleted_type.status_code == status.HTTP_204_NO_CONTENT
    assert not ActivityType.objects.filter(pk=extra_type_id).exists()
    assert ActivityType.objects.filter(pk=activity_type_id).exists()

    activities_url = "/api/calendar/activities/"
    annotations_url = "/api/calendar/annotations/"

    client.credentials()
    assert client.get(activities_url, {"start": "2026-09-01", "end": "2026-09-30"}).status_code == (
        status.HTTP_401_UNAUTHORIZED
    )
    assert client.get(
        annotations_url,
        {"start_date": "2026-09-01", "end_date": "2026-09-30"},
    ).status_code == status.HTTP_401_UNAUTHORIZED

    _auth(client, member_tokens["access"])
    assert client.get(activities_url, {"start": "2026-09-01", "end": "2026-09-30"}).status_code == (
        status.HTTP_403_FORBIDDEN
    )
    assert client.get(
        annotations_url,
        {"start_date": "2026-09-01", "end_date": "2026-09-30"},
    ).status_code == status.HTTP_403_FORBIDDEN

    marketer_tokens = _obtain_tokens(client, "e2e_marketer")
    _auth(client, marketer_tokens["access"])

    assert client.get(activities_url).status_code == status.HTTP_400_BAD_REQUEST
    assert client.get(
        annotations_url,
        {"start_date": "2026-09-30", "end_date": "2026-09-01"},
    ).status_code == status.HTTP_400_BAD_REQUEST

    activity = Activity.objects.create(
        title="E2E campaign",
        start_date=date(2026, 9, 5),
        end_date=date(2026, 9, 12),
        campaign_code="E2E-Sep",
        activity_type=Activity.ActivityType.CONTENT,
        status=Activity.Status.SCHEDULED,
        description="E2E detail text",
        estimated_revenue_amount=Decimal("1000.00"),
        estimated_revenue_currency="USD",
        conversion_value=Decimal("25"),
    )
    draft = Activity.objects.create(
        title="Draft only",
        start_date=date(2026, 9, 6),
        end_date=date(2026, 9, 7),
        campaign_code="DRAFT",
        activity_type=Activity.ActivityType.PROMOTION,
        status=Activity.Status.DRAFT,
    )
    Observance.objects.create(name="E2E Observance", date=date(2026, 9, 11))
    CalendarOverlay.objects.create(
        label="E2E overlay",
        color="#A1B2C3",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 9, 30),
    )

    activities = client.get(
        activities_url,
        {"start": "2026-09-01", "end": "2026-09-30"},
    )
    assert activities.status_code == status.HTTP_200_OK
    activities_body = activities.json()
    assert activities_body["count"] == 1
    assert len(activities_body["results"]) == 1
    row = activities_body["results"][0]
    assert row["id"] == str(activity.id)
    assert row["title"] == "E2E campaign"
    assert row["activity_type"] == "content"

    filtered = client.get(
        activities_url,
        {"start": "2026-09-01", "end": "2026-09-30", "activity_type": "content"},
    )
    assert filtered.status_code == status.HTTP_200_OK
    assert filtered.json()["count"] == 1

    assert client.get(
        activities_url,
        {"start": "2026-09-01", "end": "2026-09-30", "activity_type": "promotion"},
    ).status_code == status.HTTP_400_BAD_REQUEST

    detail_url = f"/api/calendar/activities/{activity.id}/"
    assert client.get(f"/api/calendar/activities/{draft.id}/").status_code == (
        status.HTTP_404_NOT_FOUND
    )
    missing_detail = client.get(
        "/api/calendar/activities/00000000-0000-0000-0000-000000000099/"
    )
    assert missing_detail.status_code == status.HTTP_404_NOT_FOUND

    detail = client.get(detail_url)
    assert detail.status_code == status.HTTP_200_OK
    detail_body = detail.json()
    assert detail_body["id"] == str(activity.id)
    assert detail_body["detail"]["description"] == "E2E detail text"
    assert detail_body["detail"]["estimated_revenue"] == {
        "amount": "1000",
        "currency": "USD",
    }
    assert detail_body["detail"]["conversion_metric"] == {
        "value": "25",
        "unit": "percent",
    }

    annotations = client.get(
        annotations_url,
        {"start_date": "2026-09-01", "end_date": "2026-09-30"},
    )
    assert annotations.status_code == status.HTTP_200_OK
    annotations_body = annotations.json()
    assert len(annotations_body["observances"]) == 1
    assert annotations_body["observances"][0]["name"] == "E2E Observance"
    assert len(annotations_body["overlays"]) == 1
    assert annotations_body["overlays"][0]["label"] == "E2E overlay"
    assert annotations_body["overlays"][0]["color"] == "#A1B2C3"

    not_found = client.get("/api/no-such-route/")
    assert not_found.status_code == status.HTTP_404_NOT_FOUND
    assert not_found.json()["code"] == "not_found"