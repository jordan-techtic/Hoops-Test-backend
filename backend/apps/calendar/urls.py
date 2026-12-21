from django.urls import path

from apps.calendar.views import (
    CalendarActivityDetailView,
    CalendarActivityListView,
    CalendarAnnotationsView,
)

urlpatterns = [
    path(
        "annotations/",
        CalendarAnnotationsView.as_view(),
        name="calendar-annotations",
    ),
    path(
        "activities/",
        CalendarActivityListView.as_view(),
        name="calendar-activities-list",
    ),
    path(
        "activities/<uuid:activity_id>/",
        CalendarActivityDetailView.as_view(),
        name="calendar-activities-detail",
    ),
]