import logging

from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.calendar.permissions import IsMarketingTeamMember
from apps.calendar.serializers import (
    serialize_activity_detail,
    serialize_list_activity,
    serialize_observance,
    serialize_overlay,
)
from apps.calendar.services import (
    CalendarQueryValidationError,
    get_scheduled_activity,
    observances_in_range,
    overlays_overlapping_range,
    parse_annotation_range_params,
    parse_calendar_list_params,
    scheduled_activities_overlapping,
)
from profiles.views import InactiveUserDenied

logger = logging.getLogger(__name__)


class CalendarPermissionMixin:
    permission_classes = [IsAuthenticated, IsMarketingTeamMember]

    def initial(self, request: Request, *args, **kwargs) -> None:
        super().initial(request, *args, **kwargs)
        user = request.user
        if user and user.is_authenticated and not user.is_active:
            raise InactiveUserDenied()


class ActivityListRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Activity list retrieval failed."
    default_code = "server_error"


class ActivityDetailRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Activity detail retrieval failed."
    default_code = "server_error"


class CalendarActivityListView(CalendarPermissionMixin, APIView):
    def get(self, request: Request) -> Response:
        try:
            start, end, activity_type = parse_calendar_list_params(request.query_params)
        except CalendarQueryValidationError as exc:
            raise ValidationError(exc.detail) from exc

        try:
            queryset = scheduled_activities_overlapping(start, end, activity_type)
            activities = list(queryset)
        except Exception:
            logger.exception("Failed to list calendar activities")
            raise ActivityListRetrievalError() from None

        results = [serialize_list_activity(activity) for activity in activities]
        return Response({"count": len(results), "results": results})


class CalendarActivityDetailView(CalendarPermissionMixin, APIView):
    def get(self, request: Request, activity_id) -> Response:
        try:
            activity = get_scheduled_activity(activity_id)
        except Exception:
            logger.exception("Failed to retrieve calendar activity %s", activity_id)
            raise ActivityDetailRetrievalError() from None

        if activity is None:
            raise NotFound("Scheduled activity not found.")

        return Response(serialize_activity_detail(activity))


class AnnotationsRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Calendar annotations retrieval failed."
    default_code = "server_error"


class CalendarAnnotationsView(CalendarPermissionMixin, APIView):
    def get(self, request: Request) -> Response:
        try:
            start_date, end_date = parse_annotation_range_params(request.query_params)
        except CalendarQueryValidationError as exc:
            raise ValidationError(exc.detail) from exc

        try:
            observances = list(observances_in_range(start_date, end_date))
            overlays = list(overlays_overlapping_range(start_date, end_date))
        except Exception:
            logger.exception("Failed to retrieve calendar annotations")
            raise AnnotationsRetrievalError() from None

        return Response(
            {
                "observances": [serialize_observance(item) for item in observances],
                "overlays": [serialize_overlay(item) for item in overlays],
            }
        )