from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import DatabaseError
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from profiles.models import UserProfile

if TYPE_CHECKING:
    from rest_framework.request import Request

logger = logging.getLogger(__name__)


class ProfileRetrievalError(Exception):
    pass


def get_or_create_profile(user: User) -> UserProfile:
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def email_in_use(email: str, *, exclude_user_id: int | None = None) -> bool:
    queryset = User.objects.filter(email__iexact=email)
    if exclude_user_id is not None:
        queryset = queryset.exclude(pk=exclude_user_id)
    return queryset.exists()


def record_user_activity(user_id: int) -> None:
    """Set profile.last_active_at to now, at most once per LAST_ACTIVE_UPDATE_INTERVAL.

    The cache short-circuits repeat calls within the interval so most requests do not touch
    the database; the conditional UPDATE keeps the throttle correct across processes.
    Failures are logged and never break the request.
    """
    interval = settings.LAST_ACTIVE_UPDATE_INTERVAL
    if not cache.add(f"profiles:last-active:{user_id}", True, interval.total_seconds()):
        return
    now = timezone.now()
    try:
        UserProfile.objects.filter(user_id=user_id).filter(
            Q(last_active_at__isnull=True) | Q(last_active_at__lte=now - interval)
        ).update(last_active_at=now)
    except DatabaseError:
        logger.warning("Could not record activity for user %s", user_id, exc_info=True)


def build_avatar_url(request: Request, profile: UserProfile) -> str | None:
    if not profile.avatar:
        return None
    path = reverse("profiles-private-avatar", kwargs={"user_id": profile.user_id})
    return request.build_absolute_uri(path)


def serialize_profile(user: User, request: Request) -> dict[str, Any]:
    try:
        profile = (
            UserProfile.objects.select_related("user")
            .prefetch_related("user__organization_memberships__organization")
            .get(user=user)
        )
    except UserProfile.DoesNotExist:
        profile = get_or_create_profile(user)

    memberships = user.organization_memberships.select_related("organization").all()
    organization_access = [{"name": membership.organization.name} for membership in memberships]

    updated_at = profile.updated_at
    return {
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "email": user.email or "",
        "phone": profile.phone or "",
        "role": profile.role or "",
        "bio": profile.bio or "",
        "avatar_url": build_avatar_url(request, profile),
        "organization_access": organization_access,
        "updated_at": updated_at.isoformat().replace("+00:00", "Z") if updated_at else None,
    }


def touch_profile_updated_at(profile: UserProfile) -> None:
    profile.updated_at = timezone.now()