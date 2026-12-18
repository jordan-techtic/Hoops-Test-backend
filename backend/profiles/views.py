import logging

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from profiles.models import UserProfile
from profiles.permissions import IsActiveAuthenticated
from profiles.serializers import PasswordChangeSerializer, ProfileUpdateSerializer
from profiles.services import (
    ProfileRetrievalError,
    get_or_create_profile,
    serialize_profile,
    touch_profile_updated_at,
)

logger = logging.getLogger(__name__)

USER_FIELDS = ("first_name", "last_name", "email")
PROFILE_FIELDS = ("phone", "role", "bio")


class ProfileServerError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Profile retrieval failed."
    default_code = "server_error"


class ProfileSaveError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Profile save failed."
    default_code = "server_error"


class PasswordSaveError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Password save failed."
    default_code = "server_error"


class PasswordMetadataError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Password metadata retrieval failed."
    default_code = "server_error"


class InactiveUserDenied(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Inactive account."
    default_code = "permission_denied"


class ProfileConflictError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A user with that email already exists."
    default_code = "conflict"


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def _deny_if_inactive(self, request: Request) -> None:
        if not request.user.is_active:
            raise InactiveUserDenied()

    def get(self, request: Request) -> Response:
        self._deny_if_inactive(request)
        try:
            data = serialize_profile(request.user, request)
        except ProfileRetrievalError:
            raise ProfileServerError() from None
        except Exception:
            logger.exception("Profile retrieval failed for user %s", request.user.pk)
            raise ProfileServerError() from None
        return Response(data)

    def patch(self, request: Request) -> Response:
        self._deny_if_inactive(request)
        serializer = ProfileUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationError(serializer.errors)

        user = request.user
        validated = serializer.validated_data
        if not validated:
            try:
                data = serialize_profile(user, request)
            except Exception:
                logger.exception("Profile retrieval failed for user %s", user.pk)
                raise ProfileServerError() from None
            return Response(data)

        new_email = validated.get("email")
        if new_email is not None:
            conflict = (
                User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists()
            )
            if conflict:
                raise ProfileConflictError()

        profile = get_or_create_profile(user)
        previous_manage = profile.can_manage_users

        try:
            with transaction.atomic():
                for field in USER_FIELDS:
                    if field in validated:
                        setattr(user, field, validated[field])
                user.save()

                for field in PROFILE_FIELDS:
                    if field in validated:
                        setattr(profile, field, validated[field])
                profile.can_manage_users = previous_manage
                touch_profile_updated_at(profile)
                profile.save()
        except IntegrityError:
            raise ProfileConflictError() from None
        except Exception:
            logger.exception("Profile save failed for user %s", user.pk)
            raise ProfileSaveError() from None

        try:
            data = serialize_profile(user, request)
        except Exception:
            logger.exception("Profile retrieval after save failed for user %s", user.pk)
            raise ProfileServerError() from None
        return Response(data)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        if not request.user.is_active:
            raise InactiveUserDenied()

        serializer = PasswordChangeSerializer(
            data=request.data,
            context={"user": request.user},
        )
        if not serializer.is_valid():
            raise ValidationError(serializer.errors)

        user = request.user
        new_password = serializer.validated_data["new_password"]
        profile = get_or_create_profile(user)
        previous_changed_at = profile.password_changed_at

        try:
            with transaction.atomic():
                user.set_password(new_password)
                user.save(update_fields=["password"])
                profile.password_changed_at = timezone.now()
                profile.save(update_fields=["password_changed_at"])
        except Exception:
            logger.exception("Password save failed for user %s", user.pk)
            user.refresh_from_db()
            profile.refresh_from_db()
            if profile.password_changed_at != previous_changed_at:
                profile.password_changed_at = previous_changed_at
                profile.save(update_fields=["password_changed_at"])
            raise PasswordSaveError() from None

        update_session_auth_hash(request, user)
        return Response({"detail": "Password changed."})


class PasswordLastUpdatedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        if not request.user.is_active:
            raise InactiveUserDenied()

        try:
            profile = get_or_create_profile(request.user)
            last_changed_at = profile.password_changed_at
        except Exception:
            logger.exception("Password metadata retrieval failed for user %s", request.user.pk)
            raise PasswordMetadataError() from None

        if last_changed_at is None:
            return Response({"last_changed_at": None})

        iso = last_changed_at.isoformat().replace("+00:00", "Z")
        return Response({"last_changed_at": iso})


class PrivateAvatarView(APIView):
    """Serve the authenticated user's avatar via a non-guessable user-scoped URL."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request: Request, user_id: int) -> FileResponse:
        if request.user.pk != user_id:
            raise PermissionDenied("You may only access your own avatar.")

        try:
            profile = UserProfile.objects.get(user_id=user_id)
        except UserProfile.DoesNotExist:
            raise Http404() from None

        if not profile.avatar:
            raise Http404()

        return FileResponse(profile.avatar.open("rb"), content_type="image/*")