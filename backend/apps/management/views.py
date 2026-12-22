import logging

from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.management.permissions import (
    CanManageActivityTypes,
    CanManageCategories,
    CanManageHolidays,
)
from apps.management.serializers import (
    ActivityTypeCreateSerializer,
    ActivityTypeStatusSerializer,
    ActivityTypeUpdateSerializer,
    CategoryCreateSerializer,
    CategoryStatusSerializer,
    CategoryUpdateSerializer,
    HolidayCreateSerializer,
    HolidayStatusSerializer,
    HolidayUpdateSerializer,
    field_error_response,
)
from apps.management.services import (
    ACTIVITY_TYPES_PAGE_SIZE,
    CATEGORIES_PAGE_SIZE,
    HOLIDAYS_PAGE_SIZE,
    ActivityTypeNotFoundError,
    ActivityTypeReferencedError,
    ActivityTypeSaveError,
    ActivityTypeValidationError,
    CategoryListValidationError,
    CategoryNotFoundError,
    CategoryReferencedError,
    CategorySaveError,
    HolidayImportError,
    HolidayNotFoundError,
    HolidaySaveError,
    HolidayValidationError,
    build_filtered_activity_type_queryset,
    build_filtered_category_queryset,
    build_filtered_holiday_queryset,
    create_activity_type,
    create_category,
    create_holiday,
    delete_activity_type,
    delete_category,
    delete_holiday,
    import_holidays_csv,
    is_supported_csv_upload,
    paginate_activity_types,
    paginate_categories,
    paginate_holidays,
    parse_active_only,
    parse_page,
    serialize_activity_type,
    serialize_category,
    serialize_holiday,
    update_activity_type,
    update_activity_type_status,
    update_category,
    update_category_status,
    update_holiday,
    update_holiday_status,
)
from profiles.views import InactiveUserDenied

logger = logging.getLogger(__name__)


class ManageCategoriesPermissionMixin:
    permission_classes = [IsAuthenticated, CanManageCategories]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if user and user.is_authenticated and not user.is_active:
            raise InactiveUserDenied()


class CategoryListRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Category list retrieval failed."
    default_code = "server_error"


class CategoryWriteError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Category save failed."
    default_code = "server_error"


class CategoryDeleteError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Category deletion failed."
    default_code = "server_error"


class CategoryConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This category is referenced by an activity type and cannot be deleted."
    default_code = "conflict"


def _is_non_field_detail(errors) -> bool:
    return isinstance(errors, dict) and set(errors.keys()) <= {"detail"}


class CategoryListCreateView(ManageCategoriesPermissionMixin, APIView):
    def get(self, request: Request) -> Response:
        search = request.query_params.get("search")
        page_raw = request.query_params.get("page")
        active_only_raw = request.query_params.get("active_only")

        try:
            active_only = parse_active_only(active_only_raw)
            queryset = build_filtered_category_queryset(search=search, active_only=active_only)
            total = queryset.count()
            page = parse_page(page_raw, total)
            categories = paginate_categories(queryset, page)
            results = [serialize_category(category) for category in categories]
        except CategoryListValidationError as exc:
            raise ValidationError(exc.detail) from None
        except Exception:
            logger.exception("Category list retrieval failed")
            raise CategoryListRetrievalError() from None

        return Response(
            {
                "results": results,
                "page": page,
                "page_size": CATEGORIES_PAGE_SIZE,
                "total": total,
            }
        )

    def post(self, request: Request) -> Response:
        serializer = CategoryCreateSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            category = create_category(
                name=serializer.validated_data["name"],
                description=serializer.validated_data.get("description", ""),
            )
        except CategorySaveError:
            logger.exception("Category create failed")
            raise CategoryWriteError() from None
        except Exception:
            logger.exception("Category create failed")
            raise CategoryWriteError() from None

        return Response(serialize_category(category), status=status.HTTP_201_CREATED)


class CategoryDetailView(ManageCategoriesPermissionMixin, APIView):
    def patch(self, request: Request, category_id: int) -> Response:
        serializer = CategoryUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            category = update_category(category_id, fields=dict(serializer.validated_data))
        except CategoryNotFoundError as exc:
            raise NotFound("Category not found.") from exc
        except CategorySaveError:
            logger.exception("Category update failed for category %s", category_id)
            raise CategoryWriteError() from None
        except Exception:
            logger.exception("Category update failed for category %s", category_id)
            raise CategoryWriteError() from None

        return Response(serialize_category(category))

    def delete(self, request: Request, category_id: int) -> Response:
        try:
            delete_category(category_id)
        except CategoryNotFoundError as exc:
            raise NotFound("Category not found.") from exc
        except CategoryReferencedError as exc:
            raise CategoryConflict(detail=exc.detail) from None
        except CategorySaveError:
            logger.exception("Category deletion failed for category %s", category_id)
            raise CategoryDeleteError() from None
        except Exception:
            logger.exception("Category deletion failed for category %s", category_id)
            raise CategoryDeleteError() from None

        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoryStatusView(ManageCategoriesPermissionMixin, APIView):
    def patch(self, request: Request, category_id: int) -> Response:
        serializer = CategoryStatusSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            category = update_category_status(
                category_id,
                status_value=serializer.validated_data["status"],
            )
        except CategoryNotFoundError as exc:
            raise NotFound("Category not found.") from exc
        except CategorySaveError:
            logger.exception("Category status save failed for category %s", category_id)
            raise CategoryWriteError() from None
        except Exception:
            logger.exception("Category status change failed for category %s", category_id)
            raise CategoryWriteError() from None

        return Response({"id": category.pk, "status": category.status})


