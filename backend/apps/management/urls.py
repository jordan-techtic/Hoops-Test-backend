from django.urls import path

from apps.management.views import (
    ActivityTypeDetailView,
    ActivityTypeListCreateView,
    ActivityTypeStatusView,
    CategoryDetailView,
    CategoryListCreateView,
    CategoryStatusView,
    HolidayDetailView,
    HolidayImportView,
    HolidayListCreateView,
    HolidayStatusView,
)

urlpatterns = [
    path("categories", CategoryListCreateView.as_view(), name="management-categories"),
    path(
        "categories/<int:category_id>",
        CategoryDetailView.as_view(),
        name="management-category-detail",
    ),
    path(
        "categories/<int:category_id>/status",
        CategoryStatusView.as_view(),
        name="management-category-status",
    ),
    path("holidays", HolidayListCreateView.as_view(), name="management-holidays"),
    path("holidays/import", HolidayImportView.as_view(), name="management-holidays-import"),
    path(
        "holidays/<int:holiday_id>",
        HolidayDetailView.as_view(),
        name="management-holiday-detail",
    ),
    path(
        "holidays/<int:holiday_id>/status",
        HolidayStatusView.as_view(),
        name="management-holiday-status",
    ),
    path(
        "activity-types",
        ActivityTypeListCreateView.as_view(),
        name="management-activity-types",
    ),
    path(
        "activity-types/<int:activity_type_id>",
        ActivityTypeDetailView.as_view(),
        name="management-activity-type-detail",
    ),
    path(
        "activity-types/<int:activity_type_id>/status",
        ActivityTypeStatusView.as_view(),
        name="management-activity-type-status",
    ),
]
