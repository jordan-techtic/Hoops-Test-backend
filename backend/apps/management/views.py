import logging

from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.management.permissions import CanManageCategories
from apps.management.serializers import (
    CategoryCreateSerializer,
    CategoryStatusSerializer,
    CategoryUpdateSerializer,
    field_error_response,
)
from apps.management.services import (
    CATEGORIES_PAGE_SIZE,
    CategoryListValidationError,
    CategoryNotFoundError,
    CategoryReferencedError,
    CategorySaveError,
    build_filtered_category_queryset,
    create_category,
    delete_category,
    paginate_categories,
    parse_active_only,
    parse_page,
    serialize_category,
    update_category,
    update_category_status,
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
