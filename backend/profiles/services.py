from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django.contrib.auth.models import User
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