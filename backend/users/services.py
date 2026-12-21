from __future__ import annotations

import math
import re
from typing import Any

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q, QuerySet

from profiles.models import UserProfile
from profiles.services import get_or_create_profile

MANAGE_USERS_PAGE_SIZE = 6
PAGE_PATTERN = re.compile(r"[1-9][0-9]*")
PAGE_MAX_DIGITS = 9
INVALID_PAGE_MESSAGE = "Invalid page: must be a positive whole number (1, 2, 3, ...)."
ACCOUNT_STATUS_ACTIVE = "active"
ACCOUNT_STATUS_INACTIVE = "inactive"
FILTER_STATUSES = [ACCOUNT_STATUS_ACTIVE, ACCOUNT_STATUS_INACTIVE]


class UserListValidationError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class StatusSafeguardError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class StatusSaveError(Exception):
    pass


def user_account_status(user: User) -> str:
    return ACCOUNT_STATUS_ACTIVE if user.is_active else ACCOUNT_STATUS_INACTIVE


def format_last_active_at(profile: UserProfile) -> str | None:
    value = profile.last_active_at
    if value is None:
        return None
    return value.isoformat().replace("+00:00", "Z")


def distinct_profile_roles() -> list[str]:
    roles = (
        UserProfile.objects.exclude(role="")
        .values_list("role", flat=True)
        .distinct()
        .order_by("role")
    )
    return list(roles)


def build_filtered_user_queryset(
    *,
    search: str | None,
    role: str | None,
    status: str | None,
) -> QuerySet[User]:
    _validate_optional_query_text(search, "search")
    _validate_optional_query_text(role, "role")
    queryset = User.objects.select_related("profile").all()

    if search:
        # Every whitespace-separated term must match first name, last name or email, so
        # "Jane Doe" finds first_name="Jane", last_name="Doe".
        for term in search.split():
            queryset = queryset.filter(
                Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
                | Q(email__icontains=term)
            )

    if role:
        queryset = queryset.filter(profile__role=role)

    if status == ACCOUNT_STATUS_ACTIVE:
        queryset = queryset.filter(is_active=True)
    elif status == ACCOUNT_STATUS_INACTIVE:
        queryset = queryset.filter(is_active=False)

    return queryset.order_by("id")


def _validate_optional_query_text(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    if "\x00" in value:
        raise UserListValidationError(f"Invalid {label}.")
    return value


def parse_list_query_params(
    *,
    search: str | None,
    role: str | None,
    status: str | None,
    page_raw: str | None,
    filtered_total: int,
) -> int:
    if status is not None and status not in FILTER_STATUSES:
        raise UserListValidationError("Invalid status filter.")

    if page_raw is None or page_raw == "":
        page = 1
    else:
        # ASCII digits only: str.isdigit() accepts characters such as "²" that int() rejects.
        if not PAGE_PATTERN.fullmatch(page_raw):
            raise UserListValidationError(INVALID_PAGE_MESSAGE)
        if len(page_raw) > PAGE_MAX_DIGITS:
            raise UserListValidationError("Page out of range.")
        page = int(page_raw)

    max_page = max(1, math.ceil(filtered_total / MANAGE_USERS_PAGE_SIZE))
    if filtered_total > 0 and page > max_page:
        raise UserListValidationError("Page out of range.")
    if filtered_total == 0 and page > 1:
        raise UserListValidationError("Page out of range.")

    return page


def _profile_for(user: User) -> UserProfile:
    try:
        return user.profile
    except UserProfile.DoesNotExist:
        return get_or_create_profile(user)


def serialize_manage_user(user: User) -> dict[str, Any]:
    profile = _profile_for(user)
    return {
        "id": user.pk,
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "email": user.email or "",
        "role": profile.role or "",
        "status": user_account_status(user),
        "last_active_at": format_last_active_at(profile),
    }


def paginate_users(queryset: QuerySet[User], page: int) -> list[User]:
    start = (page - 1) * MANAGE_USERS_PAGE_SIZE
    end = start + MANAGE_USERS_PAGE_SIZE
    return list(queryset[start:end])


def _lock_active_manager_profiles() -> int:
    locked = list(
        UserProfile.objects.select_for_update()
        .filter(can_manage_users=True, user__is_active=True)
        .order_by("user_id")
    )
    return len(locked)


@transaction.atomic
def update_account_status(*, actor: User, target_user_id: int, status: str) -> User:
    desired_active = status == ACCOUNT_STATUS_ACTIVE
    if not desired_active:
        active_manager_count = _lock_active_manager_profiles()
    else:
        active_manager_count = None

    try:
        target = User.objects.select_for_update().get(pk=target_user_id)
    except User.DoesNotExist as exc:
        raise User.DoesNotExist from exc

    UserProfile.objects.get_or_create(user=target)
    profile = UserProfile.objects.select_for_update().get(user=target)

    if not desired_active:
        if target.pk == actor.pk:
            raise StatusSafeguardError("You cannot disable your own account.")

        if profile.can_manage_users and target.is_active:
            if active_manager_count is not None and active_manager_count <= 1:
                raise StatusSafeguardError(
                    "Cannot disable the last active account with user-management permission."
                )

    if target.is_active == desired_active:
        return target

    target.is_active = desired_active
    try:
        target.save(update_fields=["is_active"])
    except Exception as exc:
        raise StatusSaveError() from exc

    return target