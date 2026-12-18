import logging

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from profiles.views import InactiveUserDenied
from users.delivery import InvitationDeliveryError, submit_invitation_delivery
from users.models import UserInvitation
from users.permissions import CanManageUsers
from users.serializers import InvitationCreateSerializer, UserStatusUpdateSerializer
from users.services import (
    FILTER_STATUSES,
    MANAGE_USERS_PAGE_SIZE,
    StatusSafeguardError,
    StatusSaveError,
    UserListValidationError,
    build_filtered_user_queryset,
    distinct_profile_roles,
    paginate_users,
    parse_list_query_params,
    serialize_manage_user,
    update_account_status,
)

logger = logging.getLogger(__name__)


class ManageUsersPermissionMixin:
    permission_classes = [IsAuthenticated, CanManageUsers]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if user and user.is_authenticated and not user.is_active:
            raise InactiveUserDenied()


class UserListRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "User list retrieval failed."
    default_code = "server_error"


class InvitationSubmissionError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Invitation submission failed."
    default_code = "server_error"


class InvitationEmailConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A user with that email already exists."
    default_code = "conflict"


class InvitationPendingConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "An invitation for that email is already pending."
    default_code = "conflict"


class StatusChangeConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Account status change is not allowed."
    default_code = "conflict"


class StatusChangeSaveError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Account status save failed."
    default_code = "server_error"


class ManageUserListView(ManageUsersPermissionMixin, APIView):
    def get(self, request: Request) -> Response:
        search = request.query_params.get("search")
        role = request.query_params.get("role") or None
        status_filter = request.query_params.get("status") or None
        page_raw = request.query_params.get("page")

        try:
            queryset = build_filtered_user_queryset(
                search=search,
                role=role,
                status=status_filter,
            )
            total = queryset.count()
            page = parse_list_query_params(
                search=search,
                role=role,
                status=status_filter,
                page_raw=page_raw,
                filtered_total=total,
            )
            users = paginate_users(queryset, page)
            results = [serialize_manage_user(user) for user in users]
            filter_options = {
                "roles": distinct_profile_roles(),
                "statuses": list(FILTER_STATUSES),
            }
        except UserListValidationError as exc:
            raise ValidationError(exc.detail) from None
        except Exception:
            logger.exception("User list retrieval failed")
            raise UserListRetrievalError() from None

        return Response(
            {
                "results": results,
                "total": total,
                "page": page,
                "page_size": MANAGE_USERS_PAGE_SIZE,
                "filter_options": filter_options,
            }
        )


class InvitationCreateView(ManageUsersPermissionMixin, APIView):
    def post(self, request: Request) -> Response:
        serializer = InvitationCreateSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationError(serializer.errors)

        email = serializer.validated_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise InvitationEmailConflict()
        if UserInvitation.objects.filter(
            email__iexact=email,
            status=UserInvitation.STATUS_SUBMITTED,
        ).exists():
            raise InvitationPendingConflict()

        try:
            with transaction.atomic():
                invitation = UserInvitation.objects.create(
                    email=email,
                    access=UserInvitation.ACCESS_TEAM_MEMBER,
                    status=UserInvitation.STATUS_SUBMITTED,
                    invited_by=request.user,
                )
                submit_invitation_delivery(invitation)
        except IntegrityError:
            # A concurrent request created a pending invitation for the same email.
            raise InvitationPendingConflict() from None
        except InvitationDeliveryError:
            logger.exception("Invitation delivery failed (invited by user %s)", request.user.pk)
            raise InvitationSubmissionError() from None
        except Exception:
            logger.exception("Invitation submission failed (invited by user %s)", request.user.pk)
            raise InvitationSubmissionError() from None

        return Response(
            {
                "id": invitation.pk,
                "email": invitation.email,
                "access": invitation.access,
                "status": invitation.status,
            },
            status=status.HTTP_201_CREATED,
        )


class UserStatusUpdateView(ManageUsersPermissionMixin, APIView):
    def patch(self, request: Request, user_id: int) -> Response:
        serializer = UserStatusUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationError(serializer.errors)

        desired_status = serializer.validated_data["status"]

        try:
            target = update_account_status(
                actor=request.user,
                target_user_id=user_id,
                status=desired_status,
            )
        except User.DoesNotExist as exc:
            raise NotFound("User not found.") from exc
        except StatusSafeguardError as exc:
            raise StatusChangeConflict(detail=exc.detail) from None
        except StatusSaveError:
            logger.exception("Account status save failed for user %s", user_id)
            raise StatusChangeSaveError() from None
        except Exception:
            logger.exception("Account status change failed for user %s", user_id)
            raise StatusChangeSaveError() from None

        return Response({"id": target.pk, "status": desired_status})