class ManageHolidaysPermissionMixin:
    permission_classes = [IsAuthenticated, CanManageHolidays]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if user and user.is_authenticated and not user.is_active:
            raise InactiveUserDenied()


class HolidayListRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Holiday list retrieval failed."
    default_code = "server_error"


class HolidayWriteError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Holiday save failed."
    default_code = "server_error"


class HolidayDeleteError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Holiday deletion failed."
    default_code = "server_error"


class HolidayImportFailedError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Holiday import failed."
    default_code = "server_error"


class HolidayListCreateView(ManageHolidaysPermissionMixin, APIView):
    def get(self, request: Request) -> Response:
        search = request.query_params.get("search")
        page_raw = request.query_params.get("page")

        try:
            queryset = build_filtered_holiday_queryset(search=search)
            total = queryset.count()
            page = parse_page(page_raw, total, page_size=HOLIDAYS_PAGE_SIZE)
            holidays = paginate_holidays(queryset, page)
            results = [serialize_holiday(holiday) for holiday in holidays]
        except CategoryListValidationError as exc:
            raise ValidationError(exc.detail) from None
        except Exception:
            logger.exception("Holiday list retrieval failed")
            raise HolidayListRetrievalError() from None

        return Response(
            {
                "results": results,
                "page": page,
                "page_size": HOLIDAYS_PAGE_SIZE,
                "total": total,
            }
        )

    def post(self, request: Request) -> Response:
        serializer = HolidayCreateSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            holiday = create_holiday(
                name=serializer.validated_data["name"],
                start_date=serializer.validated_data["start_date"],
                end_date=serializer.validated_data["end_date"],
            )
        except HolidayValidationError as exc:
            return field_error_response(exc.errors)
        except HolidaySaveError:
            logger.exception("Holiday create failed")
            raise HolidayWriteError() from None
        except Exception:
            logger.exception("Holiday create failed")
            raise HolidayWriteError() from None

        return Response(serialize_holiday(holiday), status=status.HTTP_201_CREATED)


class HolidayDetailView(ManageHolidaysPermissionMixin, APIView):
    def patch(self, request: Request, holiday_id: int) -> Response:
        serializer = HolidayUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            holiday = update_holiday(holiday_id, fields=dict(serializer.validated_data))
        except HolidayNotFoundError as exc:
            raise NotFound("Holiday not found.") from exc
        except HolidayValidationError as exc:
            return field_error_response(exc.errors)
        except HolidaySaveError:
            logger.exception("Holiday update failed for holiday %s", holiday_id)
            raise HolidayWriteError() from None
        except Exception:
            logger.exception("Holiday update failed for holiday %s", holiday_id)
            raise HolidayWriteError() from None

        return Response(serialize_holiday(holiday))

    def delete(self, request: Request, holiday_id: int) -> Response:
        try:
            delete_holiday(holiday_id)
        except HolidayNotFoundError as exc:
            raise NotFound("Holiday not found.") from exc
        except HolidaySaveError:
            logger.exception("Holiday deletion failed for holiday %s", holiday_id)
            raise HolidayDeleteError() from None
        except Exception:
            logger.exception("Holiday deletion failed for holiday %s", holiday_id)
            raise HolidayDeleteError() from None

        return Response(status=status.HTTP_204_NO_CONTENT)


class HolidayStatusView(ManageHolidaysPermissionMixin, APIView):
    def patch(self, request: Request, holiday_id: int) -> Response:
        serializer = HolidayStatusSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            holiday = update_holiday_status(
                holiday_id,
                status_value=serializer.validated_data["status"],
            )
        except HolidayNotFoundError as exc:
            raise NotFound("Holiday not found.") from exc
        except HolidaySaveError:
            logger.exception("Holiday status save failed for holiday %s", holiday_id)
            raise HolidayWriteError() from None
        except Exception:
            logger.exception("Holiday status change failed for holiday %s", holiday_id)
            raise HolidayWriteError() from None

        return Response({"id": holiday.pk, "status": holiday.status})


class HolidayImportView(ManageHolidaysPermissionMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request: Request) -> Response:
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError("A CSV file is required.")
        if not is_supported_csv_upload(upload):
            raise ValidationError("Unsupported file. Upload a CSV file.")

        try:
            imported_count = import_holidays_csv(upload)
        except HolidayImportError as exc:
            return Response({"row_errors": exc.row_errors}, status=status.HTTP_400_BAD_REQUEST)
        except HolidaySaveError:
            logger.exception("Holiday import failed")
            raise HolidayImportFailedError() from None
        except Exception:
            logger.exception("Holiday import failed")
            raise HolidayImportFailedError() from None

        return Response({"imported_count": imported_count}, status=status.HTTP_201_CREATED)


