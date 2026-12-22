from django.urls import path

from apps.management.views import (
    CategoryDetailView,
    CategoryListCreateView,
    CategoryStatusView,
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
]
