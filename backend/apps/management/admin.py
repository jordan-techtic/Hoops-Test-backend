from django.contrib import admin

from apps.management.models import ActivityType, Category, Holiday


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "created_date")
    list_filter = ("status",)
    search_fields = ("name",)
    readonly_fields = ("created_date",)


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "end_date", "status")
    list_filter = ("status",)
    search_fields = ("name",)
    date_hierarchy = "start_date"


@admin.register(ActivityType)
class ActivityTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "color", "status", "created_date")
    list_filter = ("status", "category")
    search_fields = ("name",)
    readonly_fields = ("created_date",)
