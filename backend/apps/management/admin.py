from django.contrib import admin

from apps.management.models import ActivityType, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "created_date")
    list_filter = ("status",)
    search_fields = ("name",)
    readonly_fields = ("created_date",)


@admin.register(ActivityType)
class ActivityTypeAdmin(admin.ModelAdmin):
    list_display = ("title", "category")
    search_fields = ("title",)
    list_filter = ("category",)
