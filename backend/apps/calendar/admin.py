from django.contrib import admin

from apps.calendar.models import Activity, CalendarOverlay, Observance


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "status",
        "activity_type",
        "start_date",
        "end_date",
        "campaign_code",
    )
    list_filter = ("status", "activity_type")
    search_fields = ("title", "campaign_code")
    date_hierarchy = "start_date"


@admin.register(Observance)
class ObservanceAdmin(admin.ModelAdmin):
    list_display = ("name", "date")
    search_fields = ("name",)
    date_hierarchy = "date"


@admin.register(CalendarOverlay)
class CalendarOverlayAdmin(admin.ModelAdmin):
    list_display = ("label", "color", "start_date", "end_date")
    search_fields = ("label",)
    date_hierarchy = "start_date"