class ManageActivityTypesPermissionMixin:
    permission_classes = [IsAuthenticated, CanManageActivityTypes]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if user and user.is_authenticated and not user.is_active:
            raise InactiveUserDenied()


class ActivityTypeListRetrievalError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Activity type list retrieval failed."
    default_code = "server_error"


class ActivityTypeWriteError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Activity type save failed."
    default_code = "server_error"


class ActivityTypeDeleteError(APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "Activity type deletion failed."
    default_code = "server_error"


class ActivityTypeConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = (
        "This activity type is referenced by a scheduled activity and cannot be deleted."
    )
    default_code = "conflict"


class ActivityTypeListCreateView(ManageActivityTypesPermissionMixin, APIView):
    def get(self, request: Request) -> Response:
        search = request.query_params.get("search")
        page_raw = request.query_params.get("page")

        try:
            queryset = build_filtered_activity_type_queryset(search=search)
            total = queryset.count()
            page = parse_page(page_raw, total, page_size=ACTIVITY_TYPES_PAGE_SIZE)
            activity_types = paginate_activity_types(queryset, page)
            results = [serialize_activity_type(item) for item in activity_types]
        except CategoryListValidationError as exc:
            raise ValidationError(exc.detail) from None
        except Exception:
            logger.exception("Activity type list retrieval failed")
            raise ActivityTypeListRetrievalError() from None

        return Response(
            {
                "results": results,
                "page": page,
                "page_size": ACTIVITY_TYPES_PAGE_SIZE,
                "total": total,
            }
        )

    def post(self, request: Request) -> Response:
        serializer = ActivityTypeCreateSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            activity_type = create_activity_type(
                name=serializer.validated_data["name"],
                icon=serializer.validated_data.get("icon"),
                description=serializer.validated_data.get("description"),
                category_id=serializer.validated_data.get("category_id"),
                color=serializer.validated_data.get("color"),
            )
        except ActivityTypeValidationError as exc:
            return field_error_response(exc.errors)
        except ActivityTypeSaveError:
            logger.exception("Activity type create failed")
            raise ActivityTypeWriteError() from None
        except Exception:
            logger.exception("Activity type create failed")
            raise ActivityTypeWriteError() from None

        return Response(serialize_activity_type(activity_type), status=status.HTTP_201_CREATED)


class ActivityTypeDetailView(ManageActivityTypesPermissionMixin, APIView):
    def patch(self, request: Request, activity_type_id: int) -> Response:
        serializer = ActivityTypeUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            activity_type = update_activity_type(
                activity_type_id,
                fields=dict(serializer.validated_data),
            )
        except ActivityTypeNotFoundError as exc:
            raise NotFound("Activity type not found.") from exc
        except ActivityTypeValidationError as exc:
            return field_error_response(exc.errors)
        except ActivityTypeSaveError:
            logger.exception("Activity type update failed for activity type %s", activity_type_id)
            raise ActivityTypeWriteError() from None
        except Exception:
            logger.exception("Activity type update failed for activity type %s", activity_type_id)
            raise ActivityTypeWriteError() from None

        return Response(serialize_activity_type(activity_type))

    def delete(self, request: Request, activity_type_id: int) -> Response:
        try:
            delete_activity_type(activity_type_id)
        except ActivityTypeNotFoundError as exc:
            raise NotFound("Activity type not found.") from exc
        except ActivityTypeReferencedError as exc:
            raise ActivityTypeConflict(detail=exc.detail) from None
        except ActivityTypeSaveError:
            logger.exception("Activity type deletion failed for activity type %s", activity_type_id)
            raise ActivityTypeDeleteError() from None
        except Exception:
            logger.exception("Activity type deletion failed for activity type %s", activity_type_id)
            raise ActivityTypeDeleteError() from None

        return Response(status=status.HTTP_204_NO_CONTENT)


class ActivityTypeStatusView(ManageActivityTypesPermissionMixin, APIView):
    def patch(self, request: Request, activity_type_id: int) -> Response:
        serializer = ActivityTypeStatusSerializer(data=request.data)
        if not serializer.is_valid():
            if _is_non_field_detail(serializer.errors):
                raise ValidationError(serializer.errors["detail"])
            return field_error_response(serializer.errors)

        try:
            activity_type = update_activity_type_status(
                activity_type_id,
                status_value=serializer.validated_data["status"],
            )
        except ActivityTypeNotFoundError as exc:
            raise NotFound("Activity type not found.") from exc
        except ActivityTypeSaveError:
            logger.exception(
                "Activity type status save failed for activity type %s", activity_type_id
            )
            raise ActivityTypeWriteError() from None
        except Exception:
            logger.exception(
                "Activity type status change failed for activity type %s", activity_type_id
            )
            raise ActivityTypeWriteError() from None

        return Response({"id": activity_type.pk, "status": activity_type.status})
